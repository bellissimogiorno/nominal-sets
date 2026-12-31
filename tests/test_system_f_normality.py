"""Check whether a System F expression still contains a reducible application."""

if __name__ == "__main__":
    from pathlib import Path
    from runpy import run_path
    helper = Path(__file__).resolve().with_name("_direct.py")
    if not helper.is_file():
        raise SystemExit(f"No tests ran. Incomplete source tree. Restore {helper}.")
    run = run_path(str(helper))["run"]
    raise SystemExit(run(__file__, __doc__))

import unittest
from unittest.mock import patch

from examples.system_f import id_trm, transform
from nominal_sets import Abs, system_f as f


def generated_terms():
    """Grow well-typed expressions by applying two layers of term constructors."""
    a = f.tvar("A")
    frontier = [
        f.var("x", a),
        f.lam("x", a, lambda x: x),
        id_trm,
        f.var("g", transform),
    ]
    yield from frontier
    for _ in range(2):
        larger = []
        for term in frontier:
            typ = f.type_of(term)
            # Explore both binders, an immediate redex, an argument under
            # a neutral head, and an application with a reducible function.
            larger.extend((
                f.lam("x", a, lambda _: term),
                f.tlam("A", lambda _: term),
                f.App(f.lam("v", typ, lambda v: v), term),
                f.App(f.var("k", f.Arrow(typ, typ)), term),
                f.App(f.TApp(id_trm, typ), term),
            ))
            if isinstance(typ, f.Arrow):
                larger.append(f.App(term, f.var("u", typ.domain)))
            elif isinstance(typ, f.All):
                larger.append(f.TApp(term, a))
        frontier = larger
        yield from frontier


class NormalityTests(unittest.TestCase):
    def test_normal_exactly_when_no_step_is_possible(self):
        for i, term in enumerate(generated_terms()):
            with self.subTest(case=i):
                typ = f.type_of(term)
                step = f._step(term)
                self.assertEqual(f.is_normal(term), step is None)
                if step is not None:
                    f.check(step, typ)

    def test_checking_and_printing_can_read_unambiguous_scopes_in_place(self):
        term = id_trm
        for _ in range(20):
            term = f.lam("x", transform, lambda _: term)
        with patch.object(Abs, "open", side_effect=AssertionError("copied a scope")):
            self.assertIsInstance(f.type_of(term), f.Arrow)
            self.assertEqual(f.pretty(term).count("λ"), 21)

    def test_shape_inspection_neither_opens_nor_reduces(self):
        a = f.tvar("A")
        normal = f.var("x", a)
        reducible = f.App(f.lam("x", a, lambda x: x), normal)
        for _ in range(40):
            normal = f.lam("x", transform, lambda _: normal)
            reducible = f.tlam("A", lambda _: reducible)
        with (
            patch.object(Abs, "open", side_effect=AssertionError("opened a scope")),
            patch.object(Abs, "instantiate", side_effect=AssertionError("contracted a redex")),
        ):
            self.assertTrue(f.is_normal(normal))
            self.assertFalse(f.is_normal(reducible))

    def test_step_reuses_enclosing_scopes_even_with_shadowing(self):
        a, b = f.tvar("A"), f.tvar("B")
        x, y = f.var("x", a), f.var("y", a)

        # λx. (λy. λx. y) x → λx. λz. x. The same atom deliberately
        # names both x binders. The argument belongs to the outer one.
        constant = f.Lam(a, Abs(y.name, f.Lam(a, Abs(x.name, y))))
        term = f.Lam(a, Abs(x.name, f.App(constant, x)))
        expected = f.lam("x", a, lambda outer: f.lam("z", a, lambda _: outer))

        # The analogous type argument must reach the parameter and its uses.
        inner = f.TLam(Abs(a.name, f.lam("x", b, lambda v: v)))
        redex = f.TApp(f.TLam(Abs(b.name, inner)), a)
        poly = f.TLam(Abs(a.name, redex))
        expected_poly = f.tlam("A", lambda outer: f.tlam(
            "C", lambda _: f.lam("x", outer, lambda v: v)
        ))

        for original, result in ((term, expected), (poly, expected_poly)):
            with self.subTest(term=f.pretty(original)):
                typ = f.type_of(original)
                with patch.object(Abs, "open", side_effect=AssertionError("copied a scope")):
                    step = f._step(original)
                    self.assertIsNone(f._step(result))
                self.assertEqual(step, result)
                self.assertEqual(f.type_of(step), typ)

    def test_malformed_binders_have_syntax_diagnostics(self):
        for term in (f.Lam(f.nat, None), f.TLam(None)):
            for inspect in (f.is_normal, f.pretty):
                with self.subTest(term=term, inspect=inspect), self.assertRaises(f.TypingError):
                    inspect(term)
        for node in (f.All(None), f.TVar(None), f.Var(None, f.nat)):
            with self.subTest(node=node), self.assertRaises(f.TypingError):
                f.pretty(node)

    def test_shared_children_still_reduce_function_first(self):
        # Self-application here tests the syntax search alone. The two
        # occurrences share a node but only the first should be reduced.
        a = f.tvar("A")
        x = f.var("x", a)
        shared = f.App(f.lam("u", a, lambda u: u), x)
        step = f._step(f.App(shared, shared))
        self.assertEqual(step.function, x)
        self.assertIs(step.argument, shared)
        self.assertTrue(f.is_normal(f.App(x, x)))

    def test_direct_step_still_validates_the_identity_argument(self):
        identity = f.lam("x", f.nat, lambda x: x)
        invalid = f.App(identity, object())
        with self.assertRaisesRegex(TypeError, "unsupported nominal data"):
            f._step(invalid)
        with self.assertRaises(f.TypingError):
            f.normalise(invalid)
