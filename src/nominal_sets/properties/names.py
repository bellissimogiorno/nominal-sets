"""Check how swapping names affects lists and which names stay visible.

Name, NameSet, Equivar and Utilities properties from the Haskell suite.

All atoms in these laws have one sort. A small pool allows a name drawn
for a swap to occur zero, one or several times in the target. A separate
pool supplies genuinely fresh endpoints without discarding examples.

Original QuickCheck laws in nom 0.1.0.2
https://github.com/bellissimogiorno/nominal/blob/master/src/Language/Nominal/Properties/NameSpec.hs
https://github.com/bellissimogiorno/nominal/blob/master/src/Language/Nominal/Properties/NameSetSpec.hs
https://github.com/bellissimogiorno/nominal/blob/master/src/Language/Nominal/Properties/EquivarSpec.hs
https://github.com/bellissimogiorno/nominal/blob/master/src/Language/Nominal/Properties/UtilitiesSpec.hs

Find test commands and coverage in ../../../docs/PROPERTIES.md
https://github.com/bellissimogiorno/nominal-sets/blob/main/docs/PROPERTIES.md

Explore the operations in ../../../docs/CORE.md#names-in-python-data
https://github.com/bellissimogiorno/nominal-sets/blob/main/docs/CORE.md#names-in-python-data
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

from unittest import TestCase

from hypothesis import given, strategies as st

from .. import Labelled, OrbitMap, apart, orbit_key, orbit_representatives, rewrite, support, swap
from .strategies import atom_pool, witness

_atom = st.sampled_from(atom_pool())
_fresh = st.sampled_from(atom_pool(2))
_atoms = st.lists(_atom, max_size=12)
_entry = st.builds(Labelled, _atom, st.text(max_size=8))
_entries = st.lists(_entry, max_size=10)
_flags = st.lists(st.builds(Labelled, _atom, st.booleans()), max_size=4)


class NameLaws(TestCase):
    @given(_entry, st.text())
    def test_relabel(self, old, label):
        """prop_namelabel overwrites the label while retaining its atom."""
        new = old.with_label(label)
        self.assertEqual(new.label, label)
        self.assertIs(new.name, old.name)
        self.assertEqual(support(new), {old.name})

    def test_distinct_names(self):
        """prop_twonames finds distinct atoms even with identical display hints."""
        a, b = witness(st.tuples(_atom, _atom), lambda pair: pair[0] != pair[1])
        self.assertEqual(a.hint, b.hint)
        self.assertNotEqual(a, b)

    def test_visible_swap(self):
        """prop_singleswap finds a list changed by one transposition."""
        a, b, xs = witness(st.tuples(_atom, _atom, _entries),
                           lambda case: swap(case[2], case[0], case[1]) != case[2])
        self.assertNotEqual(a, b)
        self.assertTrue(any(x.name in (a, b) for x in xs))
        self.assertNotEqual(swap(xs, a, b), xs)

    @given(_fresh, _fresh, st.tuples(_entry, _entry, _entry))
    def test_fresh_swap(self, a, b, triple):
        """prop_freshswap fixes a triple when both atoms are fresh for it."""
        self.assertEqual(swap(triple, a, b), triple)

    @given(_atom, _atom, _entries)
    def test_swap_twice(self, a, b, xs):
        """prop_doubleswap undoes a swap even at repeated occurrences."""
        self.assertEqual(swap(swap(xs, a, b), a, b), xs)

    @given(_atom, _fresh, _fresh, _entry)
    def test_fresh_intermediate(self, a, b, c, x):
        """prop_doubleswap_fresh' can rename a single atom via a fresh one."""
        self.assertEqual(swap(swap(x, b, a), c, b), swap(x, c, a))

    @given(_atom, _fresh, _fresh, _entries)
    def test_fresh_intermediate_list(self, a, b, c, xs):
        """prop_doubleswap_fresh also preserves sharing throughout a list."""
        self.assertEqual(swap(swap(xs, b, a), c, b), swap(xs, c, a))

    @given(_atom, _atom, _entries)
    def test_symmetry(self, a, b, xs):
        """prop_swap_symm exchanges its endpoints in either order."""
        self.assertEqual(swap(xs, a, b), swap(xs, b, a))


class SupportLaws(TestCase):
    @given(_flags, _flags)
    def test_labelled(self, left, right):
        """prop_supp_apart implies disjoint entries even with semantic labels."""
        # Equal entries require equal atoms. Distinct labels on the same
        # atom can still make the entry sets disjoint, so only one direction
        # follows. Check the support calculation even for overlapping inputs.
        disjoint = {x.name for x in left}.isdisjoint(x.name for x in right)
        self.assertEqual(apart(left, right), disjoint)
        if disjoint:
            self.assertTrue(set(left).isdisjoint(right))

    @given(_atoms, _atoms)
    def test_atoms(self, left, right):
        """prop_supp_apart_atom is an equivalence for unlabelled atoms."""
        self.assertEqual(apart(left, right), set(left).isdisjoint(right))


class OrbitLaws(TestCase):
    @given(_atoms)
    def test_singletons(self, xs):
        """prop_atoms_one_orbit gives exactly one rule for a nonempty list."""
        self.assertEqual(list(orbit_representatives(xs)), xs[:1])
        table = OrbitMap((x, x) for x in xs)
        self.assertEqual(len(table), int(bool(xs)))
        for x in xs:
            self.assertIs(table[x], x)

    @given(st.lists(st.tuples(_atom, _atom), max_size=12))
    def test_pairs(self, pairs):
        """prop_atomssq_orbit separates equal pairs from distinct pairs."""
        table = OrbitMap((pair, pair[1]) for pair in pairs)
        first = {}
        for a, b in pairs:
            first.setdefault(a == b, (a, b))
        self.assertEqual(list(orbit_representatives(pairs)), list(first.values()))
        kinds = set(first)
        self.assertEqual(len(table), len(kinds))
        self.assertEqual(len({orbit_key(pair) for pair in pairs}), len(kinds))
        for a, b in pairs:
            self.assertIs(table[a, b], b)


class RewriteLaws(TestCase):
    @given(st.lists(st.integers()))
    def test_successor(self, numbers):
        """prop_test_rewrite1 increments every integer of a list once."""
        self.assertEqual(rewrite(numbers, int, lambda x: x + 1),
                         [n + 1 for n in numbers])

    @given(st.lists(st.builds(Labelled, _atom, st.integers()), max_size=12))
    def test_successor_in_label(self, entries):
        """prop_test_rewrite2 reaches an integer nested inside each label."""
        self.assertEqual(rewrite(entries, int, lambda x: x + 1),
                         [Labelled(x.name, x.label + 1) for x in entries])
