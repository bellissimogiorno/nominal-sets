"""Check matching, name counts, binders and rewriting across name sorts."""

if __name__ == "__main__":
    from pathlib import Path
    from runpy import run_path
    helper = Path(__file__).resolve().with_name("_direct.py")
    if not helper.is_file():
        raise SystemExit(f"No tests ran. Incomplete source tree. Restore {helper}.")
    run = run_path(str(helper))["run"]
    raise SystemExit(run(__file__, __doc__))

from dataclasses import dataclass
import unittest

from nominal_sets import (
    Abs, CaptureError, Labelled, Name, Nom, Permutation, alpha_eq, apart,
    filter_apart, fixed_point, freshen, open_prefix, orbit_key, point_at, rewrite, support,
    swap, unify, unify_prefix,
)


class SortedNames(unittest.TestCase):
    def test_freshening_small_scopes_preserves_order_when_the_scan_stops(self):
        local, x, y, z = Name(), Name(), Name(), Name()
        a = Abs(local, (local, x))
        b = Nom([x], [y, x])
        # Start with aliases and cross a batch of distinct scopes. A record
        # in the last body needs the general walk after visiting z.
        scopes = [a, b, a] + [Abs(x, [y, x]) for _ in range(33)]
        scopes.append(Abs(x, [z, {"b": local, "a": x}]))
        expected = (x, y, z, local)
        self.assertEqual(freshen(scopes)._names, expected)
        self.assertEqual(support(scopes), set(expected))
        scopes.append(scopes)
        self.assertRaises(ValueError, freshen, scopes)

    def test_dictionary_walk_and_reconstruction_use_their_own_orders(self):
        x, y, z = Name(), Name(), Name()
        for fields, order in (({}, ()), ({"b": (x, y)}, (x, y)),
                              ({"b": y, "a": x, "c": z}, (x, y, z))):
            # Sorted traversal gives consistent first-use numbering.
            self.assertEqual(freshen(fields)._names, order)
            # Renaming keeps the caller's original field order.
            renamed = swap(fields, x, y)
            self.assertEqual(list(renamed), list(fields))
            self.assertEqual(renamed, {k: swap(v, x, y) for k, v in fields.items()})

    def test_pure_openings_copy_containers_but_keep_name_identity(self):
        x = Name("stop")
        source = {"route": [x]}
        scope = Nom.pure(source)
        names, opened = scope.open()
        self.assertEqual(names, ())
        first, second = Nom.collect((scope, scope)).release()
        opened["route"].clear()
        first["route"].append("park")
        self.assertEqual(source, {"route": [x]})
        self.assertEqual(second, {"route": [x]})
        self.assertIs(second["route"][0], x)

    def test_permutation_checks_even_stationary_names(self):
        a, b, c, fixed = Name(), Name(), Name(), Name(sort="type")
        mapping = {a: b, b: c, c: a, fixed: fixed}
        cycle = Permutation(mapping)
        mapping.clear()
        self.assertEqual(cycle.mapping, {a: b, b: c, c: a})
        self.assertIs(cycle.apply(fixed), fixed)
        self.assertEqual(cycle.then(cycle.inverse()), Permutation())
        self.assertRaises(TypeError, Permutation, {"x": "x"})
        self.assertRaises(ValueError, Permutation, {a: a, b: a})

    def test_label_can_itself_contain_names(self):
        a, b = Name(), Name()
        x = Labelled(a, {"arguments": [b, a]})
        y = x.with_label("another label")
        self.assertIs(y.name, a)
        self.assertNotEqual(x, y)
        self.assertEqual(support(x), {a, b})
        self.assertEqual(swap(x, a, b), Labelled(b, {"arguments": [a, b]}))
        self.assertRaises(TypeError, Labelled, "a", 1)

    def test_only_one_sort_moves(self):
        a, b = Name(sort="type"), Name(sort="type")
        x, y = Name(sort="term"), Name(sort="term")
        old = (Labelled(x, a), Abs(b, (a, b)))
        new = (Labelled(y, a), Abs(Name(sort="type"), (a, b)))
        # A bound variable in the second position cannot become a free one.
        self.assertIsNone(unify(old, new, sort="term"))
        other = (Labelled(y, b), Abs(a, (b, a)))
        self.assertIsNotNone(unify(old, other))
        self.assertIsNone(unify(old, other, sort="term"))
        self.assertEqual(support(old, sort="term"), {x})
        self.assertEqual(support(old, sort="type"), {a})
        names, copy = freshen(old, sort="term").open()
        self.assertEqual(names, (copy[0].name,))
        self.assertEqual(support(copy), {a, *names})
        self.assertTrue(apart(old, copy, sort="term"))
        self.assertFalse(apart(old, copy))
        self.assertEqual(orbit_key(old, sort="term"), orbit_key(copy, sort="term"))
        p = unify(old, copy, sort="term")
        self.assertTrue(alpha_eq(p.apply(old), copy))
        self.assertTrue(all(n.sort == "term" for n in p.mapping))

    def test_bound_names_of_other_sorts_still_alpha_convert(self):
        a, b, x = Name(sort="type"), Name(sort="type"), Name(sort="term")
        left, right = Abs(a, (a, x)), Abs(b, (b, x))
        self.assertEqual(unify(left, right, sort="term"), Permutation())
        self.assertEqual(freshen(left, sort="unseen").release(), left)

    def test_bad_sort_fails_even_on_empty_data(self):
        for sort, error in (("", ValueError), (True, TypeError)):
            for operation in (support, freshen, orbit_key):
                with self.subTest(operation=operation), self.assertRaises(error):
                    operation((), sort=sort)
            self.assertRaises(error, unify, [], [], sort=sort)

    def test_point_and_restriction_observe_only_free_uses(self):
        x, y = Name(), Name()
        local = Abs(x, x)
        items = [local, y, Labelled(y, x), x]
        self.assertEqual(point_at(x, iter(items)), [items[2], local, y, x])
        self.assertEqual(filter_apart(iter([x, x]), iter(items)), [local, y])
        self.assertEqual(items, [local, y, Labelled(y, x), x])
        self.assertRaises(LookupError, point_at, x, [local])
        self.assertRaises(TypeError, filter_apart, ["x"], [])


