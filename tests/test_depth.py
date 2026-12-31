"""Check deeply nested data beyond Python's usual recursion limit.

The generated tests vary the shapes separately. These fixed cases also
run on a base installation without Hypothesis.
"""

if __name__ == "__main__":
    from pathlib import Path
    from runpy import run_path
    helper = Path(__file__).resolve().with_name("_direct.py")
    if not helper.is_file():
        raise SystemExit(f"No tests ran. Incomplete source tree. Restore {helper}.")
    run = run_path(str(helper))["run"]
    raise SystemExit(run(__file__, __doc__))

from dataclasses import dataclass, field
import gc
import sys
import unittest
import weakref

from nominal_sets import (
    Abs, CaptureError, Labelled, Name, Nom, OrbitMap, Permutation, abs_func_out, alpha_eq,
    alpha_key, closure, equivariant, free_counts, freshen, orbit_key, rewrite, substitute,
    support, supported, unify,
)
from nominal_sets import eutxo as e, graph, system_f as f
from nominal_sets.functions import substitute_context, substitute_term


@dataclass(frozen=True)
class Box:
    value: object


class TraversalState(unittest.TestCase):
    def test_a_record_subclass_can_add_keyword_only_fields(self):
        @dataclass(frozen=True, kw_only=True)
        class Extended(Labelled):
            extra: Name

        x, y, z = Name(), Name(), Name()
        record = Extended(x, y, extra=z)
        self.assertEqual(support(record), {x, y, z})
        self.assertNotEqual(alpha_key(record), alpha_key(Extended(x, y, extra=x)))
        self.assertEqual(substitute(record, z, x), Extended(x, y, extra=x))

    def test_traversal_does_not_need_a_hashable_record_class(self):
        class Meta(type):
            __hash__ = None

        @dataclass(frozen=True)
        class Record(metaclass=Meta):
            value: Name

        x, y = Name(), Name()
        self.assertEqual(support(Record(x)), {x})
        self.assertIs(substitute(Record(x), x, y).value, y)
        self.assertEqual({alpha_key(Record(x)): 1}[alpha_key(Record(x))], 1)
        self.assertEqual(OrbitMap([(Record(x), x)])[Record(y)], y)

        class Tagged(Labelled, metaclass=Meta):
            pass

        self.assertEqual({Tagged(x, 1): y}[Tagged(x, 1)], y)

    def test_structural_operations_distinguish_types_even_if_their_classes_compare_equal(self):
        class Meta(type):
            def __eq__(self, other):
                return isinstance(other, Meta)

            def __hash__(self):
                return 0

        @dataclass(frozen=True)
        class Local(metaclass=Meta):
            name: Name

        @dataclass(frozen=True)
        class Global(metaclass=Meta):
            name: Name

        x, y = Name(), Name()
        self.assertFalse(alpha_eq(Local(x), Global(x)))
        self.assertIsNone(unify(Local(x), Global(y)))
        table = OrbitMap([(Local(x), "local"), (Global(x), "global")])
        self.assertEqual((table[Local(y)], table[Global(y)]), ("local", "global"))
        self.assertIs(type(rewrite(Global(x), Local, lambda _: Local(y))), Global)
        with self.assertRaisesRegex(TypeError, "selected type"):
            rewrite(Local(x), Local, lambda _: Global(y))

    def test_only_structural_operations_require_init_fields(self):
        @dataclass(frozen=True, eq=False)
        class Derived(Labelled):
            index: int = field(init=False, default=0)

        x = Name()
        self.assertEqual(Derived(x, 1), Derived(x, 1))
        self.assertEqual(hash(Derived(x, 1)), hash(Derived(x, 1)))
        with self.assertRaisesRegex(TypeError, "ordinary init fields"):
            support(Derived(x, 1))

    def test_equal_labelled_values_are_interchangeable_as_dictionary_keys(self):
        from collections import namedtuple

        Point = namedtuple("Point", "x y")
        n = Name()
        first = Labelled(n, (Point(1, 2),))
        other = Labelled(n, ((1, 2),))
        self.assertEqual(first, other)
        self.assertEqual({first: "here"}[other], "here")
        self.assertEqual({other: "there"}[first], "there")

    def test_a_tuple_and_an_equal_record_use_the_same_full_width_hash(self):
        @dataclass(frozen=True)
        class Pair:
            x: object
            y: object

            def __eq__(self, other):
                # The generated dataclass hash already hashes (x, y).
                return (self.x, self.y) == other

        class Wide:
            def __hash__(self):
                return sys.maxsize

        n = Name()
        for x, y in ((1, 2), (Wide(), (Wide(), Labelled(n, 1)))):
            left, right = (x, y), Pair(x, y)
            self.assertEqual(hash(left), hash(right))
            # The same pair can be both a record field and a tuple item.
            # Either parent can be the first to populate the hash cache.
            self.assertEqual(hash(Labelled(n, (Labelled(n, left), left))),
                             hash(Labelled(n, (Labelled(n, right), right))))
            self.assertEqual(hash(Labelled(n, (left, Labelled(n, left)))),
                             hash(Labelled(n, (right, Labelled(n, right)))))
            # Expanding every path would take exponential time.
            for _ in range(1500):
                left, right = (left, left), (right, right)
            a, b = Labelled(n, left), Labelled(n, right)
            self.assertEqual(a, b)
            self.assertEqual(hash(a), hash(b))
            self.assertEqual({a: 1}[b], 1)
            self.assertEqual({b: 2}[a], 2)

    def test_hash_stops_at_the_first_unhashable_field(self):
        @dataclass(frozen=True, eq=False)
        class Incomplete(Labelled):
            later: int = field(init=False)

        # Reading every field up front would raise AttributeError for
        # 'later' before hashing the unhashable label.
        with self.assertRaisesRegex(TypeError, "unhashable"):
            hash(Incomplete(Name(), []))

    def test_failed_child_unwinds_parents_in_reverse_order(self):
        from nominal_sets._tree import _run

        closed = []

        def visit(level, end):
            try:
                if level == end:
                    raise LookupError("missing child")
                yield level + 1, end
            finally:
                closed.append(level)

        with self.assertRaisesRegex(LookupError, "missing child"):
            _run(visit, 0, 1500)
        self.assertEqual(closed, list(range(1500, -1, -1)))

    def test_saved_traceback_releases_closed_parents(self):
        from nominal_sets._tree import _run

        parents = []

        def visit(level):
            if level == 1500:
                raise LookupError("missing child")
            yield level + 1,

        def record(level):
            frame = visit(level)
            parents.append(weakref.ref(frame))
            return frame

        try:
            _run(record, 0)
        except LookupError:
            # The traceback is still live here. Only the leaf raised.
            gc.collect()
            self.assertFalse(any(ref() is not None for ref in parents[:-1]))
        else:
            self.fail("the leaf should have raised")

    @unittest.skipUnless(sys.implementation.name == "cpython", "Requires reference counting")
    def test_completed_walks_release_user_data_before_cyclic_collection(self):
        x = Name()

        def walk():
            def callback(arg):
                return arg

            payload = Box(x)
            alpha_key(closure(callback, x))
            orbit_key(closure(callback, x))
            substitute([x], x, payload)
            return weakref.ref(callback), weakref.ref(payload)

        def graph_walk(fail):
            def read(label):
                if fail:
                    raise LookupError("no label")
                return label

            pair = graph.Overlay(graph.Vertex(2), graph.Vertex(3))
            try:
                total = graph.fold(pair, empty=0, vertex=read, overlay=int.__add__,
                                   connect=int.__add__, restrict=Nom.release)
            except LookupError:
                self.assertTrue(fail)
            else:
                self.assertFalse(fail)
                self.assertEqual(total, 5)
            return weakref.ref(read)

        enabled = gc.isenabled()
        gc.disable()
        try:
            for ref in (*walk(), graph_walk(False), graph_walk(True)):
                self.assertIsNone(ref())
        finally:
            if enabled:
                gc.enable()


