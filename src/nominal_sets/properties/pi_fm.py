"""Check when two processes can match each other's messages and silent steps.

See Murdoch J. Gabbay, The π-Calculus in FM (2003), §§3.2–3.3.
https://doi.org/10.1007/978-94-017-0253-9_10

Find test commands and coverage in ../../../docs/PROPERTIES.md
https://github.com/bellissimogiorno/nominal-sets/blob/main/docs/PROPERTIES.md

Follow the transition rules in ../../../docs/PI_FM.md
https://github.com/bellissimogiorno/nominal-sets/blob/main/docs/PI_FM.md
"""
from __future__ import annotations

if __name__ == "__main__":
    if __package__:
        from .__main__ import run_file
    else:
        from pathlib import Path
        from runpy import run_path
        run_file = run_path(str(Path(__file__).resolve().with_name("__main__.py")))["run_file"]
    raise SystemExit(run_file(__file__, __doc__))

from unittest import TestCase

from hypothesis import example, given, settings, strategies as st

from nominal_sets import Abs, Name, Nom, pi, substitute, support, swap
from nominal_sets.pi import New, Parallel, Receive, Send, Stop, Tau, new, receive
from nominal_sets.pi_fm import (
    Input, Output, Silent, bisimilar, early_transitions, transitions,
)

from .pi import processes
from .strategies import atom_pool

# Share names with the process generator so substitutions can hit free
# occurrences and collide with binders in the generated continuations.
_pool = atom_pool(4)
_atom = st.sampled_from(_pool)
_process = processes(_atom)
_mode = st.sampled_from(("early", "late"))


class _Ping(Send):
    """Send with an application-specific class name."""


class TransitionLaws(TestCase):
    @given(_atom, _atom, _process)
    def test_open(self, channel, local, body):
        """Open binds an exported payload across the label and the target."""
        sender = New(Nom((local,), Send(channel, local, body)))
        # A restricted channel cannot be used to advertise itself.
        expected = () if channel == local else (Abs(local, (Output(channel, local), body)),)
        self.assertEqual(transitions(sender), expected)
        redundant = New(Nom((Name(), local), Send(channel, local, body)))
        self.assertEqual(transitions(redundant), expected)

    @given(_atom, _atom, _atom, _process)
    def test_early_and_late_input(self, channel, x, message, body):
        """Late input delays exactly the substitution performed by early input."""
        receiver = Receive(channel, Abs(x, body))
        late, = transitions(receiver)
        early, = early_transitions(receiver, message)
        expected = Input(channel, message), substitute(body, x, message)
        self.assertEqual(late.instantiate(message), expected)
        self.assertEqual(early, Abs(Name(), expected))

    @given(_process, _atom, _atom)
    @example(Parallel(Send(_pool[0], _pool[1]), receive(_pool[1], lambda x: Send(x, x))),
             _pool[0], _pool[1])
    def test_transport(self, process, a, b):
        """Lemmas 28 and 29. Merging preserves moves, swapping reflects them too."""
        moves = transitions(process)
        self.assertLessEqual(support(moves), support(process))
        self.assertCountEqual(transitions(swap(process, a, b)), swap(moves, a, b))
        # Identifying two channels can enable additional communications.
        merged = transitions(substitute(process, a, b))
        for move in substitute(moves, a, b):
            self.assertIn(move, merged)

    @given(_atom, _atom, _atom, st.booleans(), _process, _process)
    def test_internal_steps(self, channel, message, x, private, left, right):
        """The unlabelled evaluator independently predicts Com, Close and τ."""
        sender = Send(channel, message, left)
        if private:
            sender = New(Nom((message,), sender))
        receiver = Receive(channel, Abs(x, right))
        system = Parallel(sender, Parallel(receiver, Tau()))
        # pi.steps flattens active restrictions and removes stopped parts.
        # Give each labelled target the same shape before comparing it.
        targets = []
        for move in transitions(system):
            _, (action, target) = move.open()
            if isinstance(action, Silent):
                targets.append(pi._pack(*pi._expose([], [target])))
        self.assertCountEqual(targets, pi.steps(system))


