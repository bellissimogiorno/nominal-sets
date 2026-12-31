"""Generated checks for labels, multiple binders and conditional rewriting.

Keep identity choices small. Nested declarations, free uses and labels then
frequently share the very same token, including across shadowing boundaries.

Find test commands and coverage in ../../../docs/PROPERTIES.md
https://github.com/bellissimogiorno/nominal-sets/blob/main/docs/PROPERTIES.md

Try the operations in ../../../docs/CORE.md
https://github.com/bellissimogiorno/nominal-sets/blob/main/docs/CORE.md
"""
from __future__ import annotations

if __name__ == "__main__":
    if __package__:
        from .__main__ import run_file
    else:
        from pathlib import Path
        from runpy import run_path
        run_file = run_path(str(Path(__file__).resolve().with_name("__main__.py")))["run_file"]
    raise SystemExit(run_file(__file__, __doc__))

from dataclasses import dataclass
from unittest import TestCase

from hypothesis import example, given, settings, strategies as st

from .. import (
    Abs, CaptureError, Labelled, Name, Nom, OrbitMap, alpha_eq, alpha_key, apart,
    filter_apart, fixed_point, free_counts, freshen, orbit_key, point_at, rewrite, substitute,
    support, unify,
)
from .strategies import atom_pool

_terms = atom_pool(4, sort="term")
_types = atom_pool(3, sort="type")
_name = st.sampled_from(_terms + _types)
_sort = st.sampled_from(("term", "type", "unused", None))
_entries = st.lists(st.tuples(_name, _name, _name), max_size=7)


def _occurrence(row):
    name, bound, use = row
    return Labelled(name, Abs(bound, use))


def _free(row):
    # Compute support directly from the input grammar, independent of the
    # traversal being tested. The declaration scopes only over the label.
    name, bound, use = row
    return {name} if bound == use else {name, use}


class Occurrences(TestCase):
    @given(_name, _name, _name, _name)
    def test_relabel_keeps_identity_and_replaces_dependencies(self, name, bound, old, new):
        item = _occurrence((name, bound, old))
        changed = item.with_label(Abs(bound, new))
        self.assertIs(changed.name, name)
        self.assertEqual(support(changed), _free((name, bound, new)))
        self.assertEqual(support(item), _free((name, bound, old)))

    @given(_entries, _sort)
    def test_selected_names_move_together(self, rows, sort):
        """Each selected identity gets one fresh image, in first-use order."""
        values = list(map(_occurrence, rows))
        ordered = dict.fromkeys(
            n for row in rows for n in (row[0], row[2])
            if n in _free(row) and (sort is None or n.sort == sort)
        )
        self.assertEqual(support(values, sort=sort), set(ordered))
        names, moved = freshen(values, sort=sort).open()
        self.assertEqual(len(names), len(ordered))
        self.assertTrue(set(names).isdisjoint(n for row in rows for n in row))
        mapping = dict(zip(ordered, names))
        self.assertTrue(all(a.sort == b.sort for a, b in mapping.items()))
        expected = [
            Labelled(mapping.get(n, n), Abs(b, u if u == b else mapping.get(u, u)))
            for n, b, u in rows
        ]
        self.assertEqual(moved, expected)
        self.assertTrue(apart(values, moved, sort=sort))

    @given(_entries, _entries, _sort)
    def test_disjointness_agrees_with_visible_occurrences(self, left, right, sort):
        common = set().union(*map(_free, left)) & set().union(*map(_free, right))
        self.assertEqual(
            apart(list(map(_occurrence, left)), list(map(_occurrence, right)), sort=sort),
            not any(sort is None or n.sort == sort for n in common),
        )

    @given(_entries, _name, st.lists(_name, max_size=4))
    def test_focus_and_filter_preserve_order(self, rows, needle, hidden):
        """Focus moves the first match. Filtering removes all matches."""
        items = list(map(_occurrence, rows))
        keep = [v for v, row in zip(items, rows) if _free(row).isdisjoint(hidden)]
        self.assertEqual(filter_apart(iter(hidden), iter(items)), keep)
        matches = [i for i, row in enumerate(rows) if needle in _free(row)]
        if matches:
            i = matches[0]
            self.assertEqual(point_at(needle, iter(items)), [items[i], *items[:i], *items[i + 1:]])
        else:
            with self.assertRaises(LookupError):
                point_at(needle, iter(items))


