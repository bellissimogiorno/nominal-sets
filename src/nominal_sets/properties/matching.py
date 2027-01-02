"""Check matching against a small, exhaustive permutation model.

With three term and two type names, at most 3! × 2! = 12 renamings are
possible. The model applies ordinary dictionaries to tuples of names. It
never calls unify or a structural key function to decide who should match.

Find test commands and coverage in ../../../docs/PROPERTIES.md
https://github.com/bellissimogiorno/nominal-sets/blob/main/docs/PROPERTIES.md

Try matching terms in ../../../docs/CORE.md#equality-permutations-and-unification
https://github.com/bellissimogiorno/nominal-sets/blob/main/docs/CORE.md#equality-permutations-and-unification
"""

if __name__ == "__main__":
    from pathlib import Path
    from runpy import run_module, run_path

    runner = (run_module(f"{__package__}.__main__") if __package__
              else run_path(str(Path(__file__).resolve().with_name("__main__.py"))))
    raise SystemExit(runner["run_file"](__file__, __doc__))

from itertools import islice, permutations, product
from unittest import TestCase

from hypothesis import example, given, strategies as st

from .. import (
    Nom, OrbitMap, Permutation, alpha_key, orbit_key, orbit_representatives, unify, unify_prefix,
)
from .strategies import atom_pool


_terms = atom_pool(3, sort="term")
_types = atom_pool(2, sort="type")
_pool = _terms + _types
_atom = st.sampled_from(_pool)
_sort = st.sampled_from((None, "term", "type", "unused"))
_word = st.lists(_atom, max_size=5)
_pair = st.tuples(_atom, _atom)
_updates = st.lists(st.tuples(_pair, st.sampled_from((0, 1, None))), max_size=8)


def _actions(sort):
    terms = permutations(_terms) if sort in (None, "term") else [_terms]
    types = permutations(_types) if sort in (None, "type") else [_types]
    return [dict(zip(_pool, xs + ys)) for xs, ys in product(terms, types)]


def _images(word, actions):
    return frozenset(tuple(action[x] for x in word) for action in actions)


class MatchingLaws(TestCase):
    @given(_sort, _word, _word, st.sets(_atom), st.sets(_atom))
    @example("term", [_types[0], *_terms], [_types[1], _terms[1], _terms[2], _terms[0]],
             {_types[0]}, {_types[1]})
    def test_scoped_matching(self, sort, xs, ys, hidden_x, hidden_y):
        """Bound and free occurrences must match in separate groups."""
        def split(values, hidden):
            pattern = [x in hidden for x in values]
            public = tuple(x for x in values if x not in hidden)
            private = tuple(x for x in values if x in hidden)
            return pattern, public, private

        pattern_x, free_x, local_x = split(xs, hidden_x)
        pattern_y, free_y, local_y = split(ys, hidden_y)
        # Local names of every sort can alpha-convert. Only free names
        # of the selected sort can move under the witness.
        expected = (
            pattern_x == pattern_y
            and free_y in _images(free_x, _actions(sort))
            and local_y in _images(local_x, _actions(None))
        )
        left, right = Nom(hidden_x, xs), Nom(hidden_y, ys)
        self.assertEqual(orbit_key(left, sort=sort) == orbit_key(right, sort=sort), expected)
        witness = unify(left, right, sort=sort)
        self.assertEqual(witness is not None, expected)
        if witness is not None:
            self.assertEqual(witness.apply(left), right)
            self.assertTrue(all(sort is None or x.sort == sort for x in witness.mapping))

    @given(_sort, st.lists(_atom, max_size=40), st.sets(_atom), st.sets(_atom))
    @example("term", list(_pool) * 4, {_types[0]}, set(_pool))
    @example(None, [_terms[0]] * 40, set(), {_terms[0]})
    def test_dictionary_fields(self, sort, word, hidden, changed):
        """Reversing insertion order leaves each name at the same field."""
        fields = {str(i): name for i, name in enumerate(word)}
        rename = {name: name.fresh() for name in changed}
        left = Nom(hidden, fields)
        right = Nom([rename.get(n, n) for n in hidden],
                    {k: rename.get(n, n) for k, n in reversed(fields.items())})

        # Every changed name receives a distinct new identity. Only changes
        # to names actually used outside the binder can affect either key.
        moved = (set(word) - hidden) & changed
        self.assertEqual(alpha_key(left) == alpha_key(right), not moved)
        permitted = sort is None or all(n.sort == sort for n in moved)
        self.assertEqual(orbit_key(left, sort=sort) == orbit_key(right, sort=sort), permitted)
        self.assertEqual(unify(left, right, sort=sort) is not None, permitted)

    @given(_sort, _word, _word, _word)
    def test_prefix_in_both_orders(self, sort, prefix, history, later):
        """Reversing both sequences preserves the chronological prefix match."""
        actions = _actions(sort)
        images = _images(prefix, actions)
        # Include a guaranteed match even when independent draws seldom fit.
        renamed = [actions[-1][x] for x in prefix]
        for full in (history, renamed + later):
            first = tuple(full[:len(prefix)])
            for newest in (False, True):
                left = prefix[::-1] if newest else prefix
                right = full[::-1] if newest else full
                witness = unify_prefix(left, tuple(right), newest_first=newest, sort=sort)
                self.assertEqual(witness is not None, first in images)
                if witness is not None:
                    self.assertEqual(tuple(witness.apply(prefix)), first)

    @given(st.sampled_from(_actions(None)), st.lists(_atom, max_size=6))
    def test_remove_block(self, action, block):
        """Only a union of complete cycles can be forgotten."""
        result = Permutation(action).without_block(iter(block))
        closed = {action[x] for x in block} == set(block)
        self.assertEqual(result is not None, closed)
        if result is not None:
            expected = tuple(x if x in block else action[x] for x in _pool)
            self.assertEqual(result.apply(_pool), expected)