class DeepStructures(unittest.TestCase):
    def test_binders_in_user_records_and_containers(self):
        limit = sys.getrecursionlimit()
        x, y, z = Name(), Name(), Name()

        def tower(local, public):
            body = (local, public)
            for _ in range(1200):
                body = Abs(local, Box([Nom((z,), {"key": body}), local]))
            return body

        source = tower(x, y)
        renamed = tower(z.fresh(), x)
        self.assertEqual(support(source), {y})
        self.assertEqual(orbit_key(source), orbit_key(renamed))
        self.assertEqual({alpha_key(source): 1}[alpha_key(tower(z.fresh(), y))], 1)
        self.assertEqual(substitute(source, y, x), renamed)
        self.assertEqual(unify(source, renamed).apply(source), renamed)
        self.assertEqual(OrbitMap([(source, y)])[renamed], x)
        self.assertEqual(rewrite(source, Name, lambda n: x if n == y else n), renamed)
        self.assertEqual(support(freshen(source)), set())
        self.assertIn("...", repr(source))
        self.assertEqual(limit, sys.getrecursionlimit())

    def test_flat_keys_distinguish_branch_boundaries(self):
        n = Name()
        # Same leaves and same constructors in the same order. Only the
        # grouping differs, so the arity has to be in the key.
        for first, second in (([[], n], [[n]]), (((), n), ((n,),)),
                              (({}, {"x": n}), ({"x": {}}, n))):
            self.assertNotEqual(alpha_key(first), alpha_key(second))
            self.assertIsNone(unify(first, second))

    def test_keys_distinguish_fixed_names_from_positions_and_bound_uses(self):
        x, y = Name("x"), Name("x")
        # Integers in the data must never be mistaken for references to
        # earlier parts of the key. Both names stay fixed under this sort.
        terms = (x, y, (x,), ((x,),), 0, 1, (0,), (x, 0), (0, x),
                 ((), 0), ((), ()), Abs(x, x), Abs(y, x), Abs(x, 0))
        self.assertEqual(len({alpha_key(t) for t in terms}), len(terms))
        self.assertEqual(len({orbit_key(t, sort="term") for t in terms}), len(terms))
        self.assertIsNone(unify(x, y, sort="term"))
        self.assertEqual(alpha_key(Abs(x, x)), alpha_key(Abs(y, y)))

    def test_repeated_branch_is_legal_but_back_edge_is_not(self):
        x = Name()
        shared = [x]
        branch = shared
        for _ in range(1400):
            branch = [branch]
        pair = (branch, branch)
        self.assertEqual(support(pair), {x})
        self.assertTrue(alpha_eq(pair, Permutation().apply(pair)))
        shared.append(branch)
        for check in (support, alpha_key, Permutation().apply,
                      lambda value: rewrite(value, list, lambda _: [])):
            with self.assertRaisesRegex(ValueError, "cyclic"):
                check(pair)

    def test_deep_error_still_reports_the_missed_parameter(self):
        n = Name()
        value = n
        for _ in range(2000):
            value = Abs(Name(), value)
        with self.assertRaisesRegex(CaptureError, "missed"):
            Abs(n, value).instantiate(3, variable=lambda _: None)

    def test_ordinary_field_equality_and_hashability(self):
        x = Name()
        a, b = (1,), (True,)
        for _ in range(1500):
            a, b = Labelled(x, a), Labelled(x, b)
        self.assertEqual(a, b)
        self.assertEqual(hash(a), hash(b))
        self.assertFalse(alpha_eq(a, b))
        with self.assertRaises(TypeError):
            hash(Labelled(x, [a]))
        with self.assertRaises(TypeError):
            hash(Labelled(x, Abs(x, a)))

    def test_first_different_field_stops_before_an_opaque_function(self):
        x, y = Name(), Name()
        left = Labelled(x, Abs(x, lambda: x))
        right = Labelled(y, Abs(y, lambda: y))
        self.assertNotEqual(left, right)

    def test_shared_children_at_depth_and_their_unshared_equivalents(self):
        x, y = Name(), Name()
        left, right = x, y
        depth = 1200
        for _ in range(depth):
            left = (left, left)
            right = (right, right)
        self.assertEqual(support(left), {x})
        self.assertEqual(free_counts(left), {x: 1 << depth})
        # The key needs at most one entry per distinct subtree, even
        # though there are exponentially many paths to the fixed name.
        key = alpha_key(left)
        self.assertLessEqual(len(key), depth + 1)
        self.assertNotEqual(key, alpha_key(right))
        self.assertEqual(orbit_key(left), orbit_key(right))
        self.assertTrue(alpha_eq(substitute(left, x, y), right))
        self.assertTrue(alpha_eq(Abs(x, left).instantiate(y), right))
        self.assertTrue(alpha_eq(unify(left, right).apply(left), right))
        self.assertTrue(alpha_eq(left, (tuple(list(left[0])), tuple(list(left[1])))))

    def test_a_long_sibling_does_not_evict_the_shared_branch(self):
        x = Name()
        branch = [x]
        for _ in range(40):
            # If the middle child flushes the cache, the two visits to
            # branch recursively double the work at every level.
            spacer = [[x, i] for i in range(300)]
            branch = (branch, spacer, branch)
        self.assertEqual(support(branch), {x})
        self.assertEqual(free_counts(branch), {x: 301 * (1 << 40) - 300})

    def test_repeated_branches_with_growing_support(self):
        names = [Name() for _ in range(1200)]
        data = ()
        for n in names:
            data = (data, n, data)
        self.assertEqual(support(data), set(names))
        self.assertEqual(free_counts(data),
                         {n: 1 << i for i, n in enumerate(reversed(names))})

    def test_a_wide_container_counts_across_batch_boundaries(self):
        names = [Name() for _ in range(80)]
        leaf = tuple(names)
        tree = [leaf, *names, leaf, *reversed(names), leaf]
        self.assertEqual(free_counts(tree), dict.fromkeys(names, 5))
        self.assertEqual(freshen(tree)._names, leaf)

    def test_rules_see_each_occurrence_and_a_fresh_binder_each_time(self):
        x = Name()
        shared = Abs(x, [x])
        seen = []

        def observe(name):
            seen.append(name)
            return NotImplemented

        output = rewrite([shared, shared], Name, observe)
        self.assertEqual(len(set(seen)), 2)
        self.assertNotIn(x, seen)
        self.assertTrue(alpha_eq(output, [shared, shared]))

    def test_mutating_one_snapshot_cannot_poison_the_next_query(self):
        x, y = Name(), Name()
        part = [x]
        tree = [part, part]
        key = alpha_key(tree)
        table = OrbitMap([(tree, tree)])
        part.append(y)
        self.assertNotEqual(alpha_key(tree), key)
        self.assertEqual(free_counts(tree), {x: 2, y: 2})
        result = table[[[y], [y]]]
        result[0].clear()
        self.assertEqual(table[[[y], [y]]], [[y], [y]])

    def test_shared_subtypes_do_not_require_expanding_the_tree(self):
        leaf = f.tvar("A")
        left = right = leaf
        for _ in range(1200):
            left = f.Arrow(left, left)
            right = f.Arrow(right, right)
        self.assertEqual(left, right)
        self.assertEqual(hash(left), hash(right))

    def test_transaction_payloads_can_contain_other_transactions(self):
        p = e.position()
        first = second = None
        for i in range(1200):
            record = e.Transaction if i % 2 else e.Context
            first = record((e.Input(p, first),))
            second = record((e.Input(p, second),))
        self.assertEqual(first, second)
        self.assertEqual(hash(first), hash(second))
        self.assertEqual(e.input_positions(first), (p,))

    def test_callable_chains_preserve_capture_and_keyword_arguments(self):
        x, y = Name(), Name()
        fn = lambda *, value: (x, value)
        for _ in range(1300):
            fn = supported(equivariant(fn, sort="fixed"), x)
        self.assertEqual(Permutation.swap(x, y).apply(fn)(value=x), (y, x))
        self.assertLess(len(repr(fn)), 500)
        data = [x]
        for _ in range(1300):
            data = [data]
        code = lambda capture: capture
        self.assertEqual(closure(code, data), closure(code, Permutation().apply(data)))

    def test_context_and_term_updates_do_not_force_unused_replacements(self):
        x, y = Name(), Name()
        base = lambda name: 2
        ctx = base
        term = lambda env: env(y)
        for _ in range(1800):
            ctx = substitute_context(ctx, x, lambda _: self.fail("unexpected lookup"))
            term = substitute_term(term, x, lambda _: self.fail("unexpected lookup"))
        self.assertEqual(ctx(y), 2)
        self.assertEqual(term(base), 2)

    def test_lifting_an_application_again_preserves_the_operation(self):
        lifted = abs_func_out(lambda arg: arg.map(lambda value: (value, value)))
        for _ in range(1500):
            lifted = abs_func_out(lifted.apply)
        x = Name()
        self.assertEqual(lifted.apply(Abs(x, x)), Abs(x, (x, x)))
        with self.assertRaises(ValueError):
            abs_func_out(lifted.apply, sort="term").apply(Abs(Name(sort="term"), 0))

    def test_blockchain_in_payload_is_rebuilt_once_per_layer(self):
        # Constructing each wrapper runs the rule once. Opening a stack
        # of wrappers should recheck every link once during the rebuild.
        calls = []
        rule = e.Val(lambda datum, ctx: calls.append(1) is None)
        chain = None
        for _ in range(24):
            p = e.position()
            issue = e.Transaction(outputs=(e.Output(p, chain, rule),))
            spend = e.Transaction(inputs=(e.Input(p),))
            chain = e.Blockchain(e.Chunk.from_transactions((issue, spend)))
        calls.clear()
        self.assertEqual(Permutation().apply(chain), chain)
        self.assertEqual(len(calls), 24)

    def test_private_endpoints_preserve_order_and_ignore_payloads(self):
        x, y = e.position(), e.position()
        pair = (e.Input(x), e.Input(y, object()))
        value = pair
        for _ in range(1500):
            value = Nom((x,), [value])
        self.assertEqual(e.input_positions([pair, value, pair]), (x, y, y, x, y))
        self.assertEqual(e.output_positions(value), ())

    def test_rule_tables_can_share_subtables_at_each_level(self):
        def chain():
            x, y = e.position(), e.position()
            rule = e.ValFin()
            for _ in range(1100):
                out = e.Output(y, validator=rule)
                context = e.Context((e.Input(x),), (out,))
                # The same earlier table occurs twice. Expanding both
                # subtrees independently would take exponential time.
                rule = e.ValFin([(rule, context, True)])
            return rule

        a, b = chain(), chain()
        self.assertEqual(a, b)
        self.assertEqual(hash(a), hash(b))
        self.assertEqual(orbit_key(a), orbit_key(b))
