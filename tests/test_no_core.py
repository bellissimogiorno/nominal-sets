"""Check variable scope and resource use in the No case study.

https://github.com/ekmett/no/blob/2a85f5034f6df69f534b0028106ecd1628b6190a/src/core/lf_parse.rs#L3643-L3669
https://github.com/ekmett/no/blob/2a85f5034f6df69f534b0028106ecd1628b6190a/src/core/lf.rs#L4187-L4219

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

from examples.no_lf import open_result, redeem
from nominal_sets import Abs, CaptureError, Name, free_counts, substitute, support
from nominal_sets.debruijn import Index, Scope, decode, encode, loose, strengthen, subst_under
from nominal_sets.no_core import (
    App, Const, Pair, Pi, Proj, TypingError, With, abstract_pattern, arrow, check, normalise, whnf,
)


NAT = Const("nat")


class KernelScopes(TestCase):
    def test_open_result(self):
        # There are two object variables and two proof variables before
        # the inner lambda. Its object slot counts even though it is erased.
        of_app, of_lam = Const("ofApp"), Const("ofLam")
        inner = App(App(of_app, Index(3)), Index(0))
        lam = App(of_lam, Scope(Scope(inner, "proof")))
        body = App(App(of_app, lam), Index(0))
        expected = Scope(Scope(Scope(Scope(body, "proof"), "proof")))
        self.assertEqual(encode(open_result()), expected)
        self.assertEqual(decode(expected), open_result())

    def test_long_dependent_telescope(self):
        # lf_parse.rs, long_dependent_telescope. Two parameters share the
        # type universe. One implicit slot and n anonymous arrows follow.
        n = 2048
        a, b, x = Name("a"), Name("b"), Name("x")
        tail = a
        for _ in range(n):
            tail = arrow(a, tail)
        tail = Pi(0, a, Abs(x, tail))
        universe = Const("type")
        outer = Pi(0, universe, Abs(a, Pi(0, universe, Abs(b, tail))))
        indexed = encode(outer)
        self.assertEqual(loose(indexed), 0)
        self.assertEqual(decode(indexed), outer)
        for level in range(n + 3):
            self.assertEqual(indexed.grade, 0 if level < 3 else 1)
            self.assertEqual(indexed.domain, universe if level < 2 else Index(level - 1))
            indexed = indexed.codomain.body
        self.assertEqual(indexed, Index(n + 2))

    def test_substitution_across_both_children(self):
        # lf.rs, application_substitution_crosses_both_children.
        here, slot, older = map(Index, range(3))
        before = Scope(App(App(here, slot), App(older, here)))
        arg = App(Const("f"), here)
        after = Scope(App(App(here, App(Const("f"), slot)), App(slot, here)))
        self.assertEqual(subst_under(before, 0, arg), after)
        a, b = Name(), Name()
        nominal = substitute(decode(before, [a, b]), a, decode(arg, [b]))
        self.assertEqual(encode(nominal, [b]), after)

    def test_pi_scope_and_strengthening_an_erased_field(self):
        # The domain refers to the external x. In the codomain the same
        # identity denotes the newest binding. Only the latter has depth 1.
        x = Name("x")
        product = Pi(0, x, Abs(x, x))
        tree = encode(product, [x])
        self.assertEqual(tree, Pi(0, Index(0), Scope(Index(0))))
        with self.assertRaises(ValueError):
            strengthen(tree)
        self.assertEqual(subst_under(tree, 0, NAT), Pi(0, NAT, Scope(Index(0))))
        self.assertEqual(encode(arrow(NAT, x), [x]).codomain.body, Index(1))

    def test_large_telescope_alignment(self):
        # Repeated source tokens shadow one another. The product domains
        # still see the earlier binders, and the final parameter is live.
        a, x, y = Name("a"), Name("x"), Name("y")
        term = Abs(x, x)
        ty = Pi(1, a, Abs(y, a))
        for _ in range(2048):
            term = Abs(x, term)
            ty = Pi(0, Const("type"), Abs(a, ty))
        check(term, ty)
        self.assertEqual(normalise(term), term)

    def test_abstract_only_the_permitted_younger_parameters(self):
        a, x, y, z = (Name("x") for _ in range(4))
        rhs = App(App(a, x), y)
        solution = abstract_pattern(rhs, [y, x], ambient=[a])
        self.assertEqual(encode(solution, [a]), Scope(Scope(App(App(Index(2), Index(0)), Index(1)))))
        self.assertEqual(whnf(App(App(solution, y), x)), rhs)
        with self.assertRaises(CaptureError) as failure:
            abstract_pattern(rhs, [x, z], ambient=[a])
        self.assertIn(repr(y), str(failure.exception))
        with self.assertRaises(TypeError):
            abstract_pattern(App(x, Index(0)), [x])
        for invalid in ([x, x], [a], [0]):
            with self.assertRaises((TypeError, ValueError)):
                abstract_pattern(a, invalid, ambient=[a])

    def test_pattern_scope_uses_one_snapshot_of_each_sequence(self):
        x, y, a, b, outsider = (Name() for _ in range(5))

        class Changing(list):
            def __iter__(self):
                yield from super().__iter__()
                self[:] = [outsider]  # A second read would admit an escaping name.

        with self.assertRaises(CaptureError):
            abstract_pattern(outsider, Changing([x]))
        with self.assertRaises(CaptureError):
            abstract_pattern(outsider, [x], ambient=Changing([a]))

        rhs = Pair(App(x, y), App(a, b))
        solution = abstract_pattern(rhs, Changing([x, y]), ambient=Changing([a, b]))
        body = Pair(App(Index(1), Index(0)), App(Index(2), Index(3)))
        self.assertEqual(encode(solution, [a, b]), Scope(Scope(body)))

    def test_a_malformed_rhs_is_not_a_scope_error(self):
        x = Name("x")
        cycle = []
        cycle.append(cycle)
        for argument, reason in ((cycle, "cyclic"), (float("nan"), "NaN")):
            with self.assertRaisesRegex(ValueError, reason) as failure:
                abstract_pattern(App(x, argument), [x])
            self.assertNotIsInstance(failure.exception, CaptureError)


class QuantitativeChecking(TestCase):
    def test_an_indexed_product_cannot_hide_behind_a_projection(self):
        x = Name()
        hidden = Pi(1, NAT, Scope(Index(0)))
        goal = Proj("fst", Pair(hidden, NAT))
        with self.assertRaisesRegex(TypingError, "Decode indices"):
            check(Abs(x, x), goal)
        with self.assertRaisesRegex(TypingError, "Decode indices"):
            check(App(x, 1), NAT, {x: (1, goal)})

    def test_a_shared_declaration_is_checked_once_per_context(self):
        a, x = Name(), Name()
        ty = With(a, a)
        context = {a: (0, Const("type")), x: (1, ty), Name(): (0, ty)}
        with patch("nominal_sets.no_core.support", wraps=support) as scan:
            check(x, ty, context)
            scan.assert_called_once_with(ty)
        # Reusing the same type in a different context must recheck its scope.
        with self.assertRaisesRegex(TypingError, "Undeclared"):
            check(x, ty, {x: (1, ty)})

    def test_offer_and_both_ticket_equations(self):
        service, goal = redeem()
        check(service, goal)
        d, t = Name(), Name()
        offer = App(App(App(service, 17), d), t)
        self.assertEqual(free_counts(whnf(offer)), {d: 2, t: 2})
        self.assertFalse(support(goal))
        for side in ("fst", "snd"):
            self.assertEqual(whnf(Proj(side, offer)), App(Proj(side, d), t))
        check(decode(encode(service)), decode(encode(goal)))

    def test_application_instantiates_the_codomain(self):
        provider, trip = Name(), Name()
        ticket = Const("ticket")
        family = Pi(0, NAT, Abs(trip, App(ticket, trip)))
        ctx = {provider: (1, family)}
        check(App(provider, 17), App(ticket, 17), ctx)
        with self.assertRaises(TypingError):
            check(App(provider, 17), App(ticket, 18), ctx)

    def test_dependent_application_can_create_a_redex_in_a_type(self):
        issue, f, x = Name(), Name(), Name()
        ticket = Const("ticket")
        result = App(ticket, App(f, 17))
        family = Pi(0, arrow(NAT, NAT), Abs(f, result))
        term = App(issue, Abs(x, x))
        check(term, App(ticket, 17), {issue: (1, family)})
        with self.assertRaises(TypingError):
            check(term, App(ticket, 18), {issue: (1, family)})

    def test_shared_choice_versus_sequential_uses(self):
        x, f = Name(), Name()
        branch = App(f, x)
        ctx = {f: (1, arrow(NAT, NAT)), x: (1, NAT)}
        check(Pair(branch, branch), With(NAT, NAT), ctx)
        check(Proj("snd", Pair(branch, branch)), NAT, ctx)
        with self.assertRaisesRegex(TypingError, "different linear"):
            check(Pair(branch, 0), With(NAT, NAT), ctx)
        with self.assertRaisesRegex(TypingError, "unavailable"):
            check(App(f, branch), NAT, ctx)
        with self.assertRaisesRegex(TypingError, "Unused linear"):
            check(0, NAT, ctx)

    def test_erased_argument_is_checked_but_does_not_spend(self):
        f, x = Name(), Name()
        ctx = {f: (1, arrow(NAT, arrow(NAT, NAT), 0)), x: (1, NAT)}
        check(App(App(f, x), x), NAT, ctx)
        with self.assertRaises(TypingError):
            check(App(App(f, Const("wrong")), x), NAT, ctx)
        with self.assertRaisesRegex(TypingError, "Erased"):
            check(Abs(x, x), arrow(NAT, NAT, 0))
        with self.assertRaisesRegex(TypingError, "Unused"):
            check(Abs(x, 0), arrow(NAT, NAT, 1))
        check(Abs(x, 0), arrow(NAT, NAT, "many"))

    def test_unrestricted_argument_has_only_its_own_linear_inputs(self):
        f, x, h = Name(), Name(), Name()
        fn = arrow(NAT, NAT)
        ctx = {f: (1, arrow(fn, NAT, "many"))}
        check(App(f, Abs(x, x)), NAT, ctx)
        with self.assertRaisesRegex(TypingError, "unavailable"):
            check(App(f, Abs(x, App(h, x))), NAT, {**ctx, h: (1, fn)})
        check(App(f, Abs(x, App(h, x))), NAT, {**ctx, h: ("many", fn)})
        with self.assertRaisesRegex(TypingError, "Unused"):
            check(App(f, Abs(x, 0)), NAT, ctx)

    def test_context_order_and_inference_errors(self):
        n, x = Name(), Name()
        fare = App(Const("fare"), n)
        check(x, fare, {n: (0, NAT), x: (1, fare)})
        with self.assertRaises(TypingError):
            check(x, fare, {x: (1, fare), n: (0, NAT)})
        for term in (x, App(1, 2), Proj("fst", 1), Abs(x, x), Pair(0, 0), -1, True):
            with self.assertRaises(TypingError):
                check(term, NAT)
        with self.assertRaises(TypingError):
            check(0, None)
        for q in (-1, True, 2, "1", 1.0):
            with self.assertRaises(ValueError):
                arrow(NAT, NAT, q)
        with self.assertRaises(TypeError):
            Pi(1, NAT, NAT)
        with self.assertRaises(ValueError):
            Proj("third", x)

    def test_a_false_boolean_value_does_not_erase_a_context(self):
        class Context(dict):
            def __bool__(self):
                return False

        x = Name()
        context = Context({x: (1, NAT)})
        check(x, NAT, context)
        with self.assertRaisesRegex(TypingError, "Unused linear"):
            check(0, NAT, context)

    def test_missing_types_cannot_request_inference(self):
        # None is the checker's private inference marker. It must never
        # reach a branch, domain or codomain from a public declaration.
        x = Name()
        for invalid in (None, 17, False, [NAT], Index(0), Scope(NAT)):
            for goal in (With(invalid, NAT), arrow(invalid, NAT), arrow(NAT, invalid)):
                with self.subTest(goal=goal), self.assertRaises(TypingError):
                    check(x, goal, {x: (1, goal)})
        with self.assertRaises(TypingError):
            check(Pair(17, 18), With(None, NAT))
        with self.assertRaises(TypingError):
            check(Abs(x, x), arrow(None, None))
        for bad in (Pi(0, NAT, Scope(Index(0))), App(Const("ticket"), Index(0))):
            with self.assertRaises(TypingError):
                check(x, bad, {x: (1, bad)})

    def test_scope_is_lexical_inside_declarations(self):
        x, y = Name(), Name()
        ty = Pi(0, NAT, Abs(x, With(arrow(x, x), x)))
        check(y, ty, {y: (1, ty)})
        with self.assertRaisesRegex(TypingError, "Undeclared"):
            check(0, With(ty, x))
        with self.assertRaisesRegex(TypingError, "Undeclared"):
            check(0, Pi(0, x, Abs(x, NAT)))

    def test_projection_in_a_type_can_be_at_the_root(self):
        other = Const("other")
        check(17, Proj("fst", Pair(NAT, other)))
        with self.assertRaises(TypingError):
            check(17, Proj("snd", Pair(NAT, other)))

    def test_type_conversion_has_a_configurable_budget(self):
        goal = With(NAT, NAT)
        for _ in range(101):
            goal = Proj("fst", Pair(goal, NAT))
        term = Pair(0, 1)
        check(term, goal)
        check(term, goal, max_steps=101)
        with self.assertRaisesRegex(RuntimeError, "head reduction"):
            check(term, goal, max_steps=100)
        name = Name()
        ctx = {name: (1, With(NAT, NAT))}
        check(name, goal, ctx, max_steps=101)
        with self.assertRaisesRegex(RuntimeError, "normalisation"):
            check(name, goal, ctx, max_steps=100)
        with self.assertRaises(TypeError):
            check(0, NAT, max_steps=True)

    def test_projection_is_lazy_and_neutral_spines_keep_order(self):
        x = Name()
        double = Abs(x, App(x, x))
        loop = App(double, double)
        self.assertEqual(whnf(Proj("fst", Pair(17, loop)), max_steps=1), 17)
        self.assertEqual(normalise(Proj("fst", Pair(17, loop)), max_steps=1), 17)
        with self.assertRaises(RuntimeError):
            normalise(Abs(x, loop), max_steps=4)
        self.assertEqual(whnf(Abs(x, loop), max_steps=0), Abs(x, loop))
        with self.assertRaises(RuntimeError):
            whnf(Proj("snd", Pair(17, loop)), max_steps=4)
        neutral = Proj("snd", App(x, loop))
        self.assertEqual(whnf(neutral, max_steps=0), neutral)
        with self.assertRaises(TypeError):
            whnf(17, max_steps=True)

    def test_a_projection_can_expose_an_intact_neutral_subterm(self):
        neutral = Proj("snd", App(Name(), 1))
        choose = Proj("fst", Pair(neutral, 2))
        # Two outer operations still need to wrap the selected subterm.
        result = whnf(Proj("fst", App(choose, 3)), max_steps=1)
        self.assertEqual(result, Proj("fst", App(neutral, 3)))
        self.assertIs(result.pair.function, neutral)

    def test_normalisation_reuses_only_unchanged_projections(self):
        neutral = Proj("snd", Proj("fst", Name()))
        self.assertIs(normalise(neutral, max_steps=0), neutral)
        # Selecting one field exposes the intact chain. Only its outer
        # projection needs to be rebuilt to point at the selected field.
        changed = Proj("fst", Proj("snd", Pair(0, neutral)))
        result = normalise(changed, max_steps=1)
        self.assertEqual(result.side, "fst")
        self.assertIs(result.pair, neutral)

    def test_readback_preserves_unchanged_branches_in_each_environment(self):
        x, f = Name(), Name()
        call = App(f, x)
        pair = Pair(call, call)
        # The same call is open in one branch and under a binder in the other.
        value = normalise(Pair(pair, App(Abs(x, pair), 7)), max_steps=1)
        self.assertIs(value.left, pair)
        self.assertIs(value.left.left, call)
        self.assertEqual(value.right, Pair(App(f, 7), App(f, 7)))
        self.assertIs(value.right.left, value.right.right)
        # A substitution may change only the head of a neutral application.
        self.assertEqual(normalise(App(Abs(f, call), x)), App(x, x))

    def test_deep_shared_choices_spend_one_ticket(self):
        # Each path ends at x. Making the same offer twice preserves the
        # resource demand, even though the path count doubles every time.
        x = Name()
        term, goal = x, NAT
        for _ in range(1200):
            term, goal = Pair(term, term), With(goal, goal)
        check(Abs(x, term), arrow(NAT, goal))
        check(Proj("fst", term), goal.left, {x: (1, NAT)})
        self.assertIs(normalise(goal, max_steps=0), goal)
        with self.assertRaises(TypingError):
            check(Pair(x, x), With(NAT, Const("fare")), {x: (1, NAT)})

    def test_shared_nodes_have_position_dependent_requirements(self):
        x = Name()
        # The same literal is a legal argument and an illegal type.
        bad = With(App(Const("fare"), 17), 17)
        with self.assertRaises(TypingError):
            check(x, bad, {x: (1, bad)})
        # The same occurrence can be bound on just one path.
        shared = App(Const("fare"), x)
        with self.assertRaisesRegex(TypingError, "Undeclared"):
            check(0, With(Pi(0, NAT, Abs(x, shared)), shared))

    def test_shadowed_parameter_enters_a_dependent_result(self):
        x, n, issue = Name(), Name(), Name()
        fare = Const("fare")
        ty = Pi(0, NAT, Abs(n, App(fare, n)))
        ctx = {x: (0, NAT), issue: ("many", ty)}
        service = Abs(x, App(issue, x))
        # The first call uses the local x. The second uses the original
        # one from the context after leaving the scope of the service.
        check(Pair(service, App(issue, x)), With(ty, App(fare, x)), ctx)
        with self.assertRaises(TypingError):
            check(service, arrow(NAT, App(fare, x), 0), ctx)

    def test_sharing_preserves_the_reduction_budget_and_scope(self):
        x = Name()
        step = App(Abs(x, x), x)
        shared = Pair(step, step)
        self.assertEqual(normalise(shared, max_steps=2), Pair(x, x))
        with self.assertRaises(RuntimeError):
            normalise(shared, max_steps=1)
        term = Pair(App(Abs(x, shared), 1), App(Abs(x, shared), 2))
        self.assertEqual(normalise(term), Pair(Pair(1, 1), Pair(2, 2)))

    def test_deep_identity_calls_stop_at_the_neutral_head(self):
        x = Name()
        ident = Abs(x, x)
        neutral = App(x, 17)
        self.assertIs(whnf(neutral, max_steps=0), neutral)
        term = neutral
        for _ in range(1800):
            term = App(ident, term)
        for reduce in (whnf, normalise):
            self.assertIs(reduce(term, max_steps=1800), neutral)
            with self.assertRaises(RuntimeError):
                reduce(term, max_steps=1799)
        selected = Proj("snd", Pair(0, neutral))
        self.assertIs(whnf(selected, max_steps=1), neutral)
        # A pending outer call still needs rebuilding after the projection.
        self.assertEqual(whnf(App(selected, 9), max_steps=1), App(neutral, 9))

    def test_deep_delayed_arguments_keep_the_callers_binding(self):
        x, f = Name("x"), Name("f")
        wrap = Abs(x, App(f, x))
        # Each call adds an f to the result. Its argument still sees
        # the outer x, even though every wrapper binds that same name.
        depth = 1200
        term, expected = x, 17
        for _ in range(depth):
            term = App(wrap, term)
            expected = App(f, expected)
        term = App(Abs(x, term), 17)
        self.assertEqual(normalise(term, max_steps=depth + 1), expected)
        with self.assertRaises(RuntimeError):
            normalise(term, max_steps=depth)

    def test_quotation_uses_the_arguments_original_environment(self):
        x, y, z = Name(), Name(), Name()
        # This argument is free at the call site, then delayed under a
        # new binder which happens to have the very same identity.
        term = App(Abs(x, Abs(y, Pair(x, App(Abs(x, x), y)))), y)
        self.assertEqual(normalise(term), Abs(z, Pair(y, z)))
        self.assertEqual(normalise(App(term, 17)), Pair(y, 17))
        dependent = Pi(0, App(Abs(x, x), NAT), Abs(x, With(App(Abs(y, y), x), NAT)))
        self.assertEqual(normalise(dependent), Pi(0, NAT, Abs(z, With(z, NAT))))
        self.assertEqual(normalise(Proj("fst", App(x, App(Abs(y, y), 1)))),
                         Proj("fst", App(x, 1)))
        # The projection must stay between two pending arguments. The
        # inner argument sees the bound y and the outer one sees the free y.
        left = App(Abs(y, Proj("snd", App(x, y))), 1)
        self.assertEqual(normalise(App(left, y)), App(Proj("snd", App(x, 1)), y))