class OrbitTableLaws(TestCase):
    @given(_sort, st.dictionaries(st.tuples(_atom, _atom), st.integers(), min_size=1, max_size=8))
    def test_mapping_is_a_sequence_of_rules(self, sort, rules):
        """A tuple key is one input. Its components are never a key and a value."""
        table = OrbitMap(rules, sort=sort)
        expected = OrbitMap(rules.items(), sort=sort)
        self.assertEqual(table, expected)
        self.assertEqual(list(table.items()), list(expected.items()))
        key = next(reversed(rules))
        self.assertEqual(table[key], rules[key])

    @given(_sort, st.lists(_word, max_size=10))
    def test_representatives(self, sort, values):
        """A stream keeps the original first object from each orbit."""
        actions = _actions(sort)
        first = {}
        for value in values:
            first.setdefault(_images(value, actions), value)
        actual = list(orbit_representatives(iter(values), sort=sort))
        self.assertEqual(len(actual), len(first))
        for original, representative in zip(first.values(), actual):
            self.assertIs(original, representative)

    @given(_sort, _updates)
    @example("term", [((_terms[0], _terms[1]), 0), ((_terms[1], _terms[2]), 1),
                      ((_terms[0], _terms[0]), 0), ((_terms[2], _terms[0]), None)])
    def test_default_and_overrides(self, sort, updates):
        """Overwriting or clearing a rule changes exactly the affected pairs."""
        actions = _actions(sort)
        table = OrbitMap(default=None, sort=sort)
        latest = {}
        for key, index in updates:
            table[key] = None if index is None else key[index]
            orbit = _images(key, actions)
            # A rule that returns one endpoint must return that same
            # endpoint of every concrete pair in the orbit.
            if index is None:
                latest.pop(orbit, None)
            else:
                latest[orbit] = key, index

        # Distinct orbits are disjoint, so expanding the surviving rules
        # once gives every concrete lookup, including deletions.
        explicit = {pair: pair[index]
                    for orbit, (_, index) in latest.items() for pair in orbit}
        rules = [(key, key[index]) for key, index in latest.values()]
        self.assertEqual(len(table), len(latest))
        self.assertEqual(list(table.items()), rules)
        keys = [key for key, _ in rules]
        self.assertEqual(list(islice(table, len(keys) + 1)), keys)
        self.assertEqual(list(islice(reversed(table), len(keys) + 1)), keys[::-1])
        for pair in product(_pool, repeat=2):
            self.assertEqual(pair in table, pair in explicit)
            self.assertIs(table[pair], explicit.get(pair))

    @given(st.permutations(_terms), st.permutations(_terms),
           st.lists(st.integers(0, 2), max_size=10), st.lists(st.integers(0, 2), max_size=10))
    def test_rule_results_select_positions(self, original, query, picks, other):
        """The input slot supplying a result matters even if the result patterns match."""
        def answer(names, positions):
            return {"selected": [names[i] for i in positions]}

        table = OrbitMap([(original, answer(original, picks))])
        self.assertEqual(table[query], answer(query, picks))
        self.assertEqual(table, OrbitMap([(query, answer(query, picks))]))
        self.assertEqual(table == OrbitMap([(query, answer(query, other))]), picks == other)

    @given(_sort, _updates, _pair)
    def test_equality_under_transport(self, sort, updates, probe):
        """Equivalent representatives give equal maps until an answer changes."""
        move = _actions(sort)[-1]
        left, right = OrbitMap(default=None, sort=sort), OrbitMap(default=None, sort=sort)
        for key, index in updates:
            renamed = tuple(move[x] for x in key)
            left[key] = None if index is None else key[index]
            right[renamed] = None if index is None else renamed[index]
        self.assertEqual(left, right)
        right[probe] = probe[0] if left[probe] is None else None
        self.assertNotEqual(left, right)

    @given(_sort, _word, _word, st.sets(_atom))
    def test_only_movable_free_names_require_a_source(self, sort, key, values, hidden):
        """A result can add fixed names and private names, never arbitrary movable ones."""
        result = Nom(hidden, values)
        moving = {x for x in values if x not in hidden and sort in (None, x.sort)}
        if moving:
            self.assertRaises(ValueError, OrbitMap, default=result, sort=sort)
        else:
            self.assertEqual(OrbitMap(default=result, sort=sort)[key], result)
        partial = OrbitMap(sort=sort)
        if moving.issubset(key):
            partial[key] = result
            self.assertEqual(partial[key], result)
        else:
            with self.assertRaises(ValueError):
                partial[key] = result
            self.assertNotIn(key, partial)