class Matching(unittest.TestCase):
    def test_prefix_uses_one_consistent_witness(self):
        a, b, c = Name(), Name(), Name()
        self.assertIsNone(unify_prefix([a, a], [b, c, c]))
        p = unify_prefix([a, a], (b, c, c), newest_first=True)
        self.assertEqual(p.apply([a, a]), [c, c])
        self.assertIsNone(unify_prefix([a, b], (c,)))
        self.assertIsNone(unify_prefix([a], [b], sort="other"))
        for newest_first in (False, True):
            self.assertEqual(unify_prefix([], [b], newest_first=newest_first), Permutation())
        self.assertRaises(TypeError, unify_prefix, [], [], newest_first=1)
        self.assertRaises(TypeError, unify_prefix, "ab", "abc")

    def test_composing_overlapping_cycles_cancels_only_the_fixed_points(self):
        a, b, c, d, e = (Name() for _ in range(5))
        first = Permutation.from_partial({a: b, b: c})
        second = Permutation.from_partial({b: a, d: e})
        self.assertEqual(first.then(second).mapping, {b: c, c: b, d: e, e: d})
        self.assertEqual(second.then(first).mapping, {a: c, c: a, d: e, e: d})

    def test_partial_mapping_checks_both_ends_and_sorts(self):
        x = Name()
        for mapping in ({"x": x}, {x: []}):
            self.assertRaisesRegex(TypeError, "Name", Permutation.from_partial, mapping)
        self.assertRaisesRegex(ValueError, "sort", Permutation.from_partial, {x: Name(sort="other")})

    def test_block_removal_rejects_a_crossing_cycle(self):
        a, b, c, d, e = (Name() for _ in range(5))
        p = Permutation.from_partial({a: b, b: c, d: e})
        self.assertIsNone(p.without_block([a, b]))
        self.assertEqual(p.without_block([a, b, c, c]), Permutation.swap(d, e))
        self.assertEqual(p.without_block([]), p)
        self.assertEqual(p.without_block(p.mapping), Permutation())


