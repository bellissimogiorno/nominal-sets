"""Check types, evaluation and the worked examples in System F."""

if __name__ == "__main__":
    from pathlib import Path
    from runpy import run_path
    helper = Path(__file__).resolve().with_name("_direct.py")
    if not helper.is_file():
        raise SystemExit(f"No tests ran. Incomplete source tree. Restore {helper}.")
    run = run_path(str(helper))["run"]
    raise SystemExit(run(__file__, __doc__))

import unittest

from examples.system_f import id_trm, id_trm2, one, selfapp, transform
from nominal_sets import Abs, alpha_eq, support
from nominal_sets import system_f as f


class SystemFTests(unittest.TestCase):
    def assert_reduces(self, term, expected):
        before = f.type_of(term)
        result = f.normalise(term)
        self.assertTrue(alpha_eq(result, expected), f.pretty(result))
        self.assertEqual(f.type_of(result), before)
        self.assertTrue(f.is_normal(result))
        self.assertEqual(f.normalise(result, max_steps=0), result)

    def assert_ill_typed(self, term):
        with self.assertRaises(f.TypingError):
            f.type_of(term)
        with self.assertRaises(f.TypingError):
            f.normalise(term)
        self.assertIsNone(f.try_type_of(term))
        self.assertIsNone(f.nf(term))
        self.assertFalse(f.typeable(term))
        self.assertFalse(f.normalisable(term))

    def test_polymorphic_identity_and_self_application(self):
        self.assertEqual(id_trm, id_trm2)
        self.assertEqual(f.type_of(id_trm), transform)
        self.assertEqual(f.type_of(selfapp), f.Arrow(transform, transform))
        self.assert_reduces(f.App(selfapp, id_trm), id_trm)
        self.assert_ill_typed(f.App(id_trm, id_trm))

    def test_alpha_equivalent_quantifiers_check_at_an_application(self):
        renamed = f.tlam("Y", lambda y: f.lam("v", y, lambda v: v))
        self.assertEqual(f.type_of(renamed), transform)
        self.assertEqual(renamed, id_trm)
        use_id = f.lam("f", transform, lambda g: g)
        self.assert_reduces(f.App(use_id, renamed), id_trm)
        self.assert_ill_typed(f.App(use_id, f.zero))

    def test_distinct_free_types_remain_distinct(self):
        a, b = f.tvar("A"), f.tvar("A")
        identity = f.TApp(id_trm, a)
        self.assert_ill_typed(f.App(identity, f.var("x", b)))
        self.assert_ill_typed(f.TApp(identity, a))

    def test_must_type_check_even_an_unused_argument(self):
        constant = f.lam("ignored", transform, lambda _: f.zero)
        self.assert_ill_typed(f.App(constant, f.App(id_trm, id_trm)))

    def test_church_examples(self):
        self.assertEqual(f.type_of(f.suc), f.Arrow(f.nat, f.nat))
        self.assertEqual(f.type_of(f.zero), f.nat)
        self.assertEqual(f.decode_church(f.zero), 0)
        self.assertEqual(f.decode_church(one), 1)
        self.assert_reduces(f.App(f.suc, f.zero), one)
        for i in range(5):
            with self.subTest(i=i):
                numeral = f.church(i)
                self.assertEqual(f.type_of(numeral), f.nat)
                self.assertEqual(f.decode_church(numeral), i)
        with self.assertRaises(ValueError):
            f.church(-1)

    def test_numeral_actually_iterates_its_function(self):
        a = f.tvar("A")
        step = f.var("step", f.Arrow(a, a))
        z = f.var("z", a)
        term = f.App(f.App(f.TApp(f.church(3), a), step), z)
        self.assert_reduces(term, f.App(step, f.App(step, f.App(step, z))))

    def test_preservation_and_identity_at_several_types(self):
        for term in (id_trm, selfapp, f.zero, f.suc, f.church(2)):
            with self.subTest(term=f.pretty(term)):
                applied = f.App(f.TApp(id_trm, f.type_of(term)), term)
                self.assertTrue(f.typeable(applied))
                self.assertTrue(f.normalisable(applied))
                self.assertEqual(f.nf(applied), f.normalise(term))
                self.assertEqual(f.type_of(applied), f.type_of(term))

    def test_full_reduction_under_both_binders(self):
        wrapped = f.tlam("A", lambda a: f.lam(
            "x", a, lambda x: f.App(f.TApp(id_trm, a), x)
        ))
        self.assertFalse(f.is_normal(wrapped))
        self.assert_reduces(wrapped, id_trm)

    def test_normalise_an_argument_beneath_a_neutral_head(self):
        a = f.tvar("A")
        k = f.var("k", f.Arrow(a, a))
        x = f.var("x", a)
        term = f.App(k, f.App(f.TApp(id_trm, a), x))
        self.assertFalse(f.is_normal(term))
        self.assert_reduces(term, f.App(k, x))

    def test_free_term_cannot_be_captured_by_inner_lambda(self):
        a = f.tvar("A")
        y = f.var("y", a)
        # Use precisely the same name as both inner binder and argument.
        const = f.lam("x", a, lambda x: f.Lam(a, Abs(y.name, x)))
        term = f.App(const, y)
        self.assert_reduces(term, f.lam("z", a, lambda _: y))
        self.assertEqual(support(f.normalise(term)), {y.name, a.name})

    def test_free_type_cannot_be_captured_by_inner_type_lambda(self):
        b = f.tvar("B")
        term = f.tlam("A", lambda a: f.TLam(
            Abs(b.name, f.lam("x", a, lambda x: x))
        ))
        applied = f.TApp(term, b)
        self.assertEqual(f.type_of(applied), f.tall("C", lambda _: f.Arrow(b, b)))
        self.assert_reduces(applied, f.tlam("C", lambda _: f.lam("x", b, lambda x: x)))
        self.assertEqual(support(f.normalise(applied)), {b.name})

    def test_beta_budget_counts_term_and_type_steps(self):
        # One type application followed by one ordinary application.
        term = f.App(f.TApp(id_trm, transform), id_trm)
        for budget in (0, 1):
            with self.assertRaises(f.StepLimitExceeded):
                f.normalise(term, max_steps=budget)
        self.assertEqual(f.normalise(term, max_steps=2), id_trm)