class BisimulationLaws(TestCase):
    @given(_atom, _atom, _atom, _process, _mode)
    def test_output_subclass_with_idle_neighbour(self, channel, message, other, tail, mode):
        """A Python subclass and an idle neighbour both preserve the visible output."""
        derived = _Ping(channel, message, tail)
        plain = Send(channel, message, tail)
        idle = Parallel(Stop(), plain)
        self.assertTrue(bisimilar(derived, idle, mode=mode))
        self.assertTrue(bisimilar(idle, plain, mode=mode))
        self.assertTrue(bisimilar(derived, plain, mode=mode))
        changed = Send(channel, other, tail)
        self.assertEqual(bisimilar(derived, changed, mode=mode), message == other)

    @settings(deadline=None)
    @given(_atom, _atom, st.integers(1, 12), _mode)
    @example(_pool[0], _pool[1], 1200, "late")
    @example(_pool[0], _pool[0], 1200, "early")
    def test_shadowed_private_output(self, channel, local, depth, mode):
        """Redundant restrictions and stopped siblings preserve an offer or a block."""
        send = Send(channel, local, Send(local, local))
        system = send
        for _ in range(depth):
            system = New(Nom((local,), Parallel(Stop(), system)))
        if channel == local:
            self.assertEqual(transitions(system), ())
            self.assertTrue(bisimilar(system, Stop(), mode=mode))
        else:
            self.assertTrue(bisimilar(system, New(Nom((local,), send)), mode=mode))
            move, = transitions(system)
            x, (action, target) = move.open()
            self.assertEqual(action, Output(channel, x))
            # Par retains each inactive sibling in the labelled target.
            for _ in range(depth):
                self.assertEqual(target.left, Stop())
                target = target.right
            self.assertEqual(target, Send(x, x))

    @given(st.integers(1, 30), st.booleans(), _mode)
    @example(1500, True, "early")
    @example(1500, False, "late")
    def test_last_input_shadows_the_others(self, depth, echo, mode):
        """An echo and a constant reply differ for a fresh final input."""
        channel, x, y = Name(), Name(), Name()
        left = Send(channel, x)
        right = Send(channel, y if echo else x)
        for _ in range(depth):
            left = Receive(channel, Abs(x, left))
            right = Receive(channel, Abs(y, right))
        self.assertEqual(bisimilar(left, right, mode=mode), echo)

    @given(st.integers(0, 1500), st.integers(0, 1500), _mode)
    @example(1200, 1, "late")
    @example(0, 1200, "early")
    @example(1300, 1300, "early")
    def test_silent_prefix_counts(self, n, m, mode):
        """A silent step cannot be matched by stopping, sending or receiving."""
        def prefix(count, tail):
            for _ in range(count):
                tail = Tau(tail)
            return tail

        channel, message = _pool[:2]
        for tail in (Stop(), Send(channel, message), receive(channel, lambda _: Stop())):
            self.assertEqual(bisimilar(prefix(n, tail), prefix(m, tail), mode=mode), n == m)

    @given(st.lists(st.tuples(st.integers(0, 5), st.integers(0, 5)), max_size=6), _mode)
    @example([(2, 3), (2, 4)], "late")
    @example([(2, 4), (0, 0), (3, 2), (2, 4)], "early")
    @example([(2, 3), (0, 4)], "late")
    @example([(0, 1)], "early")
    def test_observable_repetitions(self, pairs, mode):
        """Public outputs must match literally and private repetitions must agree."""
        channel = Name()
        public = atom_pool(2)

        def sender(column):
            private = atom_pool(4)
            letters = public + private
            process = Stop()
            for pair in reversed(pairs):
                process = Send(channel, letters[pair[column]], process)
            # Group restrictions on one side, nest them on the other.
            # Even equal words then need a behavioural comparison.
            if column == 0:
                return New(Nom(private, process))
            for letter in private:
                process = New(Nom((letter,), process))
            return process

        # Positions 0 and 1 of the alphabet are shared by both senders.
        known = all(a == b for a, b in pairs if min(a, b) < len(public))
        pattern = all((a == x) == (b == y) for a, b in pairs for x, y in pairs)
        self.assertEqual(bisimilar(sender(0), sender(1), mode=mode), known and pattern)

    @given(_atom, _atom, _atom, _mode)
    def test_scope_extension(self, out, incoming, report, mode):
        """Moving a fresh restriction preserves behaviour in both modes."""
        # Definition 32 gives the scope law. Theorem 33 implies the early
        # case. The same example also exercises our late comparison.
        observer = receive(incoming, lambda x: Send(report, x))
        narrow = Parallel(observer, new(lambda r: Send(out, r)))
        wide = new(lambda r: Parallel(observer, Send(out, r)))
        self.assertTrue(bisimilar(narrow, wide, mode=mode))

    @given(_atom, _atom, _atom, _mode)
    def test_private_delivery(self, report, sent, expected, mode):
        """A private rendezvous behaves like one τ followed by its visible report."""
        system = new(lambda c: Parallel(
            Send(c, sent), receive(c, lambda x: Send(report, x)),
        ))
        specification = Tau(Send(report, expected))
        self.assertEqual(bisimilar(system, specification, mode=mode), sent == expected)
        self.assertEqual(bisimilar(specification, system, mode=mode), sent == expected)