class MultiNameScopes(unittest.TestCase):
    def test_distribution_preserves_declaration_order_and_drops_unused_names(self):
        a, b, c, public = Name(), Name(), Name(), Name()
        scope = Nom((a, b, c), [(c, a, c, public), Abs(b, b)])
        first, second = scope.distribute()
        self.assertEqual(first.open_at((a, c)), (c, a, c, public))
        self.assertEqual(second.open_at(()), Abs(b, b))
        for _ in range(4):
            scope = Nom.collect(scope.distribute())
            self.assertEqual(len(scope.open()[0]), 2)

    def test_fresh_batch_and_triviality(self):
        scope = Nom.fresh_many(iter(["x", "x"]), sort="term")
        (a, b), pair = scope.open()
        self.assertNotEqual(a, b)
        self.assertEqual((a.sort, b.sort), ("term", "term"))
        self.assertEqual(pair, (a, b))
        self.assertFalse(scope.is_trivial())
        self.assertTrue(scope.map(len).is_trivial())
        self.assertEqual(Nom.fresh_many([]).release(), ())
        self.assertRaises(ValueError, Nom.fresh_many, [], sort="")

    def test_open_at_handles_overlapping_targets_and_shadowing(self):
        a, b, c = Name(), Name(), Name()
        scope = Nom((a, b), (a, b, Abs(c, (a, b, c))))
        self.assertEqual(scope.open_at((b, a)), (b, a, Abs(c, (b, a, c))))
        self.assertEqual(scope.open_at((b, c)), (b, c, Abs(a, (b, c, a))))
        self.assertEqual(scope, Nom((b, a), (a, b, Abs(c, (a, b, c)))))

    def test_open_at_checks_sort_arity_uniqueness_and_freshness(self):
        x, y, z = Name(), Name(), Name()
        scope = Nom((x, y), (x, z))
        for targets in ((x,), (x, x), (x, Name(sort="type"))):
            with self.subTest(targets=targets), self.assertRaises(ValueError):
                scope.open_at(targets)
        self.assertRaises(CaptureError, scope.open_at, [x, z])
        self.assertRaises(TypeError, scope.open_at, [x, "y"])

    def test_collect_opens_reused_scopes_separately(self):
        local, public = Name(), Name()
        scope = Nom((local,), (local, public))
        copies = Nom.collect({"z": scope, "a": scope})
        names, values = copies.open()
        self.assertEqual(list(values), ["z", "a"])
        self.assertEqual(values, {"z": (names[0], public), "a": (names[1], public)})
        self.assertNotEqual(*names)
        self.assertEqual(copies.distribute(), {"z": scope, "a": scope})
        for empty in ([], (), {}):
            self.assertEqual(Nom.collect(empty).release(), empty)
        self.assertRaises(TypeError, Nom.collect, [scope, public])
        self.assertRaises(TypeError, Nom.collect, {1: scope})
        self.assertRaises(TypeError, Nom.pure(1).distribute)

    def test_distribution_can_split_shared_occurrences(self):
        shared = Nom.fresh().map(lambda x: (x, x))
        separate = Nom.collect(shared.distribute())
        self.assertIsInstance(separate.open()[1], tuple)
        self.assertNotEqual(shared, separate)
        self.assertTrue(shared.map(lambda xs: xs[0] == xs[1]).release())
        self.assertFalse(separate.map(lambda xs: xs[0] == xs[1]).release())

    def test_restriction_and_nested_exchange(self):
        a, b, c = Name(), Name(), Name()
        scope = Nom((a,), [a, b, c]).restrict([a, b, b])
        self.assertEqual(scope, Nom((b, a), [a, b, c]))
        nested = Nom((a, b), Nom((a,), [a, b, c]))
        self.assertEqual(nested.transpose(), Nom((a,), Nom((b,), [a, b, c])))
        self.assertEqual(nested.transpose().transpose(), nested)
        self.assertRaises(TypeError, scope.transpose)

    def test_transpose_preserves_shadowing_order_and_sharing(self):
        x, y, z, public = Name(), Name(), Name(sort="type"), Name()
        shared = [x, y, z, public]
        original = Nom((x, y), Nom((y, z), (shared, shared)))
        exchanged = original.transpose()
        shared.clear()
        (inner_y, inner_z), nested = exchanged.open()
        (outer_x, outer_y), (first, second) = nested.open()
        self.assertIs(first, second)
        self.assertEqual(first, [outer_x, inner_y, inner_z, public])
        self.assertNotIn(outer_y, first)
        self.assertEqual(inner_z.sort, "type")

    def test_transpose_transports_a_hidden_dependency(self):
        x = Name()
        seen = []

        def inspect(a):
            seen.append(a)
            return (a is x, x)

        exchanged = Nom((x,), Nom((x,), inspect)).transpose()
        (inner,), nested = exchanged.open()
        (outer,), fn = nested.open()
        self.assertFalse(seen)
        self.assertEqual(fn(inner), (True, inner))
        self.assertEqual(fn(outer), (False, inner))
        self.assertEqual(fn(x), (False, inner))


