"""Check evaluation and renaming in the untyped lambda calculus."""

if __name__ == "__main__":
    from pathlib import Path
    from runpy import run_path
    helper = Path(__file__).resolve().with_name("_direct.py")
    if not helper.is_file():
        raise SystemExit(f"No tests ran. Incomplete source tree. Restore {helper}.")
    run = run_path(str(helper))["run"]
    raise SystemExit(run(__file__, __doc__))

import unittest

from nominal_sets.untyped_lambda import App, Lam, Var, lam, whnf
from nominal_sets import Name, alpha_eq, support


class LambdaTests(unittest.TestCase):
    def setUp(self):
        x, y, z = Name("x"), Name("y"), Name("z")
        self.x, self.y, self.z = x, y, z
        self.ix, self.iy = lam(x, Var(x)), lam(y, Var(y))

    def test_head_reads_binding_before_argument(self):
        observed = []

        class Function(Lam):
            def __getattribute__(self, field):
                if field == "binding":
                    observed.append(field)
                return super().__getattribute__(field)

        class Call(App):
            def __getattribute__(self, field):
                if field == "argument":
                    observed.append(field)
                return super().__getattribute__(field)

        term = Call(Function(self.ix.binding), self.iy)
        observed.clear()  # Ignore reads made by constructor validation.
        self.assertIs(whnf(term), self.iy)
        self.assertEqual(observed, ["binding", "argument"])

    def test_identity_ignores_bound_spelling(self):
        self.assertEqual(self.ix, self.iy)
        self.assertFalse(alpha_eq(self.ix, lam(self.x, Var(self.y))))

    def test_argument_and_parameter_can_share_a_token(self):
        x, y = self.x, self.y
        self.assertEqual(whnf(App(self.ix, Var(y))), Var(y))
        body = App(Var(x), Var(y))
        self.assertEqual(whnf(App(lam(x, body), Var(x))), body)

    def test_nested_function_position(self):
        term = App(App(self.ix, self.iy), Var(self.z))
        self.assertEqual(whnf(term, max_steps=2), Var(self.z))
        self.assertRaises(RuntimeError, whnf, term, max_steps=1)

    def test_neutral_head_preserves_argument_order_and_redexes(self):
        term = App(App(Var(self.z), App(self.ix, Var(self.y))), Var(self.x))
        self.assertEqual(whnf(term, max_steps=0), term)

    def test_deep_neutral_application_spine(self):
        term = Var(self.z)
        for _ in range(1200):
            term = App(term, self.ix)
        self.assertIs(whnf(term, max_steps=0), term)
        # (id term) y still has an outer call after reducing id.
        applied = whnf(App(App(self.ix, term), self.iy), max_steps=1)
        self.assertIs(applied.function, term)
        self.assertIs(applied.argument, self.iy)

    def test_identity_chain_still_charges_for_each_contraction(self):
        value = App(Var(self.z), self.iy)
        term = value
        for _ in range(1200):
            term = App(self.ix, term)
        self.assertRaises(RuntimeError, whnf, term, max_steps=1199)
        self.assertIs(whnf(term, max_steps=1200), value)

    def test_a_neutral_result_keeps_all_surrounding_arguments_in_order(self):
        prefix = App(Var(self.z), self.ix)
        first, second = App(self.ix, Var(self.x)), Var(self.y)
        # (id ((id (z id)) first)) second reduces to ((z id) first) second.
        term = App(App(self.ix, App(App(self.iy, prefix), first)), second)
        result = whnf(term, max_steps=2)
        self.assertIs(result.function.function, prefix)
        self.assertIs(result.function.argument, first)
        self.assertIs(result.argument, second)

    def test_does_not_reduce_under_lambdas(self):
        term = lam(self.y, App(self.ix, Var(self.y)))
        self.assertEqual(whnf(term, max_steps=0), term)

    def test_argument_stays_free(self):
        x, y, z = self.x, self.y, self.z
        result = whnf(App(lam(x, lam(y, Var(x))), Var(y)))
        self.assertIsInstance(result, Lam)
        self.assertTrue(alpha_eq(result, lam(z, Var(y))))
        self.assertEqual(support(result), frozenset({y}))
        binder, body = result.binding.open()
        self.assertNotEqual(binder, y)
        self.assertEqual(body, Var(y))

    def test_shadowing_stops_substitution(self):
        term = App(lam(self.x, self.ix), Var(self.y))
        self.assertEqual(whnf(term), self.ix)

    def test_divergence_and_unused_argument(self):
        duplicate = lam(self.x, App(Var(self.x), Var(self.x)))
        omega = App(duplicate, duplicate)
        self.assertRaises(RuntimeError, whnf, omega, max_steps=5)
        constant = lam(self.x, Var(self.z))
        self.assertEqual(whnf(App(constant, omega), max_steps=1), Var(self.z))

    def test_malformed_terms_have_syntax_diagnostics(self):
        self.assertRaisesRegex(TypeError, "Name", Var, "x")
        self.assertRaisesRegex(TypeError, "abstraction", Lam, None)
        self.assertRaisesRegex(TypeError, "abstraction", lam, self.x, self.x)
        self.assertRaisesRegex(TypeError, "two terms", App, self.ix, self.x)
        self.assertRaisesRegex(TypeError, "term", whnf, None)

    def test_invalid_budget(self):
        self.assertRaises(ValueError, whnf, self.ix, max_steps=-1)
        for budget in (True, False, 1.5):
            with self.subTest(budget=budget), self.assertRaises(TypeError):
                whnf(self.ix, max_steps=budget)
