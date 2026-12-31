"""Check type preservation and substitution in System F programs.

Hypothesis laws from SystemFSpec and SubSpec in Haskell's nom package.

The two suites share nine substitution laws. Each is run once here. The
original QuickCheck name starts each test's docstring, including the primes
that distinguish substitution into a type from substitution into a term.

Use types() and terms() for raw syntax, including shadowing and ill-typed
applications. Use judgements() to draw a term and its expected type together.

https://github.com/bellissimogiorno/nominal/blob/master/src/Language/Nominal/Properties/Examples/SystemFSpec.hs
https://github.com/bellissimogiorno/nominal/blob/master/src/Language/Nominal/Properties/SubSpec.hs

Find test commands and coverage in ../../../docs/PROPERTIES.md
https://github.com/bellissimogiorno/nominal-sets/blob/main/docs/PROPERTIES.md

Follow a type check and a reduction in ../../../docs/SYSTEM_F.md
https://github.com/bellissimogiorno/nominal-sets/blob/main/docs/SYSTEM_F.md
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

from hypothesis import example, given, settings, strategies as st

from nominal_sets import Abs, Labelled, Name, alpha_eq, fresh_for, substitute, support, swap
from nominal_sets import system_f as f

from .strategies import witness


# Fixed closed judgements for the generator. Construct the expected types
# independently of the type checker.
_identity_type = f.tall("X", lambda a: f.Arrow(a, a))
_identity = f.tlam("X", lambda a: f.lam("x", a, lambda x: x))
_self_application = f.lam("x", _identity_type, lambda x: f.App(f.TApp(x, _identity_type), x))

# Small shared pools make binding, repeated occurrences and collisions common.
# The term substitution laws target x. Its closed annotation means that moving
# x under a type binder cannot change which type its annotation denotes.
_a, _b = f.tvar("A"), f.tvar("B")
_x, _y, _z = f.var("x", _identity_type), f.var("y", _a), f.var("z", _b)
_type_variables = st.sampled_from((_a, _b))
_variables = st.sampled_from((_x, _y, _z))


def types():
    """Draw a type with arrows and quantifiers over a shared pool of names."""
    return st.recursive(
        _type_variables,
        lambda sub: st.one_of(
            st.builds(f.Arrow, sub, sub),
            st.builds(lambda a, body: f.All(Abs(a.name, body)), _type_variables, sub),
        ),
        max_leaves=5,
    )


_annotations = types()


def terms():
    """Draw syntax with both kinds of binder and both kinds of application."""
    return st.recursive(
        _variables,
        lambda sub: st.one_of(
            st.builds(f.App, sub, sub),
            st.builds(f.TApp, sub, _annotations),
            st.builds(lambda x, body: f.Lam(x.annotation, Abs(x.name, body)), _variables, sub),
            st.builds(lambda a, body: f.TLam(Abs(a.name, body)), _type_variables, sub),
        ),
        max_leaves=6,
    )


@st.composite
def judgements(draw):
    """Build (term, type) by the typing rules, without consulting type_of.

    Generate the argument of a beta redex first. Its type determines the
    parameter type when drawing the body. A type abstraction extends only
    the types available to subsequent binders, so a free variable's type
    never depends on a locally abstracted type.
    """
    def derive(depth, variables, parameters):
        if depth == 0:
            rule = "variable"
        else:
            rule = draw(st.sampled_from((
                "variable", "constant", "lambda", "apply", "abstract", "instantiate", "neutral",
            )))
        if rule == "variable":
            x = draw(st.sampled_from(variables))
            return x, x.annotation
        if rule == "constant":
            return draw(st.sampled_from((
                (_identity, _identity_type), (f.zero, f.nat),
                (_self_application, f.Arrow(_identity_type, _identity_type)),
            )))
        if rule == "abstract":
            a = f.tvar("A")
            body, result = derive(depth - 1, variables, (*parameters, a))
            return f.TLam(Abs(a.name, body)), f.All(Abs(a.name, result))
        if rule == "neutral":
            # A polymorphic free head leaves its argument visible. Instantiate
            # it locally so its own annotation stays closed under every Λ.
            arg, domain = derive(depth - 1, variables, parameters)
            return f.App(f.TApp(_x, domain), arg), domain
        if rule == "apply":
            arg, annotation = derive(depth - 1, variables, parameters)
        else:
            arg = None
            annotation = draw(st.sampled_from(parameters) | _annotations)
        if rule == "instantiate":
            # Both a reducible type application and a neutral one have T → T.
            fn = draw(st.sampled_from((_identity, _x)))
            return f.TApp(fn, annotation), f.Arrow(annotation, annotation)
        x = f.var("x", annotation)
        body, result = derive(depth - 1, (*variables, x), parameters)
        fn = f.Lam(annotation, Abs(x.name, body))
        if arg is not None:
            return f.App(fn, arg), result
        return fn, f.Arrow(annotation, result)

    return derive(3, (_x, _y, _z), (_a, _b))


def _fresh(candidate: Name, value: object) -> Name:
    """Reuse a bound name when possible to exercise capture avoidance."""
    return candidate if fresh_for(candidate, value) else candidate.fresh()


class SystemFSubstitution(TestCase):
    """The substitution laws common to SystemFSpec and SubSpec."""

    @given(types())
    def test_type_identity_in_type(self, typ):
        """prop_sub_id_typevar' replacing A by A preserves a type."""
        self.assertEqual(f.substitute_type(typ, _a.name, _a), typ)

    @given(terms())
    def test_term_identity_in_term(self, term):
        """prop_sub_id_termvar replacing x by itself preserves a term."""
        self.assertEqual(f.substitute_term(term, _x.name, _x), term)

    @given(terms())
    def test_type_identity_in_term(self, term):
        """prop_sub_id_typevar replacing A by A preserves annotations too."""
        self.assertEqual(f.substitute_type(term, _a.name, _a), term)

    @given(types(), types())
    def test_fresh_type_in_type(self, typ, replacement):
        """prop_sub_fresh_typevar' a fresh type name has no free uses in the type."""
        name = _fresh(_a.name, typ)
        self.assertEqual(f.substitute_type(typ, name, replacement), typ)

    @given(terms(), types())
    def test_fresh_type_in_term(self, term, replacement):
        """prop_sub_fresh_typevar a fresh type name has no free uses in the term."""
        name = _fresh(_a.name, term)
        self.assertEqual(f.substitute_type(term, name, replacement), term)

    @given(terms(), terms())
    def test_fresh_term_in_term(self, term, replacement):
        """prop_sub_fresh_termvar a fresh variable has no free uses to replace."""
        name = _fresh(_x.name, term)
        self.assertEqual(f.substitute_term(term, name, replacement), term)

    @given(types())
    @example(f.All(Abs(_b.name, f.Arrow(_a, _b))))
    def test_type_renaming_in_type(self, typ):
        """prop_sub_perm_typevar' type renaming agrees with a fresh swap."""
        name = _fresh(_b.name, typ)
        renamed = f.substitute_type(typ, _a.name, f.TVar(name))
        self.assertEqual(renamed, swap(typ, _a.name, name))

    @given(terms())
    @example(f.TLam(Abs(_b.name, f.TApp(_x, _a))))
    def test_type_renaming_in_term(self, term):
        """prop_sub_perm_typevar'' the same swap reaches type arguments and annotations."""
        name = _fresh(_b.name, term)
        renamed = f.substitute_type(term, _a.name, f.TVar(name))
        self.assertEqual(renamed, swap(term, _a.name, name))

    @given(terms())
    @example(f.Lam(_y.annotation, Abs(_y.name, f.App(_x, _y))))
    def test_term_renaming_in_term(self, term):
        """prop_sub_perm_termvar renaming to a fresh term name agrees with swapping."""
        name = _fresh(_y.name, term)
        renamed = f.Var(name, _x.annotation)
        self.assertEqual(f.substitute_term(term, _x.name, renamed), swap(term, _x.name, name))


