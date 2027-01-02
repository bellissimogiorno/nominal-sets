"""Check visible actions and equivalent behaviour in The π-Calculus in FM, §3.2.

Murdoch J. Gabbay, The π-Calculus in FM (2003).
https://doi.org/10.1007/978-94-017-0253-9_10

See ../docs/PI_FM.md
https://github.com/bellissimogiorno/nominal-sets/blob/main/docs/PI_FM.md
"""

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

from nominal_sets import Abs, CaptureError, Name, Nom, _tree, substitute, support
from nominal_sets.pi import New, Parallel, Receive, Send, Stop, Tau, new, receive, steps
from nominal_sets.pi_fm import (
    Input, Output, Silent, bisimilar, early_transitions, transitions,
)


class Residuals(unittest.TestCase):
    def test_parallel_offers_leave_guarded_continuations_untouched(self):
        channel, value = Name(), Name()
        tail = new(lambda x: Send(channel, x))
        for _ in range(12):
            tail = Parallel(tail, tail)  # 4,096 occurrences behind each prefix.
        pause, send = Tau(tail), Send(channel, value, tail)
        with patch.object(_tree, "_rebuild_record", wraps=_tree._rebuild_record) as rebuild:
            first, second = transitions(Parallel(pause, send))
            rebuild.assert_not_called()
        self.assertEqual(first.open()[1], (Silent(), Parallel(tail, send)))
        self.assertEqual(second.open()[1], (Output(channel, value), Parallel(pause, tail)))

    def test_shared_input_opens_only_its_own_parameter(self):
        # x serves as the public address, the parameter and a shadowing
        # parameter. Only the first input's continuation gets the message.
        x, value = Name(sort="port"), Name(sort="port")
        inner = Abs(x, Send(x, x))
        listener = Receive(x, Abs(x, Receive(x, inner)))
        left, right = transitions(Parallel(listener, listener))
        after = Receive(value, inner)
        self.assertEqual(left.instantiate(value), (Input(x, value), Parallel(after, listener)))
        self.assertEqual(right.instantiate(value), (Input(x, value), Parallel(listener, after)))

    def test_canonical_bound_output_has_one_residual(self):
        a, r, s = Name(), Name(), Name()
        move, = transitions(new(lambda y: Send(a, y)))
        self.assertEqual(support(move), {a})
        for name in (r, s):
            self.assertEqual(move, Abs(name, (Output(a, name), Stop())))
            self.assertEqual(move.open_at(name), (Output(a, name), Stop()))
        self.assertRaises(CaptureError, move.open_at, a)
        self.assertNotEqual(move, transitions(Send(a, r))[0])

    def test_only_the_exported_object_leaves_the_restriction(self):
        a, r, s, spare = Name(), Name(), Name(), Name()
        body = Send(a, r, Send(r, s))
        expected = Abs(r, (Output(a, r), New(Nom((s,), Send(r, s)))))
        for names in ((r, s), (s, r, spare)):
            self.assertEqual(transitions(New(Nom(names, body))), (expected,))
        once = Send(a, r)
        self.assertEqual(transitions(New(Nom((r,), once))),
                         transitions(New(Nom((spare, r), once))))
        self.assertEqual(transitions(New(Nom((spare,), once))), transitions(once))

    def test_a_restricted_subject_cannot_be_observed(self):
        self.assertEqual(transitions(new(lambda a: Send(a, a))), ())
        self.assertEqual(transitions(new(lambda a: receive(a, lambda _: Stop()))), ())
        self.assertEqual(transitions(Stop()), ())
        # A synchronisation on the private subject is still possible.
        exchange = new(lambda a: Parallel(Send(a, a), receive(a, lambda x: Send(x, x))))
        move, = transitions(exchange)
        self.assertEqual(move.open()[1], (Silent(), new(lambda a: Parallel(Stop(), Send(a, a)))))

    def test_par_freshens_a_private_name_before_crossing_a_sibling(self):
        a, x = Name(), Name()
        sibling = Send(x, a)
        sender = New(Nom((x,), Send(a, x, Send(x, a))))
        first, second = transitions(Parallel(sender, sibling))
        y, (action, target) = first.open()
        self.assertEqual(action, Output(a, y))
        self.assertEqual(target, Parallel(Send(y, a), sibling))
        self.assertEqual(second.open()[1], (Output(x, a), Parallel(sender, Stop())))

    def test_close_restricts_both_continuations_in_either_direction(self):
        a, b = Name(), Name()
        sender = new(lambda k: Send(a, k, Send(k, b)))
        receiver = receive(a, lambda x: Send(b, x))
        for reverse in (False, True):
            def join(p, q):
                return Parallel(q, p) if reverse else Parallel(p, q)

            system = join(sender, receiver)
            actions = [m.open()[1] for m in transitions(system)]
            self.assertEqual(len(actions), 3)
            self.assertCountEqual([type(label) for label, _ in actions], [Input, Output, Silent])
            private = new(lambda k: join(Send(k, b), Send(b, k)))
            self.assertIn((Silent(), private), actions)

    def test_listener_index_preserves_order_and_skips_other_sorts(self):
        channel, left, right = Name(), Name(), Name()
        a, b = Name(), Name()
        first = receive(channel, lambda x: Send(left, x))
        other = receive(channel, lambda _: Stop(), sort="port")
        second = receive(channel, lambda x: Send(right, x))
        listeners = Parallel(first, Parallel(other, second))
        sends = Parallel(Send(channel, a), Send(channel, b))
        silent = []
        for move in transitions(Parallel(sends, listeners)):
            action, target = move.open()[1]
            if isinstance(action, Silent):
                silent.append(target)
        expected = []
        for value, remaining in ((a, Parallel(Stop(), Send(channel, b))),
                                 (b, Parallel(Send(channel, a), Stop()))):
            left_wins = Parallel(Send(left, value), Parallel(other, second))
            right_wins = Parallel(first, Parallel(other, Send(right, value)))
            expected.extend((Parallel(remaining, left_wins), Parallel(remaining, right_wins)))
        self.assertEqual(silent, expected)

    def test_early_input_avoids_capture_and_does_not_filter_internal_messages(self):
        a, x, y, b = Name(), Name(), Name(), Name()
        # Reuse y as a private name in the receiver and as the offered message.
        waiting = Receive(a, Abs(x, New(Nom((y,), Send(x, y)))))
        move, = early_transitions(waiting, y)
        self.assertEqual(move.open()[1], (Input(a, y), new(lambda k: Send(y, k))))
        offers = early_transitions(Parallel(waiting, Send(a, b)), y)
        self.assertIn((Silent(), Parallel(new(lambda k: Send(b, k)), Stop())),
                      [r.open()[1] for r in offers])

    def test_input_binding_does_not_extend_to_its_channel(self):
        x, y = Name(), Name()
        receiver = Receive(x, Abs(x, Send(x, x)))
        move, = transitions(receiver)
        self.assertEqual(move.instantiate(y), (Input(x, y), Send(y, y)))
        self.assertEqual(move.instantiate(x), (Input(x, x), Send(x, x)))

    def test_merging_can_enable_a_new_communication(self):
        a, b = Name(), Name()
        process = Parallel(Send(a, b), receive(b, lambda _: Stop()))
        self.assertEqual(len(transitions(process)), 2)
        merged = substitute(process, b, a)
        self.assertEqual(len(transitions(merged)), 3)
        self.assertEqual(steps(merged), (Stop(),))

    def test_only_the_input_sort_filters_concrete_inputs(self):
        a = Name()
        port = Name(sort="port")
        receiver = receive(a, lambda x: Send(a, x), sort="port")
        self.assertEqual(early_transitions(receiver, a), ())
        action, = early_transitions(receiver, port)
        self.assertEqual(action.open()[1], (Input(a, port), Send(a, port)))
        system = Parallel(receiver, Send(a, port))
        free, silent = early_transitions(system, a)
        self.assertEqual(free.open()[1][0], Output(a, port))
        self.assertEqual(silent.open()[1], (Silent(), Parallel(Send(a, port), Stop())))

    def test_invalid_inputs(self):
        for call in (lambda: transitions(None), lambda: early_transitions(Stop(), "x"),
                     lambda: Input(None, Name()), lambda: Output(Name(), 42),
                     lambda: bisimilar(None, None)):
            self.assertRaises(TypeError, call)
        self.assertRaisesRegex(ValueError, "early.*late", bisimilar, Stop(), Stop(), mode="weak")


