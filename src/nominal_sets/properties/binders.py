"""Check that opening and renaming binders keep free names free.

Hypothesis versions of Language.Nominal.Properties.AbsSpec and UnifySpec.

Haskell's concretion operation is Abs.open_at. For a labelled abstraction
we keep the binder's integer label alongside its body. Labels on individual
occurrences are data too, independent of the atom's display hint.

Original QuickCheck laws in nom 0.1.0.2
https://github.com/bellissimogiorno/nominal/blob/master/src/Language/Nominal/Properties/AbsSpec.hs
https://github.com/bellissimogiorno/nominal/blob/master/src/Language/Nominal/Properties/UnifySpec.hs

Find test commands and coverage in ../../../docs/PROPERTIES.md
https://github.com/bellissimogiorno/nominal-sets/blob/main/docs/PROPERTIES.md

Explore abstraction and matching in ../../../docs/CORE.md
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

from hypothesis import example, given, strategies as st

from nominal_sets import (
    Abs, CaptureError, Labelled, Name, Nom, Permutation, abs_to_nom, fuse, nom_to_abs,
    substitute_many, support, swap, unfuse, unify,
)

from .strategies import atom_pool, witness


# Reusing the same pool for declarations and occurrences generates unused
# parameters, repeated occurrences and names free in only one of two bodies.
_pool = atom_pool(5)
_atom = st.sampled_from(_pool)
_atoms = st.lists(_atom, max_size=8)
_locals = st.lists(_atom, unique=True)
_labelled = st.lists(st.builds(Labelled, _atom, st.integers()), max_size=8)
_label_and_body = st.tuples(st.integers(), _labelled)
_labelled_abs = st.builds(Abs, _atom, _label_and_body)


@dataclass(frozen=True)
class _Annotated:
    term: object
    note: list[Name]


class BinderRecords(TestCase):
    @given(_atom, _atoms, _atoms)
    @example(_pool[0], [_pool[0]], [_pool[0]])
    def test_annotation_scope(self, x, body, note):
        """Only an annotation inside the binder can refer to its parameter."""
        for bind, local in ((Abs, x), (Nom, [x])):
            outside = _Annotated(bind(local, body), note)
            inside = bind(local, _Annotated(body, note))
            self.assertEqual(support(outside), (set(body) - {x}) | set(note))
            self.assertEqual(support(inside), (set(body) | set(note)) - {x})
            if x in note:
                with self.assertRaises(CaptureError):
                    Nom([x], outside).release()
            fresh = x.fresh()
            moved = [fresh if n is x else n for n in note]
            self.assertEqual(swap(outside, x, fresh), _Annotated(outside.term, moved))

    @given(_atom, _locals, _atoms)
    def test_open_after_matching(self, x, names, body):
        """Matching a binder and opening it lets us add free uses of its original names."""
        for term, extra in ((Abs(x, body), [x]), (Nom(names, body), names)):
            match term:
                case Abs() | Nom():
                    local, opened = term.open()
                    result = type(term)(local, (opened, extra))
            self.assertEqual(support(result), set(body) | set(extra))
            self.assertEqual(result, term.map(lambda value: (value, extra)))


def _split_after_labelled_fusion(pair):
    """Model the original labelled API's choice of one label for two binders.

    Ordinary Python fusion preserves both components in full. The upstream
    counterexample concerns a different convention, retaining only the left
    binder label on fusion and copying that label to both binders on splitting.
    """
    def keep_left_label(parts):
        (label, xs), (_, ys) = parts
        return label, (xs, ys)

    def copy_label(body):
        label, (xs, ys) = body
        return (label, xs), (label, ys)

    fused = fuse(*pair).map(keep_left_label)
    return unfuse(fused.map(copy_label))


class AbstractionLaws(TestCase):
    @given(_atom, _atoms, _atoms)
    def test_fuse(self, name, xs, ys):
        """prop_fuse shares a binder across both components of a pair."""
        self.assertEqual(fuse(Abs(name, xs), Abs(name, ys)), Abs(name, (xs, ys)))

    @given(_atom, _atoms)
    def test_rebind_after_opening(self, name, body):
        """prop_Abs_Conc recovers an abstraction after opening at a fresh name."""
        scope = Abs(name, body)
        fresh = name.fresh()
        self.assertEqual(Abs(fresh, scope.open_at(fresh)), scope)

    @given(_atom, _atoms)
    def test_alpha_conversion(self, name, body):
        """prop_Abs_alpha renames the parameter and its occurrences together."""
        fresh = name.fresh()
        self.assertEqual(Abs(name, body), Abs(fresh, swap(body, name, fresh)))

    @given(_atom, _atoms)
    def test_open_at_original(self, name, body):
        """prop_Conc_Abs opens an abstraction at its original parameter."""
        self.assertEqual(Abs(name, body).open_at(name), body)

    @given(_atom, _atoms)
    def test_open_at_fresh(self, name, body):
        """prop_Conc_Abs_swap opens at a fresh name by swapping parameters."""
        fresh = name.fresh()
        self.assertEqual(Abs(name, body).open_at(fresh), swap(body, name, fresh))

    @given(_atom, _atoms, _atoms)
    def test_fuse_after_unfuse(self, name, xs, ys):
        """prop_fuse_unfuse_Abs recovers an abstraction over a pair."""
        scope = Abs(name, (xs, ys))
        self.assertEqual(fuse(*unfuse(scope)), scope)

    @given(_atom, _atom, _atoms, _atoms)
    @example(_pool[0], _pool[1], [_pool[1]], [_pool[0]])
    def test_unfuse_after_fuse(self, a, b, xs, ys):
        """prop_unfuse_fuse_Abs preserves even crosswise free occurrences."""
        pair = Abs(a, xs), Abs(b, ys)
        self.assertEqual(unfuse(fuse(*pair)), pair)

    def test_label_loss(self):
        """prop_unfuse_fuse_Abs' finds a pair that loses the right label."""
        pair = witness(st.tuples(_labelled_abs, _labelled_abs),
                       lambda p: _split_after_labelled_fusion(p) != p)
        left, right = _split_after_labelled_fusion(pair)
        self.assertEqual(left, pair[0])
        self.assertNotEqual(right, pair[1])
        self.assertEqual(right.map(lambda row: row[0]), left.map(lambda row: row[0]))
        self.assertEqual(right.map(lambda row: row[1]), pair[1].map(lambda row: row[1]))

    @given(_labelled_abs)
    def test_abs_to_nom(self, scope):
        """prop_abs_to_nom makes the parameter private and then rebinds it."""
        private = abs_to_nom(scope)
        locals_, (name, body) = private.open()
        self.assertIn(name, locals_)
        self.assertEqual(body, scope.open_at(name))
        self.assertEqual(nom_to_abs(private), scope)

    @given(_atom, _label_and_body, st.none() | _locals)
    def test_nom_to_abs(self, name, body, names):
        """prop_nom_to_abs compares the opened pairs up to permutation."""
        # Like Haskell's unrestricted conversion, compare observations of
        # arbitrary scopes, even when other private names occur in the body.
        # The opened pair retains all dependencies between occurrences.
        locals_ = (name.fresh(), name) if names is None else names
        private = Nom(locals_, (name, body))
        _, opened = private.open()
        _, restored = abs_to_nom(Abs(*opened)).open()
        p = unify(opened, restored)
        self.assertIsNotNone(p)
        self.assertEqual(p.apply(opened), restored)

        # Python's public conversion must also preserve the *closed* scope.
        # Capturing a public parameter or leaking another local is an error.
        if name not in locals_ or (support(body) & set(locals_)) - {name}:
            with self.assertRaises(CaptureError):
                nom_to_abs(private)
        else:
            scope = nom_to_abs(private)
            self.assertEqual(scope, Abs(name, body))
            self.assertEqual(abs_to_nom(scope), private)