class MultipleBinders(TestCase):
    @given(st.lists(st.sampled_from(("", "v", "λ")), max_size=8), st.sampled_from(("term", "type")))
    def test_batch_has_one_identity_per_hint(self, hints, sort):
        batch = Nom.fresh_many(iter(hints), sort=sort)
        names, body = batch.open()
        self.assertEqual(names, body)
        self.assertEqual(len(set(names)), len(hints))
        self.assertEqual([(x.hint, x.sort) for x in body], [(h, sort) for h in hints])
        self.assertTrue(set(names).isdisjoint(batch.open()[0]))
        self.assertEqual(batch.is_trivial(), not hints)

    @given(st.permutations(_terms), st.permutations(_terms), st.integers(1, 3))
    def test_chosen_opening_is_simultaneous_or_rejects_capture(self, order, targets, size):
        """Allow cycles, overlap and a target bound further inside."""
        private, public = tuple(order[:size]), order[size]
        selected = tuple(targets[:size])
        body = (private, public, Abs(targets[0], (targets[0], public)))
        scope = Nom(private, body)
        if public in selected:
            with self.assertRaises(CaptureError):
                scope.open_at(selected)
        else:
            result = scope.open_at(iter(selected))
            self.assertEqual(result, (selected, public, body[2]))
            self.assertEqual(Nom(selected, result), scope)

    @given(_entries, st.lists(_name, max_size=5), st.lists(_name, max_size=5))
    def test_restrict_then_release(self, rows, first, second):
        items = list(map(_occurrence, rows))
        scope = Nom.pure(items).restrict(first).restrict(second)
        hidden = set(first + second)
        visible = set().union(*map(_free, rows))
        self.assertEqual(support(scope), visible - hidden)
        self.assertEqual(scope.is_trivial(), hidden.isdisjoint(visible))
        if hidden.isdisjoint(visible):
            self.assertEqual(scope.release(), items)
        else:
            with self.assertRaises(CaptureError):
                scope.release()

    @given(st.lists(_name, max_size=6), st.sampled_from(("list", "tuple", "dict")))
    @example([_terms[0], _terms[0]], "list")
    def test_independent_elements_round_trip_without_unused_locals(self, names, shape):
        """Collecting one used local per item must not multiply the declarations."""
        scopes = [Nom((n,), (n, n)) for n in names]
        if shape == "dict":
            scopes = {f"k{i}": scope for i, scope in reversed(list(enumerate(scopes)))}
        elif shape == "tuple":
            scopes = tuple(scopes)
        combined = Nom.collect(scopes)
        parts = combined.distribute()
        self.assertEqual(parts, scopes)
        if shape == "dict":
            self.assertEqual(list(parts), list(scopes))
        again = Nom.collect(parts)
        self.assertEqual(again, combined)
        locals_, values = again.open()
        self.assertEqual(len(locals_), len(names))
        rows = values.values() if shape == "dict" else values
        self.assertEqual(list(rows), [(n, n) for n in locals_])

    @given(st.lists(_name, unique=True), st.lists(_name, unique=True), _entries)
    def test_exchanging_scopes_preserves_shadowing(self, outer, inner, rows):
        """An inner declaration wins if both layers use the same atom."""
        values = list(map(_occurrence, rows))
        scope = Nom(outer, Nom(inner, values))
        remaining = [n for n in outer if n not in inner]
        self.assertEqual(scope.transpose(), Nom(inner, Nom(remaining, values)))
        self.assertEqual(scope.transpose().transpose(), scope)


class ConditionalRules(TestCase):
    @given(_name, _name, st.lists(_name, max_size=6))
    def test_new_and_existing_uses_under_two_binders(self, a, b, names):
        """The matched field stays in scope. Names supplied by the rule stay free."""
        body = [Labelled(n, 0) for n in [a, b, *names]]
        scoped = Abs(a, Nom((b,), body))
        changed = rewrite(scoped, Labelled, lambda item: item.with_label((a, b)))
        outer, nested = changed.open()
        (inner,), result = nested.open()
        # The same token may declare both levels. The nearer binder wins.
        local = {a: outer, b: inner}
        self.assertEqual(result, [Labelled(local.get(x.name, x.name), (a, b)) for x in body])

    @given(st.lists(st.integers(0, 7), max_size=7))
    @example([2, 3])
    def test_top_down_rule_and_exact_convergence_budget(self, depths):
        """Remove one unary tuple per branch on each pass, including nested ones."""
        def wrap(depth):
            node = 0
            for _ in range(depth):
                node = (node,)
            return node

        def rule(node):
            return node[0] if type(node) is tuple else NotImplemented

        def step(tree):
            return rewrite(tree, (tuple, int), rule)

        tree = list(map(wrap, depths))
        self.assertEqual(step(tree), [wrap(max(0, d - 1)) for d in depths])
        passes = max(depths, default=0)
        self.assertEqual(fixed_point(tree, step, max_steps=passes + 1), [0] * len(depths))
        if passes:
            with self.assertRaises(RuntimeError):
                fixed_point(tree, step, max_steps=passes)

    @given(_name, st.integers(1, 10))
    def test_renaming_only_converges_for_bound_names(self, name, budget):
        identity = Abs(name, name)
        self.assertEqual(fixed_point(identity, lambda x: Abs(*x.open()), max_steps=1), identity)
        with self.assertRaises(RuntimeError):
            fixed_point(name, Name.fresh, max_steps=budget)