class Bisimulation(unittest.TestCase):
    def check_both(self, p, q, expected):
        for mode in ("early", "late"):
            with self.subTest(mode=mode):
                self.assertEqual(bisimilar(p, q, mode=mode), expected)
                self.assertEqual(bisimilar(q, p, mode=mode), expected)

    def test_subclasses_preserve_the_inherited_action(self):
        class End(Stop):
            pass

        class Pause(Tau):
            pass

        class Ping(Send):
            pass

        class Echo(Receive):
            pass

        a, b = Name(), Name()
        echo = Abs(b, Send(a, b))
        for derived, plain in ((End(), Stop()), (Pause(), Tau()),
                               (Ping(a, b), Send(a, b)), (Echo(a, echo), Receive(a, echo))):
            with self.subTest(process=type(derived).__name__):
                self.assertEqual(transitions(derived), transitions(plain))
                # The two comparisons with the idle neighbour used to pass
                # while the direct comparison failed, violating transitivity.
                idle = Parallel(plain, Stop())
                self.check_both(derived, idle, True)
                self.check_both(plain, idle, True)
                self.check_both(derived, plain, True)

    def test_inheriting_stop_cannot_hide_an_action(self):
        class Ping(Send, Stop):
            pass

        a, b = Name(), Name()
        ping, plain = Ping(a, b), Send(a, b)
        self.assertEqual(transitions(ping), transitions(plain))
        self.check_both(Parallel(ping, Stop()), plain, True)
        self.check_both(Parallel(Stop(), ping), Stop(), False)
        self.check_both(Parallel(ping, Tau()), Tau(), False)

    def test_a_metaclass_cannot_turn_input_into_a_deterministic_prefix(self):
        class Equal(type):
            def __eq__(cls, other):
                return True

        class Listen(Receive, metaclass=Equal):
            pass

        a, x = Name(), Name()
        echo = Listen(a, Abs(x, Send(a, x)))
        self.check_both(echo, Listen(a, Abs(x, Send(a, x))), True)
        self.check_both(echo, Listen(a, Abs(x, Send(x, x))), False)

    def test_parallel_comparison_respects_messages_ignored_by_python_equality(self):
        class ByChannel(Send):
            def __eq__(self, other):
                return isinstance(other, ByChannel) and self.channel is other.channel

        a, b = Name(), Name()
        left = Parallel(ByChannel(a, b), Tau())
        right = Parallel(ByChannel(a, a), Tau())
        self.assertEqual(left, right)
        self.check_both(left, right, False)
        self.check_both(left, Parallel(Send(a, b), Tau()), True)

    def test_input_resolves_its_channel_before_shadowing_the_same_token(self):
        a, x = Name(), Name()
        reused = Receive(a, Abs(x, Receive(x, Abs(x, Send(x, x)))))
        distinct = receive(a, lambda outer: receive(outer, lambda inner: Send(inner, inner)))
        wrong = receive(a, lambda outer: receive(outer, lambda inner: Send(inner, outer)))
        self.check_both(reused, distinct, True)
        self.check_both(reused, wrong, False)
        # The input cannot make an otherwise private channel available.
        hidden = New(Nom((x,), Receive(x, Abs(x, Send(a, x)))))
        self.check_both(hidden, Stop(), True)

    def test_long_sequence_of_exports_and_reuses(self):
        channel = Name()
        names = tuple(Name() for _ in range(1100))
        grouped = layered = Stop()
        for x in reversed(names):
            grouped = Send(channel, x, Send(x, channel, grouped))
            layered = New(Nom((x,), Send(channel, x, Send(x, channel, layered))))
        self.check_both(New(Nom(names, grouped)), layered, True)
        self.check_both(New(Nom(names[:-1], grouped)), layered, False)

    def test_observer_remembers_the_first_extruded_channel(self):
        a = Name()
        shared = new(lambda r: Send(a, r, Send(a, r)))
        separate = new(lambda r: Send(a, r, new(lambda s: Send(a, s))))
        self.assertEqual(steps(shared), steps(separate))
        self.assertEqual(support(shared), support(separate))
        self.check_both(shared, separate, False)
        self.check_both(shared, new(lambda r: Send(a, r, Parallel(Stop(), Send(a, r)))), True)
        # Either sender can reveal the name. Its sibling must then reuse it.
        parallel = new(lambda r: Parallel(Send(a, r), Send(a, r)))
        self.check_both(parallel, shared, True)
        self.check_both(parallel, separate, False)

    def test_tau_is_observable_in_strong_bisimulation(self):
        handshake = new(lambda k: Parallel(Send(k, k), receive(k, lambda _: Stop())))
        self.check_both(handshake, Tau(), True)
        self.check_both(handshake, Stop(), False)
        self.check_both(Tau(Tau()), Tau(), False)

    def test_idle_neighbours_preserve_silent_steps_and_exported_names(self):
        a = Name()
        simple = new(lambda k: Send(a, k, Tau(Tau(Send(k, a)))))
        # A shared concurrent continuation needs no transition search just
        # because one copy has idle neighbours. Keep the actual moves intact.
        shared = Parallel(Send(a, a), Tau())
        extra = Parallel(Stop(), Parallel(shared, Stop()))
        with patch("nominal_sets.pi_fm._moves", side_effect=AssertionError("redundant search")):
            self.check_both(shared, extra, True)
        self.assertEqual(len(transitions(extra)), len(transitions(shared)))
        wrapped = new(lambda k: Send(a, k, Parallel(
            Stop(), Tau(Tau(Parallel(Send(k, a), Stop()))))))
        self.check_both(wrapped, simple, True)
        self.check_both(wrapped, new(lambda k: Send(a, k, Tau(Send(k, a)))), False)
        self.check_both(wrapped, new(lambda k: Send(a, k, Tau(Tau(Send(a, a))))), False)

    def test_common_silent_chain_still_compares_the_observable_tail(self):
        a, b = Name(), Name()
        left, right, equivalent = Send(a, a), Send(a, b), Parallel(Stop(), Send(a, a))
        for _ in range(1200):
            left, right, equivalent = Tau(left), Tau(right), Tau(equivalent)
        self.check_both(left, right, False)
        self.check_both(left, equivalent, True)

    def test_derivation_multiplicity_does_not_change_bisimilarity(self):
        a, b = Name(), Name()
        send = Send(a, b)
        self.check_both(Parallel(send, send), Send(a, b, send), True)
        recv = receive(a, lambda _: Stop())
        self.check_both(Parallel(recv, recv), receive(a, lambda _: recv), True)

    def test_input_replies_may_need_reordering(self):
        a, b = Name(), Name()
        first = receive(a, lambda x: Send(b, x))
        second = receive(a, lambda x: Send(x, b))
        self.check_both(Parallel(first, second), Parallel(second, first), True)
        self.check_both(Parallel(first, second), Parallel(first, first), False)
        self.check_both(first, receive(a, lambda _: Send(b, b)), False)

    def test_comparison_keeps_free_channels_and_sorts_distinct(self):
        a, b = Name("a"), Name("a")
        self.check_both(Send(a, b), Send(b, a), False)
        self.check_both(Send(a, b), new(lambda r: Send(a, r)), False)
        self.check_both(new(lambda r: Send(a, r)), new(lambda r: Send(a, r), sort="port"), False)
        self.check_both(receive(a, lambda _: Stop()), receive(a, lambda _: Stop(), sort="port"), False)
        self.check_both(Send(a, b), receive(a, lambda _: Stop()), False)
