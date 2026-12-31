"""Test how many times a program in No may use each input.

Compare the quantitative argument rules in Edward Kmett's No.
https://github.com/ekmett/no/blob/2a85f5034f6df69f534b0028106ecd1628b6190a/src/core/lf.rs#L2624-L2725

Find test commands and coverage in ../../../docs/PROPERTIES.md
https://github.com/bellissimogiorno/nominal-sets/blob/main/docs/PROPERTIES.md

Explore the ticket example and locate the Rust rules in ../../../docs/NO_LF.md
https://github.com/bellissimogiorno/nominal-sets/blob/main/docs/NO_LF.md
"""

if __name__ == "__main__":
    if __package__:
        from .__main__ import run_file
    else:
        from pathlib import Path
        from runpy import run_path
        run_file = run_path(str(Path(__file__).resolve().with_name("__main__.py")))["run_file"]
    raise SystemExit(run_file(__file__, __doc__))

from unittest import TestCase

from hypothesis import example, given, strategies as st

from nominal_sets import Abs, CaptureError, Name, free_counts, substitute, support
from nominal_sets.debruijn import Index, Scope, decode, encode, subst_under
from nominal_sets.no_core import (
    App, Const, Pair, Pi, Proj, TypingError, With, abstract_pattern, arrow, check, normalise, whnf,
)

_nat = Const("nat")
_grade = st.sampled_from((0, 1, "many"))
_trip = st.integers(0, 1000)


class KernelLaws(TestCase):
    @given(st.lists(_grade, max_size=12), _grade, st.booleans())
    def test_pi_binds_just_the_result(self, prefix, grade, shadow):
        """A domain reference stays outside its own binder even on token reuse."""
        x = Name("x")
        y = x if shadow else Name("x")
        term = Pi(grade, x, Abs(y, App(x, y)))
        expected = Pi(grade, Index(len(prefix)),
                      Scope(App(Index(0 if shadow else len(prefix) + 1), Index(0))))
        for q in reversed(prefix):
            term = arrow(_nat, term, q)
            expected = Pi(q, _nat, Scope(expected))
        self.assertEqual(encode(term, [x]), expected)
        self.assertEqual(decode(expected, [x]), term)
        self.assertEqual(encode(substitute(term, x, _nat)), subst_under(expected, 0, _nat))

    @given(st.permutations((0, 1, 2, 3)), st.lists(st.integers(0, 3), max_size=8))
    def test_pattern_order_and_scope(self, order, slots):
        """Abstract the parameters in application order, allowing unused ones."""
        older = Name("x")
        params = [Name("x") for _ in order]
        args = [params[i] for i in order]
        rhs = expected = older
        for i in slots:
            rhs = App(rhs, params[i])
            expected = App(expected, args[i])
        solution = abstract_pattern(rhs, params, ambient=[older])
        self.assertEqual(support(solution), {older})
        # Arguments are themselves parameter tokens. Each application
        # must protect the earlier replacements from later binders.
        for arg in args:
            solution = solution.instantiate(arg)
        self.assertEqual(solution, expected)
        with self.assertRaises(CaptureError):
            abstract_pattern(rhs, params)

    @given(st.lists(st.booleans(), max_size=10), st.booleans(), _trip, _trip)
    @example([], True, 17, 17)
    @example([True, False], False, 17, 18)
    def test_projection_in_a_declaration(self, layers, first, supplied, expected):
        """Selecting a type before checking or during conversion gives the same answer."""
        x = Name()
        fare = Const("ticket")
        actual = App(fare, supplied)
        selected = App(fare, expected)
        goal = Proj("fst", Pair(selected, _nat)) if first else Proj("snd", Pair(_nat, selected))
        for left in layers:
            wrap = (lambda a: With(a, _nat)) if left else (lambda a: arrow(_nat, a))
            actual, goal = wrap(actual), wrap(goal)
        if supplied == expected:
            check(x, goal, {x: (1, actual)})
        else:
            with self.assertRaises(TypingError):
                check(x, goal, {x: (1, actual)})

    @given(st.lists(st.integers(0, 3), min_size=1, max_size=12), st.sampled_from([None, False, 0, Index(0)]))
    def test_ill_formed_declaration(self, path, bad):
        """Even identical declared and expected trees cannot justify missing types."""
        x = Name()
        for field in path:
            bad = (arrow(bad, _nat), arrow(_nat, bad), With(bad, _nat), With(_nat, bad))[field]
        with self.assertRaises(TypingError):
            check(x, bad, {x: (1, bad)})

    @given(_trip, _trip)
    @example(17, 17)
    @example(17, 18)
    def test_dependent_application(self, supplied, requested):
        """The actual trip number enters the type of the issued ticket."""
        issue, n = Name(), Name()
        ticket = Const("ticket")
        ctx = {issue: (1, Pi(0, _nat, Abs(n, App(ticket, n))))}
        term, goal = App(issue, supplied), App(ticket, requested)
        if supplied == requested:
            check(term, goal, ctx)
        else:
            with self.assertRaises(TypingError):
                check(term, goal, ctx)

    @given(_grade, _grade, _grade)
    def test_argument_grades(self, variable, first, second):
        """Compare two argument positions against an explicit permission table."""
        x, f = Name(), Name()
        ctx = {x: (variable, _nat),
               f: (1, arrow(_nat, arrow(_nat, _nat, second), first))}
        term = App(App(f, x), x)
        # Both occurrences are present structurally, whatever their grades.
        self.assertEqual(free_counts(term)[x], 2)
        allowed = (variable == "many" or
                   variable == 0 and first == second == 0 or
                   variable == 1 and (first, second) in ((1, 0), (0, 1)))
        if allowed:
            check(term, _nat, ctx)
        else:
            with self.assertRaises(TypingError):
                check(term, _nat, ctx)

    @given(st.integers(0, 7), st.integers(0, 7), st.booleans())
    @example(3, 3, True)
    @example(5, 3, False)
    def test_choices_share_the_same_inputs(self, first, second, take_left):
        """Two sets of the same size may still spend different tickets."""
        tickets = [Name("t") for _ in range(3)]
        combine = Name("combine")
        ctx = {x: (1, _nat) for x in tickets}
        ctx[combine] = ("many", arrow(_nat, arrow(_nat, _nat)))

        def spend(mask, acc):
            for bit, name in enumerate(tickets):
                if mask & (1 << bit):
                    acc = App(App(combine, name), acc)
            return acc

        pair = Pair(spend(first, 0), spend(second, 0))
        choice = Proj("fst" if take_left else "snd", pair)
        # The outer context spends exactly the complement of branch one.
        term = spend(7 ^ first, choice)
        if first == second:
            check(term, _nat, ctx)
        else:
            with self.assertRaises(TypingError):
                check(term, _nat, ctx)
        self.assertEqual(whnf(choice), spend(first if take_left else second, 0))

    @given(st.lists(st.booleans(), min_size=1, max_size=10), st.booleans())
    def test_delayed_arguments_under_binders(self, choices, first):
        """Quoting a delayed argument agrees with capture-avoiding beta substitution."""
        x, y, outer = Name("x"), Name("x"), Name("x")
        body = argument = x
        for choice in choices:
            body = Pair(body, y) if choice else App(outer, body)
            argument = App(outer, argument) if choice else Pair(y, argument)
        arg = y if first else argument
        binder = Abs(x, Abs(y, body))
        expected = binder.instantiate(arg)
        actual = normalise(App(binder, arg))
        self.assertEqual(actual, expected)
        self.assertEqual(normalise(actual), actual)
        self.assertEqual(encode(actual, [outer, x, y]), encode(expected, [outer, x, y]))
