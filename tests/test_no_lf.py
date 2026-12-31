"""Check function types and evaluation in the No case study.

https://github.com/ekmett/no/blob/2a85f5034f6df69f534b0028106ecd1628b6190a/examples/linear-stlc.no#L12-L26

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

from examples.no_lf import display, program
from nominal_sets import Abs, Name, free_counts, support
from nominal_sets.no_lf import (
    BASE, App, Arrow, IApp, ILam, Index, Lam, Lit, TypingError,
    from_indices, reductions, to_indices, type_of,
)


class Translation(TestCase):
    def test_nested_shadowing_restores_outer_and_external_slots(self):
        # The innermost x shadows a lambda, which itself shadows the input.
        # The y binder shifts the outer lambda's x one place away.
        x, y = Name("x"), Name("y")
        inner = App(Lam(BASE, Abs(x, x)), x)
        term = App(Lam(BASE, Abs(x, Lam(BASE, Abs(y, inner)))), x)
        body = IApp(ILam(BASE, Index(0)), Index(1))
        expected = IApp(ILam(BASE, ILam(BASE, body)), Index(2))
        context = [Name(), Name(), x]
        self.assertEqual(to_indices(term, context), expected)
        self.assertEqual(from_indices(expected, context), term)

    def test_self_application_is_translated_once_in_each_scope(self):
        x, y = Name(), Name()
        named, indexed = x, Index(0)
        for _ in range(12):
            named = App(named, named)
            indexed = IApp(indexed, indexed)

        def leaf(tree):
            for _ in range(12):
                self.assertIs(tree.function, tree.argument)
                tree = tree.function
            return tree

        encoded = to_indices(App(Lam(BASE, Abs(y, named)), named), [x])
        self.assertEqual(leaf(encoded.function.body), Index(1))
        self.assertEqual(leaf(encoded.argument), Index(0))
        decoded = from_indices(IApp(ILam(BASE, indexed), indexed), [x])
        binding = decoded.function.binding
        self.assertEqual(leaf(binding._body), binding._name)
        self.assertNotEqual(binding._name, x)
        self.assertEqual(leaf(decoded.argument), x)

    def test_nearest_first_and_context_order(self):
        f, x = Name("x"), Name("x")
        tree = ILam(BASE, IApp(Index(2), IApp(Index(1), Index(0))))
        term = from_indices(tree, [x, f])
        z = Name("x")
        self.assertEqual(term, Lam(BASE, Abs(z, App(f, App(x, z)))))
        self.assertEqual(to_indices(term, [x, f]), tree)
        self.assertEqual(to_indices(term, [f, x]),
                         ILam(BASE, IApp(Index(1), IApp(Index(2), Index(0)))))

    def test_scope_does_not_depend_on_spelling_or_typing(self):
        # The two subtrees share a token and a hint. Only the first has a binder.
        x = Name("x", "term")
        shared = App(x, x)
        term = App(Lam(BASE, Abs(x, shared)), shared)
        pair = IApp(Index(0), Index(0))
        self.assertEqual(to_indices(term, [x]), IApp(ILam(BASE, pair, "term"), pair))
        self.assertEqual(free_counts(term), {x: 2})
        other = ILam(BASE, Lit(1), "other")
        self.assertEqual(to_indices(from_indices(other)), other)
        self.assertNotEqual(from_indices(other), from_indices(ILam(BASE, Lit(1))))

    def test_substitution_crossing_a_binder(self):
        f, x = Name("f"), Name("x")
        template = Abs(f, Lam(BASE, Abs(x, App(f, x))))
        result = template.instantiate(x)
        self.assertEqual(support(result), {x})
        self.assertEqual(to_indices(result, [x]), ILam(BASE, IApp(Index(1), Index(0))))
        arrow = Arrow(BASE, BASE)
        self.assertEqual(type_of(result, {x: arrow}), arrow)

    def test_context_errors_and_dangling_indices(self):
        x = Name()
        for context, error in (([x, x], ValueError), ([x, 0], TypeError),
                               ({x}, TypeError), ("bad", TypeError)):
            with self.subTest(context=context):
                with self.assertRaises(error):
                    from_indices(Lit(0), context)
                with self.assertRaises(error):
                    to_indices(Lit(0), context)
        with self.assertRaisesRegex(ValueError, "Free name"):
            to_indices(x, [x.fresh()])
        with self.assertRaisesRegex(ValueError, "Unbound index"):
            from_indices(ILam(BASE, Index(1)))
        with self.assertRaisesRegex(ValueError, "Unbound index"):
            from_indices(IApp(ILam(BASE, Index(0)), Index(0)))

    def test_reject_mixed_representations_and_invalid_constants(self):
        for construct in (Index, Lit):
            with self.assertRaises(ValueError):
                construct(-1)
            for n in (True, 1.0, "1"):
                with self.assertRaises(TypeError):
                    construct(n)
        x = Name()
        for build in (lambda: App(x, Index(0)), lambda: IApp(x, Index(0)),
                      lambda: Lam(BASE, Abs(x, Index(0))), lambda: Lam(BASE, x),
                      lambda: ILam(BASE, x), lambda: Arrow(BASE, Lit(0)),
                      lambda: to_indices(Index(0)), lambda: from_indices(x)):
            with self.assertRaises(TypeError):
                build()
        with self.assertRaises(ValueError):
            ILam(BASE, Index(0), "")

    def test_deep_indices_and_typing(self):
        # λf1 ... fn. f1 (... (fn 0)) needs all n linear parameters.
        depth = 1600
        arrow = Arrow(BASE, BASE)
        tree = Lit(0)
        expected = BASE
        for i in range(depth):
            tree = IApp(Index(i), tree)
        for _ in range(depth):
            tree = ILam(arrow, tree)
            expected = Arrow(arrow, expected)
        term = from_indices(tree)
        self.assertEqual(to_indices(term), tree)
        self.assertEqual(type_of(term), expected)
        self.assertEqual(free_counts(term), {})
        self.assertIn("#1599", display(tree))


class LinearEvaluation(TestCase):
    def test_preservation_example(self):
        identity = ILam(BASE, Index(0))
        call = ILam(Arrow(BASE, BASE), IApp(Index(0), Lit(0)))
        steps = list(reductions(program()))
        self.assertEqual([to_indices(t) for t in steps],
                         [IApp(call, identity), IApp(identity, Lit(0)), Lit(0)])
        self.assertEqual([type_of(t) for t in steps], [BASE] * 3)

    def test_function_before_argument_and_no_steps_under_lambdas(self):
        x = Name("x")
        identity = Lam(BASE, Abs(x, x))
        higher = Lam(Arrow(BASE, BASE), Abs(x, x))
        arg = App(identity, Lit(9))
        term = App(App(higher, identity), arg)
        self.assertEqual(list(reductions(term)),
                         [term, App(identity, arg), arg, Lit(9)])
        delayed = Lam(BASE, Abs(x, App(identity, x)))
        self.assertEqual(list(reductions(delayed)), [delayed])

    def test_function_result_remains_a_value(self):
        f, x = Name("f"), Name("x")
        fn = Arrow(BASE, BASE)
        apply = Lam(fn, Abs(f, Lam(BASE, Abs(x, App(f, x)))))
        identity = Lam(BASE, Abs(x, x))
        start = App(apply, identity)
        stop = Lam(BASE, Abs(x, App(identity, x)))
        self.assertEqual(list(reductions(start)), [start, stop])
        self.assertEqual(type_of(start), fn)
        self.assertEqual(type_of(stop), fn)

    def test_linear_shadowing_restores_available_and_consumed_inputs(self):
        x = Name()
        identity = Lam(BASE, Abs(x, x))
        # The inner parameter has the very same identity as the free x.
        context = {x: BASE}
        self.assertEqual(type_of(App(identity, x), context), BASE)
        self.assertEqual(context, {x: BASE})
        arrow = Arrow(BASE, BASE)
        self.assertEqual(type_of(App(x, identity), {x: Arrow(arrow, BASE)}), BASE)
        with self.assertRaisesRegex(TypingError, "Unused parameter"):
            type_of(Lam(BASE, Abs(x, identity)))

    def test_linearity_is_stronger_than_support(self):
        f = Name()
        context = {f: Arrow(BASE, BASE)}
        once = App(f, Lit(0))
        twice = App(f, once)
        self.assertEqual(support(once), support(twice))
        self.assertEqual(type_of(once, context), BASE)
        with self.assertRaisesRegex(TypingError, "already consumed"):
            type_of(twice, context)
        with self.assertRaisesRegex(TypingError, "Unused input"):
            type_of(Lit(0), context)
        # Reject an ill-typed term before exposing even the first step.
        with self.assertRaisesRegex(TypingError, "already consumed"):
            next(reductions(Lam(context[f], Abs(f, twice))))

    def test_invalid_application_and_open_evaluation(self):
        x = Name()
        identity = Lam(BASE, Abs(x, x))
        for term in (App(Lit(0), Lit(1)), App(identity, identity), x):
            with self.assertRaises(TypingError):
                next(reductions(term))
        for context in ({x: 2}, {"x": BASE}, [(x, BASE)]):
            with self.assertRaises(TypeError):
                type_of(x, context)
        with self.assertRaises(TypeError):
            type_of(Index(0))
