"""Check that the System F checker and printer handle deeply nested expressions."""

if __name__ == "__main__":
    from pathlib import Path
    from runpy import run_path
    helper = Path(__file__).resolve().with_name("_direct.py")
    if not helper.is_file():
        raise SystemExit(f"No tests ran. Incomplete source tree. Restore {helper}.")
    run = run_path(str(helper))["run"]
    raise SystemExit(run(__file__, __doc__))

import unittest

from nominal_sets import Abs, alpha_eq, support, system_f as f


class DepthTests(unittest.TestCase):
    def test_invalid_head_is_reported_before_reading_an_argument(self):
        class Delayed(f.App):
            def __getattribute__(self, name):
                if name == "argument":
                    raise AssertionError("argument read before the head")
                return super().__getattribute__(name)

        self.assertRaises(f.TypingError, f.pretty, Delayed(f.App(None, None), None))

    def test_irrelevant_quantifiers_do_not_duplicate_a_shared_type(self):
        a, b, y = f.tvar("A"), f.tvar("B"), f.tvar("Y")
        typ = a
        for _ in range(1200):
            typ = f.Arrow(typ, f.All(Abs(y.name, typ)))
        x = f.var("x", typ)
        self.assertTrue(f.typeable(f.TLam(Abs(b.name, x))))
        # Some occurrences of A are under the Ys, others are outside.
        # All of them remain free, so x cannot be generalised over A.
        self.assertFalse(f.typeable(f.TLam(Abs(a.name, x))))

    def test_shared_type_as_argument_and_as_body(self):
        a, b = f.tvar("A"), f.tvar("B")
        typ = a
        for _ in range(1200):
            typ = f.Arrow(typ, typ)
        identity = f.tlam("X", lambda t: f.lam("u", t, lambda u: u))
        result = f.type_of(f.TApp(identity, typ))
        self.assertIs(result.domain, typ)
        self.assertIs(result.codomain, typ)
        changed = f.substitute_type(typ, a.name, b)
        for _ in range(1200):
            self.assertIs(changed.domain, changed.codomain)
            changed = changed.domain
        self.assertIs(changed, b)

    def test_normal_shared_expression_and_a_redex_in_its_sibling(self):
        a = f.tvar("A")
        k = f.var("k", f.Arrow(a, f.Arrow(a, a)))
        x = f.var("x", a)
        shared = x
        # Expanding both uses independently would visit 2**1200 leaves.
        for _ in range(1200):
            shared = f.App(f.App(k, shared), shared)
        self.assertIs(f.normalise(shared, max_steps=0), shared)
        redex = f.App(f.lam("u", a, lambda u: u), x)
        result = f.normalise(f.App(f.App(k, shared), redex), max_steps=1)
        self.assertIs(result.function.argument, shared)
        self.assertEqual(result.argument, x)

    def test_same_syntax_under_different_declarations_must_be_rechecked(self):
        a, b = f.tvar("A"), f.tvar("B")
        x = f.var("x", a)
        use = f.App(f.var("g", f.Arrow(a, a)), x)
        first = f.Lam(a, Abs(x.name, use))
        second = f.Lam(b, Abs(x.name, use))
        k = f.var("k", f.Arrow(f.Arrow(a, a), f.Arrow(f.Arrow(b, a), a)))
        self.assertRaisesRegex(f.TypingError, "variable 'x'", f.type_of, f.App(f.App(k, first), second))

    def test_sharing_changes_no_reduction_steps(self):
        a = f.tvar("A")
        k = f.var("k", f.Arrow(a, f.Arrow(a, a)))
        x = f.var("x", a)
        redex = f.App(f.lam("u", a, lambda u: u), x)
        term = f.App(f.App(k, redex), redex)
        self.assertEqual(list(f.reductions(term)), [
            term, f.App(f.App(k, x), redex), f.App(f.App(k, x), x),
        ])

    def test_every_identity_in_a_long_chain_still_costs_one_step(self):
        a = f.tvar("A")
        identity = f.lam("x", a, lambda x: x)
        term = x = f.var("x", a)
        for _ in range(1200):
            term = f.App(identity, term)
        self.assertRaises(f.StepLimitExceeded, f.normalise, term, max_steps=1199)
        self.assertIs(f.normalise(term, max_steps=1200), x)

    def test_left_associated_application_reduces_its_function_first(self):
        a = f.tvar("A")
        x = f.var("x", a)
        depth = 1250
        typ = a
        for _ in range(depth):
            typ = f.Arrow(a, typ)
        k = f.var("k", typ)
        term = f.App(f.lam("z", typ, lambda z: z), k)
        expected = k
        for _ in range(depth):
            term = f.App(term, x)
            expected = f.App(expected, x)
        self.assertEqual(f.type_of(term), a)
        self.assertRaises(f.StepLimitExceeded, f.normalise, term, max_steps=0)
        normal = f.normalise(term, max_steps=1)
        self.assertEqual(f.pretty(normal), "k" + " x" * depth)
        self.assertIsNone(f._step(normal))
        self.assertEqual(normal, expected)
        self.assertEqual(hash(normal), hash(expected))
        self.assertIn("App", repr(normal))

    def test_deep_type_substitution_and_diagnostics(self):
        a, b = f.tvar("A"), f.tvar("B")
        typ = a
        for _ in range(1200):
            typ = f.All(Abs(b.name, f.Arrow(b, typ)))
        # The incoming free B must stay free under every quantifier.
        changed = f.substitute_type(typ, a.name, b)
        self.assertEqual(support(changed), {b.name})
        self.assertEqual(f.pretty(changed).count("∀"), 1200)
        with self.assertRaisesRegex(f.TypingError, "type check expected ∀B"):
            f.check(f.var("k", typ), changed)
        name, tail = f.typ_recurse(changed, self.fail, self.fail, lambda x, t: (x, t))
        self.assertTrue(alpha_eq(f.All(Abs(name, tail)), changed))

        # Reporting an invalid variable name must not try to render an
        # arbitrary nested Python value as part of the error message.
        invalid = []
        for _ in range(4000):
            invalid = [invalid]
        with self.assertRaisesRegex(f.TypingError, "expected a type name, got list"):
            f.pretty(f.TVar(invalid))

    def test_type_variable_capture_is_detected_below_many_binders(self):
        a = f.tvar("A")
        x = f.var("x", a)
        term = x
        for _ in range(1250):
            term = f.TLam(Abs(a.name, term))
        # The innermost A at the occurrence cannot refer to the A
        # in the outer declaration. The checker must reject this term.
        self.assertRaises(f.TypingError, f.type_of, f.Lam(a, Abs(x.name, term)))

    def test_a_suffix_is_reusable_after_a_colliding_hint_goes_out_of_scope(self):
        a = f.tvar("A")
        first, second = f.var("x", a), f.var("x", a)
        left = f.lam("x1", a, lambda _: f.App(first, second))
        right = f.lam("x", a, lambda x: x)
        self.assertEqual(f.pretty(f.App(left, right)), "(λx1:A. x x2) (λx1:A. x1)")

    def test_siblings_reuse_the_gap_above_occupied_spellings(self):
        a = f.tvar("A")
        term = f.var("x", a)
        labels = ["x"]
        for i in range(1, 501):
            labels.append(f"x{i}")
            term = f.App(term, f.var(labels[-1], a))
        # Releasing x501 must leave the occupied prefix behind the cursor.
        # Each sibling introduces a different binder with the same hint.
        for _ in range(100):
            term = f.App(term, f.lam("x", a, lambda x: x))
            labels.append("(λx501:A. x501)")
        self.assertEqual(f.pretty(term), " ".join(labels))

    def test_variable_arguments_still_require_term_names(self):
        a = f.tvar("A")
        bad = f.Var(a.name, a)
        term = f.App(f.App(f.var("f", a), f.var("x", a)), bad)
        self.assertRaisesRegex(f.TypingError, "expected a term name", f.pretty, term)

    def test_a_generated_spelling_can_itself_be_a_hint(self):
        a = f.tvar("A")
        first, second, numbered, third = (f.var(h, a) for h in ("x", "x", "x1", "x"))
        # The second x occupies x1. A distinct variable whose hint really
        # is x1 now needs its own suffix. Repeated uses keep their spellings.
        term = first
        for arg in (second, numbered, third, numbered, second):
            term = f.App(term, arg)
        self.assertEqual(f.pretty(term), "x x1 x11 x2 x11 x1")

    def test_a_temporary_spelling_can_block_two_different_hints(self):
        a = f.tvar("A")
        body = f.var("x", a)
        for _ in range(11):
            body = f.App(body, f.var("x", a))
        body = f.App(body, f.var("x1", a))
        left = f.lam("x11", a, lambda _: body)
        # Inside, x and x1 both skip x11. Either can claim it afterwards.
        for hint in ("x", "x1"):
            term = f.App(left, f.var(hint, a))
            self.assertEqual(f.pretty(term),
                             "(λx11:A. x x1 x2 x3 x4 x5 x6 x7 x8 x9 x10 x12 x13) x11")

    def test_diagnostic_shares_free_spellings_across_both_types(self):
        a, b, c = (f.tvar("A") for _ in range(3))
        term = f.var("x", f.Arrow(b, c))
        with self.assertRaisesRegex(f.TypingError, "expected A → A1, got A1 → A2"):
            f.check(term, f.Arrow(a, b))
