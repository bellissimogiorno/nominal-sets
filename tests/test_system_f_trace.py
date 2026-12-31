"""Check the steps of System F evaluation, type preservation and error messages."""

if __name__ == "__main__":
    from pathlib import Path
    from runpy import run_path
    helper = Path(__file__).resolve().with_name("_direct.py")
    if not helper.is_file():
        raise SystemExit(f"No tests ran. Incomplete source tree. Restore {helper}.")
    run = run_path(str(helper))["run"]
    raise SystemExit(run(__file__, __doc__))

import unittest

from examples.system_f import add, id_trm, id_trm2, one, selfapp, transform
from nominal_sets import Abs, Name, alpha_eq
from nominal_sets import system_f as f


class TraceTests(unittest.TestCase):
    def test_trace_reports_an_exhausted_budget_only_on_demand(self):
        a = f.tvar("A")
        x = f.var("x", a)
        identity = f.lam("y", a, lambda y: y)
        term = f.App(identity, f.App(identity, x))
        trace = f.reductions(term, max_steps=1)
        self.assertIs(next(trace), term)
        self.assertEqual(next(trace), term.argument)
        with self.assertRaises(f.StepLimitExceeded):
            next(trace)
        self.assertEqual(list(f.reductions(term, max_steps=3)), [term, term.argument, x])

    def test_subject_reduction_throughout_traces(self):
        samples = [
            f.App(selfapp, id_trm2),
            f.App(f.suc, one),
            f.TApp(id_trm, f.nat),
            add(f.church(2), f.church(3)),
        ]
        for t in samples:
            typ = f.type_of(t)
            trace = list(f.reductions(t))
            self.assertEqual(trace[0], t)
            for i, step in enumerate(trace):
                with self.subTest(i=i, term=f.pretty(step)):
                    f.check(step, typ)
                    self.assertEqual(f.is_normal(step), i == len(trace) - 1)
            self.assertEqual(f.normalise(t), trace[-1])
        self.assertEqual(f.decode_church(samples[-1]), 5)

    def test_explicit_instantiation_trace(self):
        t = f.App(f.TApp(id_trm, transform), id_trm)
        trace = list(f.reductions(t, max_steps=2))
        self.assertEqual(trace, [
            t, f.App(f.lam("y", transform, lambda y: y), id_trm), id_trm,
        ])
        self.assertEqual(list(f.reductions(f.zero, max_steps=0)), [f.zero])
        with self.assertRaises(f.StepLimitExceeded):
            f.nf(t, max_steps=1)
        with self.assertRaises(ValueError):
            f.normalise(t, max_steps=-1)
        for budget in (True, False, 1.5):
            with self.subTest(budget=budget), self.assertRaises(TypeError):
                f.normalise(t, max_steps=budget)

    def test_normal_order_skips_well_typed_unused_argument(self):
        term = f.App(f.lam("u", f.nat, lambda _: id_trm), f.church(3))
        self.assertEqual(f.normalise(term, max_steps=1), id_trm)

    def test_reduce_function_then_outer_redex_before_argument(self):
        a = f.tvar("A")
        x = f.var("x", a)
        identity = f.TApp(id_trm, a)
        specialised = f.lam("y", a, lambda y: y)
        argument = f.App(identity, x)
        term = f.App(identity, argument)
        # The argument already contains a redex. First expose the outer λ,
        # then substitute the argument unchanged before stepping inside it.
        self.assertEqual(list(f.reductions(term)), [
            term, f.App(specialised, argument), argument, f.App(specialised, x), x,
        ])

    def test_type_application_steps_in_function_position(self):
        term = f.TApp(f.App(selfapp, id_trm), f.nat)
        trace = list(f.reductions(term))
        self.assertEqual(trace[1], f.TApp(f.App(f.TApp(id_trm, transform), id_trm), f.nat))
        self.assertEqual(trace[-1], f.lam("x", f.nat, lambda x: x))
        for step in trace:
            f.check(step, f.Arrow(f.nat, f.nat))

    def test_fresh_type_eliminator(self):
        a = f.tvar("A")
        typ = f.All(Abs(a.name, f.Arrow(a, a)))
        n, body = f.typ_recurse(typ, self.fail, self.fail, lambda x, b: (x, b))
        self.assertNotEqual(n, a.name)
        self.assertEqual(body, f.Arrow(f.TVar(n), f.TVar(n)))
        self.assertTrue(alpha_eq(typ, f.All(Abs(n, body))))

    def test_malformed_syntax_is_rejected(self):
        wrong_term = Name("A", sort="type")
        wrong_type = Name("x", sort="term")
        for value in (
            f.Var(wrong_term, f.nat), f.Var(wrong_type, f.TVar(wrong_type)),
            f.TLam(Abs(wrong_type, f.zero)), f.Lam(f.nat, Abs(wrong_term, f.zero)),
            f.TApp(id_trm, f.All(Abs(wrong_type, f.nat))),
            f.TApp(id_trm, f.zero), f.Lam(12, Abs(wrong_type, f.zero)),
        ):
            self.assertIsNone(f.try_type_of(value))
        with self.assertRaises(f.TypingError):
            f.check(id_trm, f.nat)
        with self.assertRaises(f.TypingError):
            f.substitute_type(f.nat, wrong_type, f.nat)
        with self.assertRaises(f.TypingError):
            f.substitute_term(f.zero, wrong_term, f.suc)

    def test_decoding_rejects_open_neutral_numeral(self):
        with self.assertRaises(ValueError):
            f.decode_church(f.var("unknown", f.nat))
        with self.assertRaises(f.TypingError):
            f.decode_church(id_trm)
        with self.assertRaises(TypeError):
            f.church(True)

    def test_printing_shadowing_precedence_and_stability(self):
        self.assertEqual(f.pretty(transform), "∀X. X → X")
        self.assertEqual(f.pretty(id_trm2), "ΛX. λx:X. x")
        self.assertEqual(f.pretty(f.nat), "∀X. (X → X) → X → X")
        self.assertEqual(f.pretty(f.TApp(id_trm, f.nat)),
                         "(ΛX. λx:X. x)[∀X. (X → X) → X → X]")
        a = f.tvar("A")
        t = f.lam("x", a, lambda x: f.lam("x", a, lambda _: x))
        self.assertEqual(f.pretty(t), "λx:A. λx1:A. x")
        self.assertEqual(f.pretty(t), f.pretty(t))
        self.assertEqual(f.pretty(f.tall("A", lambda _: a)), "∀A. A1")
        b = f.tvar("A")
        with self.assertRaisesRegex(f.TypingError, "expected A, got A1"):
            f.check(f.var("y", b), a)

    def test_type_application_identifies_the_instantiated_term(self):
        a = f.tvar("A")
        k = f.var("k", f.Arrow(a, transform))
        x = f.var("x", a)
        whole = f.TApp(f.App(k, x), a)
        consumer = f.var("k", f.Arrow(f.Arrow(a, a), a))
        poly = f.var("x", transform)
        argument = f.App(consumer, f.TApp(poly, a))
        f.check(whole, f.Arrow(a, a))
        f.check(argument, a)
        self.assertEqual(f.pretty(whole), "(k x)[A]")
        self.assertEqual(f.pretty(argument), "k (x[A])")
        # Consecutive type arguments still associate to the left.
        g = f.var("g", f.tall("X", lambda _: transform))
        self.assertEqual(f.pretty(f.TApp(f.TApp(g, a), a)), "g[A][A]")