class TypingAndReduction(TestCase):
    def test_identity_requires_a_type_argument(self):
        """prop_untypeable id id lacks an explicit type argument."""
        self.assertIsNone(f.try_type_of(f.App(_identity, _identity)))

    def test_some_terms_have_no_type(self):
        """prop_all_typeable find a counterexample to universal typeability."""
        bad = witness(terms(), lambda term: not f.typeable(term))
        self.assertIsNone(f.try_type_of(bad))
        self.assertIsNone(f.nf(bad))

    @given(judgements())
    def test_typed_terms_normalise(self, judgement):
        """prop_typeable_nf each generated typing derivation admits a normal form."""
        term, expected = judgement
        self.assertEqual(f.type_of(term), expected)
        self.assertTrue(f.normalisable(term))

    @given(terms() | judgements().map(lambda pair: pair[0]))
    def test_normalisable_terms_have_types(self, term):
        """prop_nf_typeable a successful normalisation requires a typing judgement."""
        normal = f.nf(term)
        self.assertEqual(f.typeable(term), normal is not None)
        if normal is not None:
            self.assertTrue(f.is_normal(normal))

    @given(judgements())
    def test_reduction_preserves_types(self, judgement):
        """prop_type_soundness the type is invariant along the reduction trace."""
        term, expected = judgement
        # Inspect every contraction, including reductions inside abstractions.
        trace = list(f.reductions(term))
        self.assertEqual(trace[0], term)
        for index, step in enumerate(trace):
            self.assertEqual(f.type_of(step), expected)
            self.assertEqual(f.is_normal(step), index == len(trace) - 1)
        self.assertEqual(f.nf(term), trace[-1])

    @given(judgements())
    def test_identity_preserves_type(self, judgement):
        """prop_id_type_unchanged the instantiated identity preserves its argument type."""
        term, expected = judgement
        applied = f.App(f.TApp(_identity, expected), term)
        self.assertEqual(f.type_of(applied), expected)

    @given(judgements())
    def test_identity_preserves_normal_form(self, judgement):
        """prop_app_id applying identity leaves the normal form unchanged."""
        term, expected = judgement
        applied = f.App(f.TApp(_identity, expected), term)
        self.assertEqual(f.normalise(applied), f.normalise(term))


