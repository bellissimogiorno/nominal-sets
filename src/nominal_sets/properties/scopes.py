"""Check which names stay private when scopes are opened, shared or combined.

Hypothesis versions of the active laws in Language.Nominal.Properties.NomSpec.

Haskell compares two Nom computations by running each separately. Python
compares scopes up to alpha-equivalence, so we explicitly open them twice
when a law observes the identities produced by two runs. For each upstream
expectFailure we ask Hypothesis to find a witness against the proposed law.

https://github.com/bellissimogiorno/nominal/blob/master/src/Language/Nominal/Properties/NomSpec.hs

Find test commands and coverage in ../../../docs/PROPERTIES.md
https://github.com/bellissimogiorno/nominal-sets/blob/main/docs/PROPERTIES.md

Work through the examples in ../../../docs/CORE.md#working-with-scopes
https://github.com/bellissimogiorno/nominal-sets/blob/main/docs/CORE.md#working-with-scopes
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

from copy import copy
from unittest import TestCase

from hypothesis import given, strategies as st

from nominal_sets import (
    CaptureError, Labelled, Nom, apart, fresh_for, freshen, orbit_key, support, swap,
)

from .strategies import atom_pool, witness


# A shared pool makes repeated occurrences, unused declarations and shadowing
# common. Distinct names can still have the same display hint.
_atom = st.sampled_from(atom_pool(5))
_atoms = st.lists(_atom, max_size=8)
_locals = st.lists(_atom, unique=True)
_scopes = st.builds(Nom, _locals, _atoms)

# Haskell's Name Int carries an observable label independent of the atom.
# Keep those labels in the data since Python's Name.hint is only for display.
_labelled = st.lists(st.builds(Labelled, _atom, st.integers()), max_size=8)
_labelled_scopes = st.builds(Nom, _locals, _labelled)


def _openings_agree(scope):
    return scope.open()[1] == scope.open()[1]


def _swap_fresh(values, left_hint="", right_hint=""):
    return Nom.fresh(left_hint).bind(
        lambda a: Nom.fresh(right_hint).map(lambda b: swap(values, a, b))
    ).release()


class ScopeFreshness(TestCase):
    @given(_atom)
    def test_split_scope(self, name):
        """prop_split_scope binds the same source name in two separate scopes."""
        left = Nom([name], name)
        right = Nom([name], name)
        distinct = left.bind(lambda a: right.map(lambda b: a != b))
        self.assertTrue(distinct.release())

    def test_independent_observations(self):
        """prop_x_neq_x finds a scope whose two runs give unequal bodies."""
        scope = witness(_labelled_scopes, lambda x: not _openings_agree(x))
        self.assertFalse(_openings_agree(scope))
        self.assertEqual(scope, scope)
        self.assertEqual(scope, Nom(*scope.open()))

    @given(_atom)
    def test_fresh_neq(self, name):
        """prop_fresh_neq distinguishes a new name from an existing one."""
        self.assertTrue(Nom.fresh(name.hint).map(lambda a: name != a).release())

    @given(st.text())
    def test_fresh_twice(self, hint):
        """prop_fresh_neq' evaluates the same fresh allocation twice."""
        scope = Nom.fresh(hint)
        self.assertFalse(_openings_agree(scope))

    @given(st.text())
    def test_open_once(self, hint):
        """prop_fresh_neq'' shares one name after leaving the scope."""
        (local,), value = Nom.fresh(hint).open()
        self.assertEqual(value, local)
        self.assertEqual(copy(value), value)

    @given(st.text())
    def test_share_inside_scope(self, hint):
        """prop_fresh_eq uses the same fresh result twice inside one computation."""
        pair = Nom.fresh(hint).map(lambda a: (a, a))
        self.assertTrue(pair.map(lambda xs: xs[0] == xs[1]).release())

    @given(_atom, _atom)
    def test_occurs_in_pair(self, a, b):
        """prop_freshFor1 rules out freshness for a pair containing the name."""
        self.assertFalse(fresh_for(a, (a, b)))

    @given(_atom)
    def test_fresh_for_new_name(self, name):
        """prop_freshFor2 makes a prior name fresh for a later allocation."""
        self.assertTrue(Nom.fresh().map(lambda a: fresh_for(name, a)).release())

    @given(_labelled)
    def test_new_default(self, values):
        """prop_new' swaps two fresh names with the same default label."""
        self.assertEqual(_swap_fresh(values), values)

    def test_one_fresh_is_insufficient(self):
        """prop_not_new' finds a swap that moves names in the list."""
        def changes_list(case):
            values, b = case
            return Nom.fresh().map(lambda a: swap(values, a, b) != values).release()

        values, b = witness(st.tuples(_labelled, _atom), changes_list)
        self.assertIn(b, [entry.name for entry in values])
        self.assertTrue(changes_list((values, b)))

    @given(st.integers(), st.integers(), _labelled)
    def test_new(self, left, right, values):
        """prop_new varies the display labels of both fresh names."""
        self.assertEqual(_swap_fresh(values, str(left), str(right)), values)

    @given(_atom, _atoms)
    def test_fresh_for_list(self, name, values):
        """prop_freshFor_notElem equates freshness with absence from a name list."""
        self.assertEqual(fresh_for(name, values), name not in values)


