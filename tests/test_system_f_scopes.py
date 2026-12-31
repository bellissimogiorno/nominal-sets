"""Check that System F variable names keep their meanings under nested binders."""

if __name__ == "__main__":
    from pathlib import Path
    from runpy import run_path
    helper = Path(__file__).resolve().with_name("_direct.py")
    if not helper.is_file():
        raise SystemExit(f"No tests ran. Incomplete source tree. Restore {helper}.")
    run = run_path(str(helper))["run"]
    raise SystemExit(run(__file__, __doc__))

import unittest

from examples.system_f import id_trm, transform
from nominal_sets import Abs, alpha_eq, support
from nominal_sets import system_f as f


class TypingScopes(unittest.TestCase):
    def assert_rejected(self, term):
        with self.assertRaises(f.TypingError):
            f.type_of(term)
        self.assertIsNone(f.try_type_of(term))
        with self.assertRaises(f.TypingError):
            f.normalise(term)

    def test_cannot_generalise_the_type_of_a_free_variable(self):
        # Allowing this would let us instantiate the same x at any type.
        self.assert_rejected(f.tlam("A", lambda a: f.var("x", a)))

    def test_side_condition_also_sees_unused_argument_types(self):
        # A disappears from the result type and from the reduced expression.
        # It is still free in the type of z in the original typing context.
        term = f.tlam("A", lambda a: f.App(
            f.lam("ignored", a, lambda _: f.zero), f.var("z", a)
        ))
        self.assert_rejected(term)

    def test_inner_universal_shadows_outer_type_variable(self):
        a = f.tvar("A")
        closed = f.All(Abs(a.name, f.Arrow(a, a)))
        term = f.TLam(Abs(a.name, f.var("x", closed)))
        self.assertEqual(f.type_of(term), f.tall("B", lambda _: transform))

    def test_only_intervening_type_binders_can_capture_a_parameter_type(self):
        a = f.tvar("A")
        x = f.var("x", a)
        body = f.lam("unused", f.nat, lambda _: x)

        def surround(term):
            return f.TLam(Abs(a.name, f.Lam(a, Abs(x.name, term))))

        self.assertTrue(f.typeable(surround(body)))
        self.assertTrue(f.typeable(surround(f.tlam("A", lambda _: body))))
        self.assert_rejected(surround(f.TLam(Abs(a.name, body))))

    def test_same_display_name_does_not_bind_free_variable(self):
        a = f.tvar("A")
        x = f.var("x", a)
        term = f.tlam("A", lambda _: x)
        self.assertEqual(f.type_of(term), f.tall("B", lambda _: a))
        self.assertEqual(f.normalise(f.TApp(term, f.nat)), x)

    def test_one_free_term_name_cannot_have_two_types(self):
        x = f.var("x", f.Arrow(f.nat, f.nat))
        self.assert_rejected(f.App(x, f.Var(x.name, f.nat)))

    def test_free_declaration_survives_a_shadowing_sibling(self):
        # In k x (λx:B. x) x the two free occurrences must agree, even
        # when the middle binder reuses their exact name token.
        a, b = f.tvar("A"), f.tvar("B")
        x = f.var("x", a)
        inner = f.Var(x.name, b)
        shadow = f.Lam(b, Abs(x.name, inner))
        for final in (a, b):
            k = f.var("k", f.Arrow(a, f.Arrow(f.Arrow(b, b), f.Arrow(final, a))))
            term = f.App(f.App(f.App(k, x), shadow), f.Var(x.name, final))
            self.assertEqual(f.typeable(term), final is a)

    def test_bound_occurrence_must_match_parameter_type(self):
        term = f.lam("x", f.nat, lambda x: f.Var(x.name, transform))
        self.assert_rejected(term)

    def test_inner_term_binder_shadows_outer_declaration(self):
        x = f.var("x", f.nat)
        inner = f.Lam(transform, Abs(x.name, f.Var(x.name, transform)))
        term = f.Lam(f.nat, Abs(x.name, inner))
        self.assertEqual(f.type_of(term), f.Arrow(f.nat, f.Arrow(transform, transform)))
        self.assertEqual(f.normalise(f.App(term, f.zero)), inner)

    def test_polymorphic_argument_can_use_another_bound_spelling(self):
        use = f.lam("f", transform, lambda g: g)
        other = f.tlam("Y", lambda y: f.lam("x", y, lambda x: x))
        self.assertTrue(alpha_eq(other, id_trm))
        term = f.App(use, other)
        self.assertEqual(f.type_of(term), transform)
        self.assertEqual(f.normalise(term), id_trm)


class SubstitutionScopes(unittest.TestCase):
    def test_type_substitution_respects_quantifier(self):
        a, b = f.tvar("A"), f.tvar("B")
        original = f.All(Abs(b.name, f.Arrow(a, b)))
        result = f.substitute_type(original, a.name, b)
        self.assertEqual(result, f.tall("C", lambda c: f.Arrow(b, c)))
        self.assertEqual(support(result), {b.name})
        self.assertEqual(f.substitute_type(original, b.name, a), original)

    def test_type_substitution_updates_binder_and_occurrence_annotations(self):
        a, b = f.tvar("A"), f.tvar("B")
        body = f.lam("x", f.Arrow(a, b), lambda x: x)
        term = f.TLam(Abs(b.name, body))
        changed = f.substitute_type(term, a.name, b)
        expected = f.tlam("C", lambda c: f.lam("y", f.Arrow(b, c), lambda y: y))
        self.assertEqual(changed, expected)
        self.assertEqual(f.type_of(changed), f.substitute_type(f.type_of(term), a.name, b))
        self.assertEqual(support(changed), {b.name})

    def test_term_substitution_preserves_free_types_under_type_lambda(self):
        a = f.tvar("A")
        n = f.var("n", f.nat)
        term = f.TLam(Abs(a.name, n))
        z = f.var("z", a)
        replacement = f.App(f.lam("unused", a, lambda _: f.zero), z)
        result = f.substitute_term(term, n.name, replacement)
        self.assertEqual(support(result), {z.name, a.name})
        self.assertEqual(f.type_of(result), f.type_of(term))
        self.assertEqual(f.normalise(result), f.tlam("B", lambda _: f.zero))