@dataclass(frozen=True)
class _TupleKey:
    """An independent implementation of the tuple equality and hash contract."""

    items: tuple

    def __eq__(self, other):
        if isinstance(other, _TupleKey):
            other = other.items
        return self.items == other

    def __hash__(self):
        return hash(self.items)


class SharedTrees(TestCase):
    """Compare shared data with independently built occurrences."""

    @given(st.integers(0, 12), st.booleans(), st.booleans(), _sort)
    def test_fixed_names_in_shared_keys(self, depth, change_type, change_term, sort):
        """One branch uses a free type that the other branch binds."""
        x, y, local = _types
        a, b = _terms[:2]

        def branch(typ, term):
            node = (typ, term, 0)
            for _ in range(depth):
                node = (node, node)
            return node

        shared = branch(x, a)
        source = (shared, Abs(x, shared))
        term = b if change_term else a
        target = (branch(y if change_type else x, term), Abs(local, branch(local, term)))
        unchanged = not change_type and not change_term
        self.assertEqual(alpha_key(source) == alpha_key(target), unchanged)
        allowed = ((not change_type or sort in (None, "type"))
                   and (not change_term or sort in (None, "term")))
        self.assertEqual(orbit_key(source, sort=sort) == orbit_key(target, sort=sort), allowed)
        match = unify(source, target, sort=sort)
        self.assertEqual(match is not None, allowed)
        if match is not None:
            self.assertTrue(alpha_eq(match.apply(source), target))

    @given(_name, st.lists(st.one_of(
        st.integers(), st.binary(), _name, st.tuples(_name, st.text()),
        st.builds(Labelled, _name, st.integers()),
    ), max_size=8), st.integers(0, 12))
    @example(_terms[0], [], 0)
    @example(_terms[0], [True, 1], 0)
    @example(_terms[0], [0, 1], 2)
    def test_tuple_compatible_keys(self, name, items, depth):
        """Native equality must survive a dictionary lookup in either direction."""
        plain = tuple(items)
        wrapped = _TupleKey(plain)
        for _ in range(depth):
            # Exercise the first use, the first repeat and a cached repeat.
            plain, wrapped = (plain,) * 3, (wrapped,) * 3
        left, right = Labelled(name, plain), Labelled(name, wrapped)
        self.assertEqual(left, right)
        self.assertEqual(hash(left), hash(right))
        self.assertEqual({left: 1}[right], 1)
        self.assertEqual({right: 2}[left], 2)
        self.assertFalse(alpha_eq(left, right))

    @given(st.lists(_name, min_size=1, max_size=6), _name, _name, _sort)
    def test_sharing_is_invisible_to_matching(self, names, x, y, sort):
        leaf = {"names": names}
        shared = [leaf, Abs(x, leaf), Nom((y,), leaf), leaf]
        expanded = [{"names": list(names)}, Abs(x, {"names": list(names)}),
                    Nom((y,), {"names": list(names)}), {"names": list(names)}]
        self.assertEqual(alpha_key(shared), alpha_key(expanded))
        self.assertEqual(orbit_key(shared, sort=sort), orbit_key(expanded, sort=sort))
        self.assertEqual(free_counts(shared, sort=sort), free_counts(expanded, sort=sort))
        self.assertEqual(support(shared, sort=sort), support(expanded, sort=sort))

    @given(_name, _name, _sort, st.lists(st.integers(1, 5), min_size=3, max_size=6))
    def test_shared_counts_are_independent_of_the_incoming_weight(self, x, y, sort, widths):
        """A cached branch can occur once here, five times there, or under a binder."""
        # Make a branch with enough structure to exercise the cache.
        branch = [(x, y)] * 3
        for _ in range(20):
            branch = (branch,)
        total = {}
        rows = []
        for i, width in enumerate(widths):
            hidden = (x,) if i % 3 == 0 else ()
            rows.append(Nom(hidden, (branch,) * width))
            for n in (x, y):
                if n not in hidden and sort in (None, n.sort):
                    total[n] = total.get(n, 0) + 3 * width
        self.assertEqual(free_counts(rows, sort=sort), total)
        self.assertEqual(support(rows, sort=sort), set(total))

    @given(st.lists(st.integers(2, 4), max_size=60), _name, _name, _sort)
    def test_counts_follow_paths(self, widths, x, y, sort):
        tree = (x, y, x)
        paths = 1
        for width in widths:
            tree = (tree,) * width
            paths *= width
        expected = {n: paths * (x, y, x).count(n) for n in (x, y)
                    if sort is None or n.sort == sort}
        self.assertEqual(free_counts(tree, sort=sort), expected)
        self.assertEqual(support(tree, sort=sort), set(expected))

    @given(st.permutations(_terms), st.integers(0, 45))
    def test_binding_is_local_to_each_path(self, order, depth):
        x, y, z, _ = order
        pair = (x, y)
        outside, inside = (y, y), (y, z)
        for _ in range(depth):
            pair = (pair, pair)
            outside, inside = (outside, outside), (inside, inside)
        # In the middle occurrence y is local. It must move out of the
        # way before a free y can arrive as the replacement for x.
        source = (pair, Abs(y, pair), Abs(x, pair), pair)
        expected = (outside, Abs(z, inside), Abs(x, pair), outside)
        self.assertTrue(alpha_eq(substitute(source, x, y), expected))

    @given(st.permutations(_terms), st.integers(1, 40))
    def test_orbit_lookup_reuses_a_shared_shape(self, order, depth):
        x, y, a, b = order
        source, query = (x, y), (a, b)
        for _ in range(depth):
            source = [source, source]
            query = [query, query]
        table = OrbitMap([(source, (y, x))])
        self.assertEqual(table[query], (b, a))
        self.assertTrue(alpha_eq(unify(source, query).apply(source), query))
        query[1] = [a]
        self.assertNotIn(query, table)