class LexicalScopes(TestCase):
    @given(types(), types(), _type_variables, _type_variables, st.booleans())
    def test_shared_type_in_different_scopes(self, left, right, a, b, reuse):
        """Sharing an arrow child must not confuse its free and bound occurrences."""
        if reuse:
            right = left
        actual = f.Arrow(left, f.All(Abs(a.name, left)))
        expected = f.Arrow(right, f.All(Abs(b.name, right)))
        term = f.var("x", actual)
        if alpha_eq(actual, expected):
            f.check(term, expected)
        else:
            with self.assertRaises(f.TypingError):
                f.check(term, expected)
        self.assertEqual(f.typeable(f.TLam(Abs(a.name, term))), a.name not in support(actual))

    @given(types())
    @example(_a)
    @example(f.All(Abs(_a.name, _a)))
    def test_type_binder_crosses_a_parameter(self, annotation):
        """In λx:T. ΛA. x:T, a free A in T would change meaning at the use."""
        x = f.var("x", annotation)
        term = f.Lam(annotation, Abs(x.name, f.TLam(Abs(_a.name, x))))
        if _a.name in support(annotation):
            with self.assertRaises(f.TypingError):
                f.type_of(term)
        else:
            result = f.All(Abs(_a.name, annotation))
            self.assertEqual(f.type_of(term), f.Arrow(annotation, result))

    @given(types(), types())
    def test_shadowed_term_name_is_restored_for_siblings(self, outer, inner):
        """Reusing the outer atom for a nested declaration preserves the judgement and text."""
        x, z = f.var("x", outer), f.var("z", inner)
        argument = f.App(f.lam("y", outer, lambda _: z), x)

        def build(name):
            identity = f.Lam(inner, Abs(name, f.Var(name, inner)))
            return f.Lam(outer, Abs(x.name, f.App(identity, argument)))

        shadowed = build(x.name)
        separate = build(x.name.fresh())
        self.assertEqual(f.type_of(shadowed), f.Arrow(outer, inner))
        self.assertEqual(f.pretty(shadowed), f.pretty(separate))
        self.assertEqual(f.normalise(shadowed), f.Lam(outer, Abs(x.name, z)))


