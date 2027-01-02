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
        self.assertRaisesRegex(TypeError, "selected type", rewrite, Local(x), Local, lambda _: Global(y))

    def test_only_structural_operations_require_init_fields(self):
        @dataclass(frozen=True, eq=False)
        class Derived(Labelled):
            index: int = field(init=False, default=0)

        x = Name()
        self.assertEqual(Derived(x, 1), Derived(x, 1))
        self.assertEqual(hash(Derived(x, 1)), hash(Derived(x, 1)))
        self.assertRaisesRegex(TypeError, "ordinary init fields", support, Derived(x, 1))

    def test_equal_labelled_values_are_interchangeable_as_dictionary_keys(self):
        from collections import namedtuple

        Point = namedtuple("Point", "x y")
        n = Name()
        first = Labelled(n, (Point(1, 2),))
        other = Labelled(n, ((1, 2),))
        self.assertEqual(first, other)
        self.assertEqual({first: "here"}[other], "here")
        self.assertEqual({other: "there"}[first], "there")

    def test_tuple_hash_uses_stored_entries_even_with_custom_iteration(self):
        class Backwards(tuple):
            def __iter__(self):
                return reversed(self)

        name = Name()
        for fields in ((1, 2), ("start", name, (1, 2))):
            value = Backwards(fields)
            self.assertEqual(hash(Labelled(name, value)), hash(Labelled(name, fields)))

    def test_hash_mixed_tuples_agrees_with_native_tuple_hash(self):
        class Stored(tuple):
            def __iter__(self):
                raise AssertionError("hash must read stored tuple fields")

            __len__ = __getitem__ = __iter__

        name = Name()
        pairs = tuple((name, i) for i in range(100))
        for values in ((), pairs, (name, pairs), (True, 1, pairs, name, pairs, None)):
            # Python's tuple hash supplies an independent, shallow oracle.
            expected = hash((Labelled, name, values))
            for payload in (values, Stored(values)):
                self.assertEqual(hash(Labelled(name, payload)), expected)

    def test_hash_a_table_with_a_nested_or_unhashable_row(self):
        name = Name()
        row = (name, 1, "a")
        rows = (row, row, (), (name,), (1, name, 2, "b"))
        mixed = rows + ((name, (name, row)), row)
        for table in (rows, mixed, (rows, mixed, rows)):
            self.assertEqual(hash(Labelled(name, table)), hash((Labelled, name, table)))
        self.assertRaises(TypeError, hash, Labelled(name, rows + ((name, []),)))

    def test_hash_binary_chains_is_independent_of_sharing(self):
        # The left version repeats the same child. The right version has
        # two distinct but equal children. Revisit the middle separately.
        x = Name()
        for pair in (f.Arrow, lambda a, b: (a, b)):
            left = right = f.tvar("A")
            for level in range(1200):
                left, right = pair(left, left), pair(left, right)
                if level == 600:
                    middle = left, right
            first = Labelled(x, (left, middle[0], left))
            second = Labelled(x, (right, middle[1], right))
            self.assertEqual(first, second)
            self.assertEqual({first: 1}[second], 1)

    def test_hash_a_shared_tuple_with_a_mixed_tail(self):
        name = Name()
        branch = (name, 7)
        for _ in range(1200):
            branch = (name, branch, 2, branch)
        # A direct recursive descent would expand 2**1200 leaf occurrences.
        first = Labelled(name, branch)
        second = Labelled(name, tuple(list(branch)))
        self.assertEqual({first: 1}[second], 1)

    def test_flat_keys_agree_with_the_general_binding_walk(self):
        from nominal_sets._tree import _pattern

        x, y = Name(), Name()
        for data in (x, [], (), {}, (x, x, y), [y, x], {"z": y, "a": x}):
            self.assertEqual(alpha_key(data), _pattern(data, None))
        self.assertRaises(TypeError, alpha_key, {1: x})

    def test_unify_name_sequences_agrees_with_nested_matching(self):
        x, y, z = Name(), Name(), Name(sort="other")
        for left in ((), (x, x), (x, y), (x, z), [x, y]):
            for right in ((), (x,), (y, y), (y, x), (x, z), [y, x]):
                with self.subTest(left=left, right=right):
                    # Wrapping the sequences forces the general binding walk.
                    self.assertEqual(unify(left, right), unify(Box(left), Box(right)))
        self.assertRaises(TypeError, unify, [x, x], [y, object()])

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
        self.assertRaisesRegex(TypeError, "unhashable", hash, Incomplete(Name(), []))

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

        self.assertRaisesRegex(LookupError, "missing child", _run, visit, 0, 1500)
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
            self.assertRaisesRegex(ValueError, "cyclic", check, pair)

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
        self.assertRaises(TypeError, hash, Labelled(x, [a]))
        self.assertRaises(TypeError, hash, Labelled(x, Abs(x, a)))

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

    def test_separate_binders_can_share_a_branch_in_one_enclosing_scope(self):
        x, y = Name(), Name()
        left = right = [x, y]
        constructors = (lambda value: Abs(x, value), lambda value: Nom([x], value))
        for i in range(1200):
            # Two independently built binders have one body. Expanding
            # every path would double the work at each level.
            bind = constructors[i % 2]
            shared = Abs(y, left)
            left = (bind(shared), i, bind(shared))
            same = bind(Abs(y, right))
            right = (same, i, same)
        self.assertTrue(alpha_eq(left, right))
        self.assertEqual(orbit_key(left), orbit_key(right))
        self.assertLess(len(alpha_key(left)), 5000)

    def test_nested_final_field_keeps_the_first_binding_and_checks_cycles(self):
        x, y, outer, other = Name(), Name(), Name(), Name()
        for width in (2, 8, 16, 32, 33):
            # The nested field uses both a private name from the prefix
            # and a second private name declared in a different order.
            row = [x] * (width - 1) + [[y, outer, x]]
            first = Nom([y, x], row)
            second = Nom([other, y], [other] * (width - 1) + [[y, outer, other]])
            self.assertEqual(alpha_key(first), alpha_key(second))
            self.assertEqual(orbit_key(first), orbit_key(second))
            row[-1].append(row)
            for key in (alpha_key, orbit_key):
                self.assertRaisesRegex(ValueError, "cyclic", key, first)

    def test_numbering_keeps_the_position_and_type_of_repeated_fields(self):
        x, y = Name(), Name()
        pair = [x, y]
        # Equal-looking Python values need distinct scalar rows. The
        # repeated lists at the end still contribute one edge per slot.
        first = (None, None, True, True, 1, 1, pair, pair)
        copied = (None, None, True, True, 1, 1, [x, y], [x, y])
        for key in (alpha_key, orbit_key):
            self.assertEqual(key(first), key(copied))
            self.assertNotEqual(key(first), key(first[:-1]))
            self.assertNotEqual(key(first), key((None, None, True, 1, 1, 1, pair, pair)))
            self.assertNotEqual(key(first), key((*first[:-1], [y, x])))

    def test_repeated_declarations_and_uses_keep_their_scope(self):
        x, y, z = Name(), Name(), Name()
        row = [x, x, y, y, z]
        shared = Abs(x, row)
        tree = (shared, shared, Nom((x, y), row), shared)
        copied = (Abs(z, [z, z, y, y, x]),) * 2
        other = (*copied, Nom((y, z), [z, z, y, y, x]), copied[0])
        self.assertNotEqual(alpha_key(tree), alpha_key(other))
        self.assertEqual(orbit_key(tree), orbit_key(other))
        row[2] = x
        self.assertNotEqual(orbit_key(tree), orbit_key(other))

    def test_patterns_depend_on_the_declarations_and_enclosing_scope(self):
        x, y, z = Name(), Name(), Name()
        body = [x, y, z]
        a = Abs(x, body)
        for other in (Abs(y, body), Nom([x], body), Nom([y], body)):
            self.assertFalse(alpha_eq((a, a), (a, other)))
        # The inner declaration is identical but the second enclosing
        # scope binds a different free occurrence.
        self.assertFalse(alpha_eq((Abs(y, a), Abs(z, a)), (Abs(y, a), Abs(y, a))))
        cycle = [x]
        cycle.append(Abs(x, cycle))
        self.assertRaisesRegex(ValueError, "cyclic", alpha_key, cycle)

    def test_an_earlier_scope_cannot_hide_a_later_free_use(self):
        x, y, z = Name(), Name(), Name()
        body = (x, y)
        for _ in range(160):
            body = (body, z, body)
        # The first completed copy is missing x. It is safe to reuse
        # under another x binder, but not when only y is hidden.
        data = [Abs(x, body), Nom((x, z), body), Abs(y, body)]
        times = 1 << 160
        expected = {y: 2 * times, z: 2 * (times - 1), x: times}
        self.assertEqual(list(free_counts(data).items()), list(expected.items()))
        self.assertEqual(freshen(data)._names, tuple(expected))

    def test_a_hidden_name_can_become_visible_after_many_shortcuts(self):
        x, y = Name(), Name()
        labels = [Name() for _ in range(120)]
        value = x
        for n in labels:
            value = (Abs(x, value), n, value)
        # Only the last path reaches x. The unrelated closed term
        # mentions y, which is never free.
        value = (Abs(y, y), value)
        expected = {n: 1 << i for i, n in enumerate(reversed(labels))}
        expected[x] = 1
        self.assertEqual(free_counts(value), expected)
        self.assertEqual(support(value), expected.keys())
        self.assertEqual(freshen(value)._names, (*labels, x))

    def test_shared_paths_keep_separate_last_steps_and_extra_bindings(self):
        a, b, c, d = Name(), Name(), Name(), Name()
        tag = Name()
        row = [d, b, a, c]
        layers = [row]
        for _ in range(90):
            layers.append((tag, layers[-1]))
        # All row entries are hidden at first. The last two references
        # hide different names. Only b and d take both routes.
        value = (Nom(row, layers), Abs(a, layers[-1]), Abs(c, layers[-1]))
        expected = {tag: 90 * 91 // 2 + 180, d: 2, b: 2, c: 1, a: 1}
        self.assertEqual(list(free_counts(value).items()), list(expected.items()))
        self.assertEqual(freshen(value)._names, tuple(expected))

    def test_nested_shadowing_does_not_lose_an_outer_count(self):
        x, y = Name(), Name()
        value = x
        for _ in range(1100):
            value = (x, Nom((x, y), (value, value)))
        self.assertEqual(free_counts((value, value)), {x: 2})
        self.assertEqual(free_counts(Abs(x, value)), {})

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