class DeepBindings(TestCase):
    """Generate compact instructions rather than asking Hypothesis to print a deep tree."""

    @settings(max_examples=12, deadline=None)
    @given(st.integers(1000, 1500), st.lists(st.booleans(), min_size=1, max_size=6))
    @example(1200, [False, True])
    def test_matching_at_depth(self, depth, pattern):
        """A private name's distance matters even far below the root."""
        x, y, a, b = _terms

        def tower(outer, free, wrong=False):
            inner = Name(sort=outer.sort)
            leaf = [inner if wrong else outer, free, inner, free]
            body = leaf
            for i in range(depth):
                # Every layer shadows the previous inner name. The outer
                # name must still refer all the way back to the root.
                if pattern[i % len(pattern)]:
                    body = Abs(inner, body)
                else:
                    body = Nom((inner,), body)
            return Abs(outer, body)

        source, target = tower(x, a), tower(y, b)
        self.assertEqual(support(source), {a})
        self.assertEqual(alpha_key(source), alpha_key(tower(y, a)))
        self.assertNotEqual(alpha_key(source), alpha_key(target))
        self.assertEqual({orbit_key(source): 1}[orbit_key(target)], 1)
        self.assertIsNone(unify(source, tower(y, b, wrong=True)))
        witness = unify(source, target)
        self.assertIsNotNone(witness)
        self.assertEqual(witness.apply(source), target)
        self.assertIs(OrbitMap([(source, a)])[target], b)

    @settings(max_examples=12, deadline=None)
    @given(st.integers(1000, 1500), st.lists(st.sampled_from(_terms[1:]), min_size=1, max_size=6))
    @example(1200, [_terms[1], _terms[2], _terms[1]])
    def test_capture_and_shadowing(self, depth, block):
        """An inserted list stays free, even at repeated binders and in sibling fields."""
        target = _terms[0]
        replacement = list(_terms[1:])
        original = target
        expected = replacement
        for i in range(depth):
            name = block[i % len(block)]
            fresh = name.fresh()
            # The use *after* the child belongs to this layer's binder.
            # Distinct reference binders make a missing restoration observable.
            original = Abs(name, {"child": original, "use": name})
            expected = Abs(fresh, {"child": expected, "use": fresh})
        result = substitute(original, target, replacement)
        self.assertEqual(result, expected)
        self.assertEqual(support(result), set(replacement))
        self.assertEqual(support(original), {target})

    @settings(max_examples=12, deadline=None)
    @given(st.integers(1000, 1500), st.lists(st.integers(0, 3), min_size=1, max_size=8))
    @example(1300, [0, 1, 2, 3])
    def test_rewrite_mixed_containers(self, depth, pattern):
        """Freshening, rewriting and convergence cross unlike containers in order."""
        x, y = _terms[:2]

        def wrap(body):
            for i in range(depth):
                kind = pattern[i % len(pattern)]
                if kind == 0:
                    body = [body]
                elif kind == 1:
                    body = (body,)
                elif kind == 2:
                    body = {"key": body}
                else:
                    body = Labelled(x, body)
            return body

        source = wrap((x, 0, y))
        locals_, opened = freshen(source).open()
        self.assertEqual(len(locals_), 2)
        self.assertTrue(support(opened).isdisjoint({x, y}))

        def step(node):
            return rewrite(node, int, lambda n: min(n + 1, 2))

        result = fixed_point(source, step, max_steps=3)
        self.assertTrue(alpha_eq(result, wrap((x, 2, y))))
        self.assertFalse(alpha_eq(source, result))
