"""Check that evaluating No programs preserves their typing proofs.

https://github.com/ekmett/no/blob/2a85f5034f6df69f534b0028106ecd1628b6190a/examples/linear-stlc.no#L28-L45

See ../docs/NO_LF.md
https://github.com/bellissimogiorno/nominal-sets/blob/main/docs/NO_LF.md
"""

if __name__ == "__main__":
    from pathlib import Path
    from runpy import run_path
    helper = Path(__file__).resolve().with_name("_direct.py")
    if not helper.is_file():
        raise SystemExit(f"No tests ran. Incomplete source tree. Restore {helper}.")
    run = run_path(str(helper))["run"]
    raise SystemExit(run(__file__, __doc__))

from unittest import TestCase
from unittest.mock import patch

from examples.no_lf import display, program
from nominal_sets import Abs, Name, debruijn, free_counts, support
from nominal_sets.no_lf import BASE, App, Arrow, Lam, Lit, TypingError, reductions
from nominal_sets.no_preservation import OfApp, OfLam, OfLit, derive, preservation, proof_syntax, verify


def hypothesis():
    return Name("h", sort="proof")


class Preservation(TestCase):
    def test_indexed_evidence_distinguishes_hypothesis_zero_from_literal_zero(self):
        f = Name("f")
        term = Lam(Arrow(BASE, BASE), Abs(f, App(f, Lit(0))))
        # The outer slot holds f. The inner slot, #0, holds its hypothesis.
        tree = debruijn.encode(proof_syntax(derive(term)))
        self.assertEqual(display(tree), "(ofLam (λ. (λ. ((ofApp #0) (ofLit 0)))))")
        with self.assertRaisesRegex(TypeError, "typing derivation"):
            proof_syntax(term)
        with self.assertRaisesRegex(TypeError, "indexed term"):
            display(debruijn.Scope(False))

    def test_no_example_has_the_expected_derivations(self):
        f, x, hf, hx = Name("f"), Name("x"), hypothesis(), hypothesis()
        identity = OfLam(Abs(x, Abs(hx, hx)))
        call = OfLam(Abs(f, Abs(hf, OfApp(hf, OfLit(0)))))
        proof = OfApp(call, identity)
        term = program()
        self.assertEqual(derive(term), proof)
        trace = list(preservation(term, proof))
        self.assertEqual([t for t, _ in trace], list(reductions(term)))
        self.assertEqual([d for _, d in trace], [proof, OfApp(identity, OfLit(0)), OfLit(0)])
        for subject, evidence in trace:
            self.assertEqual(verify(subject, evidence), BASE)

    def test_proof_is_transported_without_rechecking_the_result(self):
        x = Name()
        value = Lit(11)
        term = App(Lam(BASE, Abs(x, x)), value)
        steps = preservation(term)
        _, proof = next(steps)
        with patch("nominal_sets.no_preservation._infer", side_effect=AssertionError):
            result, evidence = next(steps)
            self.assertEqual(list(steps), [])
        self.assertEqual(result, value)
        # The proof of the variable is h itself. Supplying dv returns that exact proof.
        self.assertIs(evidence, proof.argument)

    def test_an_erased_slot_may_share_the_hypothesis_token(self):
        # Only the inner proof binder owns the occurrence. Applying the
        # argument proof directly must agree with both LF substitutions.
        f, x = hypothesis(), Name()
        fn = Lam(Arrow(BASE, BASE), Abs(f, App(f, Lit(7))))
        arg = Lam(BASE, Abs(x, x))
        db = Abs(f, Abs(f, OfApp(f, OfLit(7))))
        evidence = derive(arg)
        trace = list(preservation(App(fn, arg), OfApp(OfLam(db), evidence)))
        self.assertEqual(trace[1][1], db.instantiate(arg).instantiate(evidence))
        self.assertIs(trace[1][1].function, evidence)
        self.assertEqual(trace[-1], (Lit(7), OfLit(7)))

    def test_both_sides_step_and_substitution_enters_a_lambda(self):
        f, x = Name("f"), Name("x")
        identity = Lam(BASE, Abs(x, x))
        fn = Arrow(BASE, BASE)
        use = Lam(fn, Abs(f, Lam(BASE, Abs(x, App(f, x)))))
        higher = Lam(fn, Abs(f, f))
        term = App(App(Lam(Arrow(fn, fn), Abs(f, f)), use), App(higher, identity))
        trace = list(preservation(term))
        self.assertEqual([s for s, _ in trace], list(reductions(term)))
        self.assertEqual(trace[-1][0], Lam(BASE, Abs(x, App(identity, x))))
        for subject, evidence in trace:
            self.assertEqual(verify(subject, evidence), fn)

    def test_open_input_and_result_use_the_outer_hypothesis(self):
        # The final two declarations of examples/linear-stlc.no use the
        # proof of f inside a third block while saving the proof of y.
        f, y, x, z = Name("f"), Name("y"), Name("x"), Name("z")
        hf, hy, hx, hz = (hypothesis() for _ in range(4))
        arrow = Arrow(BASE, BASE)
        context = {f: (arrow, hf), y: (BASE, hy)}
        inner = Lam(BASE, Abs(x, App(f, x)))
        identity = Lam(arrow, Abs(z, z))
        before, after = App(App(identity, inner), y), App(inner, y)
        inner_proof = OfLam(Abs(x, Abs(hx, OfApp(hf, hx))))
        db = Abs(z, Abs(hz, hz))
        proof = OfApp(OfApp(OfLam(db), inner_proof), hy)
        self.assertEqual(derive(before, context), proof)
        self.assertEqual(verify(before, proof, context), BASE)
        result = OfApp(db.instantiate(inner).instantiate(inner_proof), hy)
        self.assertEqual(verify(after, result, context), BASE)
        self.assertEqual(free_counts(result), {hf: 1, hy: 1})

    def test_repeated_variable_and_hypothesis_tokens_shadow(self):
        x, h = Name("x"), hypothesis()
        identity = Lam(BASE, Abs(x, x))
        term = Lam(BASE, Abs(x, App(identity, x)))
        rule = OfLam(Abs(x, Abs(h, h)))
        proof = OfLam(Abs(x, Abs(h, OfApp(rule, h))))
        self.assertEqual(verify(term, proof), Arrow(BASE, BASE))
        # An external hypothesis may even coincide with the term's
        # parameter. The erased binder in the proof cannot capture it.
        y = Name("y")
        open_term = App(Lam(BASE, Abs(h, h)), y)
        self.assertEqual(support(derive(open_term, {y: (BASE, h)})), {h})

    def test_shadowing_does_not_restore_an_already_consumed_hypothesis(self):
        x, h = Name("x"), hypothesis()
        identity = Lam(BASE, Abs(x, x))
        # The function consumes the free x. The argument binds its own x.
        context = {x: (Arrow(Arrow(BASE, BASE), BASE), h)}
        term = App(x, identity)
        proof = derive(term, context)
        self.assertEqual(proof, OfApp(h, derive(identity)))
        self.assertEqual(verify(term, proof, context), BASE)
        self.assertEqual(free_counts(proof), {h: 1})

    def test_evidence_can_be_wrong_even_when_types_and_support_match(self):
        f, g, hf, hg = Name(), Name(), hypothesis(), hypothesis()
        fn = Arrow(BASE, BASE)
        term = App(f, App(g, Lit(0)))
        context = {f: (fn, hf), g: (fn, hg)}
        proof = derive(term, context)
        switched = OfApp(hg, OfApp(hf, OfLit(0)))
        self.assertEqual(free_counts(proof), free_counts(switched))
        for fake in (switched, OfApp(hf, OfApp(hf, OfLit(0))), OfApp(hf, OfApp(hg, OfLit(1)))):
            with self.assertRaises(TypingError):
                verify(term, fake, context)
        with self.assertRaises(TypingError):
            next(preservation(program(), OfLit(0)))

    def test_bad_hypotheses_and_unused_parameters(self):
        x, y, h = Name(), Name(), hypothesis()
        with self.assertRaises(TypingError):
            derive(App(x, y), {x: (Arrow(BASE, BASE), h), y: (BASE, h)})
        with self.assertRaises(TypingError):
            derive(Lam(BASE, Abs(x, Lit(0))))
        for context in ([x], {x: BASE}, {x: (BASE, y)}):
            with self.assertRaises(TypeError):
                derive(x, context)
        with self.assertRaises(TypeError):
            OfLam(Abs(x, h))
        with self.assertRaises(TypeError):
            OfLam(Abs(x, Abs(y, y)))
        with self.assertRaises(TypeError):
            OfApp(h, Lit(0))
        with self.assertRaises(TypeError):
            OfLit(False)

    def test_deep_evaluation_frames_and_binders(self):
        x = Name()
        term = Lit(0)
        identity = Lam(BASE, Abs(x, x))
        for _ in range(1500):
            term = App(identity, term)
        steps = preservation(term)
        next(steps)
        self.assertEqual(verify(*next(steps)), BASE)
        names = [Name() for _ in range(1500)]
        term = Lit(0)
        for f in names:
            term = App(f, term)
        for f in names:
            term = Lam(Arrow(BASE, BASE), Abs(f, term))
        self.assertIsInstance(verify(term, derive(term)), Arrow)