class ScopeSupport(TestCase):
    @given(_locals, _atoms)
    def test_restrict_list(self, names, values):
        """prop_support_nom_atmlist removes precisely the declared names."""
        self.assertEqual(support(Nom(names, values)), set(values) - set(names))

    @given(_locals, _scopes)
    def test_restrict_scope(self, names, inner):
        """prop_support_nom_nomatmlist restricts the free names of an inner scope."""
        self.assertEqual(support(Nom(names, inner)), support(inner) - set(names))

    @given(_atoms)
    def test_freshen_list(self, values):
        """prop_freshen_apart_atmlist separates support while preserving sharing."""
        names, fresh = freshen(values).open()
        self.assertTrue(apart(values, fresh))
        self.assertEqual(orbit_key(values), orbit_key(fresh))
        self.assertEqual(names, tuple(dict.fromkeys(fresh)))

    @given(_scopes)
    def test_freshen_scope(self, scope):
        """prop_freshen_apart_nom_atmlist freshens only free names of a scope."""
        names, fresh = freshen(scope).open()
        self.assertTrue(apart(scope, fresh))
        self.assertEqual(orbit_key(scope), orbit_key(fresh))
        # Inner locals stay bound there. Only the outer scope gets a slot
        # for each distinct free name, in order of first use.
        inner, values = fresh.open()
        self.assertEqual(names, tuple(dict.fromkeys(a for a in values if a not in inner)))

    @given(_atoms)
    def test_freshen_disjoint(self, values):
        """prop_freshen_apart_disjoint checks list membership independently of support."""
        _, fresh = freshen(values).open()
        self.assertTrue(set(values).isdisjoint(fresh))

    @given(_scopes)
    def test_triviality(self, scope):
        """prop_isTrivial_equal compares the support and observation tests."""
        self.assertEqual(scope.is_trivial(), _openings_agree(scope))

    def test_nontrivial_by_support(self):
        """prop_isTrivial_sane finds a local that would escape on release."""
        scope = witness(_scopes, lambda x: not x.is_trivial())
        names, values = scope.open()
        self.assertFalse(set(names).isdisjoint(values))
        with self.assertRaises(CaptureError):
            scope.release()

    def test_nontrivial_by_equality(self):
        """prop_isTrivial_sane' finds distinct results of independent openings."""
        scope = witness(_scopes, lambda x: not _openings_agree(x))
        self.assertNotEqual(scope.open()[1], scope.open()[1])
        self.assertFalse(scope.is_trivial())


# Python represents Maybe [a] by None or a list (including the empty list).
# A present list needs no additional wrapper when the scope moves outside.
def _scope_outside_optional(value):
    return Nom.pure(None) if value is None else value


def _scope_inside_optional(scope):
    names, values = scope.open()
    return None if values is None else Nom(names, values)


def _optional_labels(value):
    """Observe only presence and labels, as in the Haskell round trips."""
    if value is None:
        return None
    _, entries = value.open()
    return None if entries is None else [entry.label for entry in entries]


def _levels(scope):
    """Classify each occurrence by its binder, keeping free names intact."""
    outer, inner_scope = scope.open()
    inner, values = inner_scope.open()
    return [2 if a in inner else 1 if a in outer else a for a in values]


class ScopeTransposition(TestCase):
    @given(st.builds(Nom, _locals, st.none() | _labelled))
    def test_optional_inside(self, scope):
        """prop_transposeNomMaybe moves an optional list out of Nom and back."""
        result = _scope_outside_optional(_scope_inside_optional(scope))
        self.assertEqual(_optional_labels(result), _optional_labels(scope))
        # Alpha equality additionally checks free identities and sharing.
        self.assertEqual(result, scope)

    @given(st.none() | _labelled_scopes)
    def test_optional_outside(self, value):
        """prop_transposeMaybeNom moves an optional list under Nom and back."""
        result = _scope_inside_optional(_scope_outside_optional(value))
        self.assertEqual(_optional_labels(result), _optional_labels(value))
        self.assertEqual(result, value)

    @given(_scopes)
    def test_list(self, scope):
        """prop_transposeNomList preserves which list entries refer to locals."""
        names, values = scope.open()
        distributed = scope.distribute()
        new_names, new_values = Nom.collect(distributed).open()
        # Two occurrences of one private name can split into distinct locals
        # when distributed. Compare binding levels, retaining every free name.
        self.assertEqual(
            [None if a in names else a for a in values],
            [None if a in new_names else a for a in new_values],
        )

    @given(st.builds(Nom, _locals, _scopes))
    def test_nested_scopes(self, scope):
        """prop_transposeNomNom restores binding depths after two exchanges."""
        levels = _levels(scope)
        once = scope.transpose()
        exchange = {1: 2, 2: 1}
        self.assertEqual(_levels(once), [exchange.get(a, a) for a in levels])
        twice = once.transpose()
        self.assertEqual(_levels(twice), levels)
        self.assertEqual(twice, scope)