class BinderPrefixes(unittest.TestCase):
    def test_open_mixed_prefix_preserves_empty_and_unused_declarations(self):
        x, y, z = Name(), Name(sort="type"), Name()
        shared = [x, y, z]
        term = Abs(x, Nom.pure(Nom((y, x), (shared, shared))))
        (outer, empty, (a, inner)), (left, right) = open_prefix(term)
        self.assertEqual(empty, ())
        self.assertEqual(a.sort, "type")
        self.assertIsNot(outer, inner)
        self.assertIs(left, right)
        shared.clear()
        self.assertEqual(left, [inner, a, z])

    def test_partial_prefix_leaves_inner_binders_intact(self):
        x, y = Name(), Name()
        term = Abs(x, Abs(y, Abs(x, [x, y])))
        (a, b), tail = open_prefix(term, layers=2)
        self.assertNotIn(a, (x, b))
        self.assertEqual(tail, Abs(x, [x, b]))
        self.assertIsNot(a, open_prefix(term, 1)[0][0])
        self.assertRaises(TypeError, open_prefix, [term])
        for bad in (False, True, 1.5):
            self.assertRaises(TypeError, open_prefix, term, bad)
        for bad in (-1, 0, 4):
            self.assertRaises(ValueError, open_prefix, term, bad)

    def test_shadowed_callback_sees_the_inverse_of_all_openings(self):
        x = Name()
        seen = []

        def inspect(arg):
            seen.append(arg)
            return x, arg

        (a, (b,), c), fn = open_prefix(Abs(x, Nom((x,), Abs(x, inspect))))
        self.assertFalse(seen)
        for arg in (c, b, a, x):
            self.assertEqual(fn(arg), (c, arg))
        self.assertEqual(seen, [x, c, b, a])

    def test_repeated_suffixes_stay_shared_in_both_visit_orders(self):
        x, y = Name(), Name()
        suffix = Abs(x, [x, y])
        root = Nom.pure(Abs(y, suffix))
        for before in ((root, suffix), (suffix, root)):
            after = swap(before, x, y)
            outer, inner = after if before[0] is root else reversed(after)
            self.assertIs(outer._body._body, inner)
            self.assertEqual(inner, Abs(y, [y, x]))

    def test_deep_runs_and_a_cycle_back_to_an_inner_binder(self):
        x, shared = Name(), []
        inner = Abs(x, shared)
        root = inner
        for _ in range(1500):
            root = Abs(x, root)
        names, value = open_prefix(root)
        self.assertEqual(len(set(names)), 1501)
        self.assertEqual(value, [])
        self.assertEqual(swap(root, x, Name()), root)
        shared.append(inner)
        self.assertRaises(ValueError, open_prefix, root)
        self.assertRaises(ValueError, swap, root, x, Name())


@dataclass(frozen=True)
class Leaf:
    value: object


@dataclass(frozen=True)
class Pair:
    left: object
    right: object


class Rewriting(unittest.TestCase):
    def test_descend_on_miss_and_stop_after_replacing(self):
        def simplify(node):
            if isinstance(node, Pair) and node.left == node.right:
                return node.left
            return NotImplemented

        x = Leaf(1)
        once = Pair(x, x)
        twice = Pair(once, once)
        step = lambda term: rewrite(term, (Leaf, Pair), simplify)
        self.assertEqual(step(twice), once)
        self.assertEqual(step(Pair(once, Leaf(2))), Pair(x, Leaf(2)))
        self.assertEqual(fixed_point(twice, step, max_steps=3), x)
        self.assertRaises(RuntimeError, fixed_point, twice, step, max_steps=2)

    def test_free_names_inserted_under_two_binders_stay_free(self):
        x, y, a, b = Name(), Name(), Name(), Name()
        term = Abs(x, Nom((y,), Leaf((x, y))))
        result = rewrite(term, Leaf, lambda leaf: Leaf((leaf.value, x, y)))
        self.assertEqual(support(result), {x, y})
        self.assertEqual(result, Abs(a, Nom((b,), Leaf(((a, b), x, y)))))

    def test_validation_precedes_rules_even_for_a_replaced_root(self):
        cycle = []
        cycle.append(cycle)
        self.assertRaisesRegex(ValueError, "cyclic", rewrite, cycle, list, lambda _: [])
        self.assertRaisesRegex(ValueError, "NaN", rewrite, float("nan"), float, lambda _: 0.0)
        self.assertEqual(rewrite(1, (int, str), str), "1")

    def test_fixed_point_ignores_alpha_changes_and_stops_oscillation(self):
        identity = Abs.fresh(lambda n: n)
        self.assertIs(fixed_point(identity, lambda a: Abs(*a.open()), max_steps=1), identity)
        with self.assertRaisesRegex(RuntimeError, "3 steps"):
            fixed_point(False, lambda value: not value, max_steps=3)
        self.assertRaises(TypeError, fixed_point, 1, int, max_steps=True)
        self.assertRaises(ValueError, fixed_point, 1, int, max_steps=0)