class DeepSyntax(TestCase):
    """Generate small descriptions of trees deeper than a typical call stack."""

    @settings(max_examples=10, deadline=None)
    @given(st.integers(510, 700), st.integers(1, 3))
    def test_reused_parameters_at_depth(self, layers, width):
        """The innermost parameter survives a type step and a term step."""
        # Reuse the exact same names at every declaration. A block of
        # ΛA. λx:A. ... contributes ∀A and one arrow per term binder.
        x = f.var("x", _a)
        term = f.App(f.TApp(_identity, _a), x)
        expected = _a
        for _ in range(layers):
            for _ in range(width):
                term = f.Lam(_a, Abs(x.name, term))
                expected = f.Arrow(_a, expected)
            term = f.TLam(Abs(_a.name, term))
            expected = f.All(Abs(_a.name, expected))

        normal = f.normalise(term, max_steps=2)
        f.check(normal, expected)
        self.assertFalse(support(normal))
        text = f.pretty(normal)
        self.assertEqual(text.count("Λ"), layers)
        self.assertEqual(text.count("λ"), layers * width)
        last = f"x{layers * width - 1}"
        self.assertTrue(text.endswith(f"λ{last}:A{layers - 1}. {last}"))

    @settings(max_examples=15, deadline=None)
    @given(st.integers(1020, 1600), st.booleans())
    def test_neutral_application_spine(self, depth, reducible):
        """Search every argument along f (f (... (f x))) and keep each f."""
        head = f.var("f", f.Arrow(_a, _a))
        term = f.App(f.TApp(_identity, _a), _y) if reducible else _y
        for _ in range(depth):
            term = f.App(head, term)
        self.assertEqual(f.is_normal(term), not reducible)
        result = f.normalise(term, max_steps=2 if reducible else 0)
        self.assertEqual(f.pretty(result), "f (" * (depth - 1) + "f y" + ")" * (depth - 1))


# Successor builds unreduced syntax. Also decode small iterators to check
# that their computational behaviour distinguishes them from zero.
_numerals = st.integers(0, 16)


class ChurchNumerals(TestCase):
    def test_zero_has_type_nat(self):
        """prop_typeof_zero zero is an iterator at every type."""
        self.assertEqual(f.type_of(f.zero), f.nat)

    @settings(deadline=None)
    @given(_numerals)
    def test_successor_is_nonzero(self, i):
        """prop_church_numerals0 successor always applies the step at least once."""
        successor = f.church(i + 1)
        self.assertNotEqual(successor, f.zero)
        if i < 8:
            self.assertEqual(f.decode_church(successor), i + 1)

    @given(_numerals)
    def test_successor_differs_from_predecessor(self, i):
        """prop_church_numerals1 adjacent Church numerals are distinct."""
        self.assertNotEqual(f.church(i + 1), f.church(i))

    @given(_numerals)
    def test_numerals_have_type_nat(self, i):
        """prop_church_numerals_type every Church numeral has type nat."""
        self.assertEqual(f.type_of(f.church(i)), f.nat)


_binder, _left, _right = Name("x"), Name("x"), Name("y")
_names = st.sampled_from((_binder, _left, _right))
_outside = st.sampled_from((_left, _right))
_bodies = st.lists(_names, max_size=8)
_labelled = st.builds(Labelled, _names, st.integers())


def _labelled_name(value):
    """Identify the whole labelled variable as a substitution site."""
    return value.name if isinstance(value, Labelled) else None


class NameSubstitution(TestCase):
    """Five further SubSpec cases about lists of names and binding."""

    @given(_labelled, _labelled)
    def test_substitute_source(self, old, new):
        """prop_sub_singleton1 replace the source and its label."""
        self.assertEqual(substitute([old], old.name, new, variable=_labelled_name), [new])

    @given(_labelled, _labelled)
    def test_substitute_destination(self, old, new):
        """prop_sub_singleton2 replacing an occurrence of the result changes nothing."""
        self.assertEqual(substitute([new], old.name, new, variable=_labelled_name), [new])

    @given(_outside, _outside, _bodies)
    def test_substitute_under_fresh_binder(self, old, new, body):
        """prop_sub_abs_1 a fresh binder allows substitution into its body."""
        self.assertEqual(
            substitute(Abs(_binder, body), old, new),
            Abs(_binder, substitute(body, old, new)),
        )

    def test_dropping_freshness_can_capture(self):
        """prop_sub_abs_1' find capture when the binder can equal the destination."""
        def captures(case):
            old, new, tail = case
            body = [_binder, old, new, *tail]
            return substitute(Abs(_binder, body), old, new) != Abs(
                _binder, substitute(body, old, new)
            )

        # Keep the source free so the witness isolates capture of the
        # destination. The shadowing case has its own positive law below.
        _, new, _ = witness(st.tuples(_outside, _names, _bodies), captures)
        self.assertIs(new, _binder)

    @given(_names, _bodies)
    def test_binder_shadows_source(self, new, body):
        """prop_sub_abs_3 a bound name is protected from substitution."""
        scope = Abs(_binder, body)
        self.assertEqual(substitute(scope, _binder, new), scope)
