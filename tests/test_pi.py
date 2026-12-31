"""Check which processes can communicate and what happens to private names."""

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

from nominal_sets import Abs, Name, Nom, pi, support
from nominal_sets.pi import New, Parallel, Receive, Send, Stop, Tau, new, outcomes, receive, steps


class CommunicationTests(unittest.TestCase):
    def test_forced_exchanges_build_only_the_final_process(self):
        channel, value, report = Name(), Name(), Name()
        sender = Send(channel, value)
        listener = receive(channel, lambda x: Send(report, x))
        for _ in range(8):
            sender = Send(channel, value, sender)
            listener = Receive(channel, Abs(Name(), listener))
        session = New(Nom((channel,), Parallel(sender, listener)))
        with patch.object(pi, "_pack", wraps=pi._pack) as pack:
            self.assertEqual(list(outcomes(session)), [Send(report, value)])
            pack.assert_called_once()

    def test_two_schedules_open_shared_syntax_as_two_independent_scopes(self):
        report = Name()
        offer = Tau(new(lambda x: Send(report, x)))
        # Either side can step first. One outcome, two different locals.
        result, = outcomes(Parallel(offer, offer))
        names, body = result.scope.open()
        self.assertEqual(len(names), 2)
        self.assertEqual(set(names), {body.left.message, body.right.message})
        self.assertEqual(support(result), {report})

    def test_forced_silent_steps_share_one_freshening_of_nested_restrictions(self):
        report, x = Name(), Name()
        final = Send(report, x)
        process = final
        for _ in range(1200):
            # The inactive right side delays discovering that τ is alone.
            process = New(Nom((x,), Parallel(Tau(process), Stop())))
        with patch.object(pi, "transform", wraps=pi.transform) as freshen:
            self.assertEqual(list(outcomes(process)), [New(Nom((x,), final))])
            freshen.assert_called_once()

    def test_outcomes_skips_forced_silent_steps_under_a_restriction(self):
        report, private = Name(), Name()
        final = Send(report, private)
        process = final
        for _ in range(2000):
            process = Tau(process)
        source = New(Nom((private,), process))
        self.assertEqual(list(outcomes(source)), [New(Nom((private,), final))])

    def test_tau_guards_one_step_and_keeps_restrictions_private(self):
        report, value = Name(), Name()

        def exchange(c):
            return Parallel(Send(c, value), receive(c, lambda x: Send(report, x)))

        guarded = new(lambda c: Tau(exchange(c)))
        self.assertEqual(steps(guarded), (new(exchange),))
        self.assertEqual(steps(Tau(new(exchange))), (new(exchange),))
        self.assertEqual(list(outcomes(guarded)), [Send(report, value)])
        self.assertEqual(steps(Send(report, value, Tau())), ())

    def test_tau_moves_come_first_without_suppressing_communication(self):
        c, value = Name(), Name()
        send = Send(c, value)
        recv = receive(c, lambda _: Stop())
        pair = Parallel(send, recv)
        self.assertEqual(steps(Parallel(Tau(send), Tau(recv))), (
            Parallel(send, Tau(recv)), Parallel(Tau(send), recv),
        ))
        self.assertEqual(steps(Parallel(pair, Tau())), (pair, Tau()))
        self.assertEqual(list(outcomes(Parallel(pair, Tau()))), [Stop()])

    def test_wide_parallel_rows_keep_their_order_without_deep_nesting(self):
        channel = Name()
        offers = [Send(channel, Name()) for _ in range(512)]
        flat = Stop()
        for offer in reversed(offers):
            flat = Parallel(offer, flat)
        # Its balanced form has depth nine, regardless of the input grouping.
        level = offers
        while len(level) > 1:
            level = [Parallel(a, b) for a, b in zip(level[::2], level[1::2])]
        balanced, = level
        self.assertEqual(list(outcomes(balanced)), [balanced])
        self.assertEqual(list(outcomes(flat)), [balanced])

    def test_only_unguarded_prefixes_can_communicate(self):
        a, b = Name(), Name()
        pair = Parallel(Send(a, b), receive(a, lambda _: Stop()))
        for p in (Send(b, b, pair), receive(b, lambda _: pair)):
            self.assertEqual(steps(p), ())
            self.assertEqual(list(outcomes(p)), [p])
        self.assertEqual(steps(pair), (Stop(),))
        self.assertEqual(list(outcomes(pair)), [Stop()])

    def test_repeated_sends_give_two_choices_but_one_outcome(self):
        channel, value = Name(), Name()
        send = Send(channel, value)
        system = Parallel(Parallel(send, send), receive(channel, lambda _: Stop()))
        self.assertEqual(steps(system), (send, send))
        self.assertEqual(list(outcomes(system)), [send])

    def test_either_receiver_can_win_in_left_to_right_order(self):
        c, a, b, value = Name(), Name(), Name(), Name()
        left = receive(c, lambda x: Send(a, x))
        right = receive(c, lambda x: Send(b, x))
        system = Parallel(left, Parallel(Send(c, value), right))
        self.assertEqual(steps(system), (
            Parallel(Send(a, value), right),
            Parallel(left, Send(b, value)),
        ))

    def test_channel_is_outside_the_input_binder(self):
        x, y = Name(), Name()
        term = Receive(x, Abs(x, Send(x, x)))
        self.assertEqual(support(term), {x})
        self.assertEqual(steps(Parallel(Send(x, y), term)), (Send(y, y),))

    def test_received_name_stays_free_under_nested_inputs_and_restrictions(self):
        x, y, channel = Name(), Name(), Name()
        for body, expected in (
            (Receive(y, Abs(y, Send(x, y))), receive(y, lambda z: Send(y, z))),
            (New(Nom((y,), Send(x, y))), new(lambda z: Send(y, z))),
        ):
            process = Parallel(Send(channel, y), Receive(channel, Abs(x, body)))
            result, = steps(process)
            self.assertEqual(result, expected)
            self.assertEqual(support(result), {y})

    def test_private_and_public_offers_never_meet_by_accident(self):
        a = Name()
        send = Send(a, a)
        recv = receive(a, lambda _: Stop())
        self.assertEqual(steps(Parallel(New(Nom((a,), send)), recv)), ())
        self.assertEqual(steps(New(Nom((a,), Parallel(send, recv)))), (Stop(),))
        self.assertEqual(list(outcomes(New(Nom((a,), Parallel(Stop(), Stop()))))), [Stop()])

    def test_sort_mismatch_blocks_only_that_receiver(self):
        c, p = Name(), Name(sort="port")
        ordinary = receive(c, lambda _: Stop())
        special = receive(c, lambda _: Stop(), sort="port")
        self.assertEqual(steps(Parallel(Send(c, p), Parallel(ordinary, special))), (ordinary,))

    def test_invalid_syntax_has_local_diagnostics(self):
        n = Name()
        for build in (
            lambda: Send("channel", n), lambda: Send(n, 1), lambda: Send(n, n, None),
            lambda: Receive("channel", Abs(n, Stop())), lambda: Receive(n, Abs(n, 3)),
            lambda: Parallel(Stop(), None), lambda: New(Nom.pure("body")),
            lambda: Tau(None), lambda: steps(42),
        ):
            with self.subTest(build=build), self.assertRaises(TypeError):
                build()