class UnificationLaws(TestCase):
    def test_unification_can_fail(self):
        """prop_l_l' finds labelled lists that no permutation can match."""
        # Keep length and labels equal to expose a mismatch in sharing.
        def lists(case):
            a, b, c, label = case
            x, y, z = (Labelled(n, label) for n in (a, b, c))
            return [x, x], [y, z]

        xs, ys = witness(st.tuples(_atom, _atom, _atom, st.integers()).map(lists),
                         lambda pair: unify(*pair) is None)
        self.assertNotEqual(ys[0].name, ys[1].name)
        self.assertIsNone(unify(xs, ys))

    @given(_locals, _locals, _atoms)
    def test_restrictions_commute(self, first, second, body):
        """prop_res_res combines two restrictions in either order."""
        left = Nom(first, body).restrict(second)
        right = Nom(second, body).restrict(first)
        self.assertEqual(left, Nom(first, body).bind(lambda xs: Nom(second, xs)))
        self.assertEqual(left, Nom(set(first).union(second), body))
        self.assertEqual(support(left), set(body).difference(first, second))
        self.assertEqual(unify(left, right), Permutation())
        self.assertEqual(left, right)

    @given(_locals, _labelled)
    def test_restrict_after_opening(self, names, body):
        """prop_res_unres restores the private names from a single opening."""
        scope = Nom(names, body)
        restored = Nom(*scope.open())
        self.assertEqual(unify(scope, restored), Permutation())
        self.assertEqual(scope, restored)

    @given(st.lists(_atom, max_size=5), st.lists(_atom, max_size=5),
           st.permutations(_pool))
    def test_unifier_action(self, xs, ys, shuffled):
        """prop_unify_ren applies each successful witness to the source list."""
        # Include a guaranteed match as well as an independent target.
        # First occurrence indices give a simple oracle for repeated names.
        renaming = dict(zip(_pool, shuffled))
        pattern = [xs.index(x) for x in xs]
        for target in (ys, [renaming[x] for x in xs]):
            p = unify(xs, target)
            target_pattern = [target.index(y) for y in target]
            self.assertEqual(p is not None, pattern == target_pattern)
            if p is not None:
                self.assertEqual(p.apply(xs), target)

    @given(st.builds(Name, st.text()))
    def test_identity_extension(self, name):
        """prop_renId adding a fixed point leaves the identity unchanged."""
        self.assertEqual(Permutation.from_partial({name: name}), Permutation())

    def _check_freshening(self, value):
        # The swaps are disjoint because every target is globally fresh.
        # Substitution touches only free uses, even under an abstraction.
        fresh = {name: name.fresh() for name in support(value)}
        swapped = value
        for old, new in fresh.items():
            swapped = swap(swapped, old, new)
        self.assertEqual(swapped, Permutation.from_partial(fresh).apply(value))
        self.assertEqual(swapped, substitute_many(value, fresh))
        self.assertEqual(support(swapped), set(fresh.values()))

    @given(st.lists(_atoms, max_size=5))
    def test_freshen_lists(self, values):
        """prop_fresh_ren_atmlistlist freshens names shared across lists."""
        self._check_freshening(values)

    @given(_atom, _atoms)
    def test_freshen_abstraction(self, name, body):
        """prop_fresh_ren_absatmlist freshens only the free names of a body."""
        self._check_freshening(Abs(name, body))
