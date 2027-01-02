"""Check how processes exchange messages and keep channels private.

Find test commands and coverage in ../../../docs/PROPERTIES.md
https://github.com/bellissimogiorno/nominal-sets/blob/main/docs/PROPERTIES.md

Trace a private reply in ../../../docs/PI.md
https://github.com/bellissimogiorno/nominal-sets/blob/main/docs/PI.md
"""

if __name__ == "__main__":
    from pathlib import Path
    from runpy import run_module, run_path

    runner = (run_module(f"{__package__}.__main__") if __package__
              else run_path(str(Path(__file__).resolve().with_name("__main__.py"))))
    raise SystemExit(runner["run_file"](__file__, __doc__))

from itertools import permutations
from unittest import TestCase

from hypothesis import example, given, settings, strategies as st

from nominal_sets import Abs, Name, Nom, support, swap
from nominal_sets.pi import New, Parallel, Receive, Send, Stop, Tau, outcomes, receive, steps

from .strategies import atom_pool

_pool = atom_pool(4)
_atom = st.sampled_from(_pool)


def processes(atom=_atom):
    """Draw finite process trees with collisions between binders and free names."""
    return st.recursive(
        st.just(Stop()) | st.builds(Send, atom, atom),
        lambda p: st.one_of(
            st.builds(Tau, p),
            st.builds(Send, atom, atom, p),
            st.builds(lambda c, x, body: Receive(c, Abs(x, body)), atom, atom, p),
            st.builds(Parallel, p, p),
            st.builds(lambda a, body: New(Nom((a,), body)), atom, p),
        ),
        max_leaves=5,
    )


def _parallel(parts):
    if not parts:
        return Stop()
    result = parts[-1]
    for part in reversed(parts[:-1]):
        result = Parallel(part, result)
    return result


def _prefixes(p):
    """Count all prefixes, even inside guarded continuations."""
    pending = [p]
    count = 0
    while pending:
        node = pending.pop()
        if isinstance(node, Parallel):
            pending.extend((node.left, node.right))
        elif isinstance(node, New):
            pending.append(node.scope._body)
        elif not isinstance(node, Stop):
            count += 1
            pending.append(node.binding._body if isinstance(node, Receive) else node.then)
    return count


def _private_layers(process, local, depth):
    """Wrap the sender in repeated restrictions, each with an idle neighbour."""
    for _ in range(depth):
        process = New(Nom((local,), Parallel(Stop(), process)))
    return process


class CommunicationLaws(TestCase):
    @given(st.lists(st.tuples(_atom, st.booleans(), st.booleans()), max_size=8))
    def test_enabled_pairs(self, rows):
        """Count all compatible pairs independently of traversal and branch order."""
        parts = []
        for channel, sending, special in rows:
            sort = "special" if special else "default"
            if sending:
                parts.append(Send(channel, Name(sort=sort)))
            else:
                parts.append(receive(channel, lambda _: Stop(), sort=sort))
        expected = sum(
            a == b and s == t
            for a, output, s in rows if output
            for b, other_output, t in rows if not other_output
        )
        self.assertEqual(len(steps(_parallel(parts))), expected)

    @given(st.lists(_atom, min_size=1, max_size=3))
    @example([_pool[0], _pool[1], _pool[0]])
    def test_races_deliver_each_message_exactly_once(self, values):
        """Every assignment of messages to waiting clients is reachable."""
        request = Name()
        reports = atom_pool(len(values))
        senders = [Send(request, v) for v in values]
        clients = [receive(request, lambda x: Send(report, x)) for report in reports]
        results = list(outcomes(_parallel(senders + clients)))
        # The clients keep their positions. Different schedules that deliver
        # the same values produce one terminal state, even for equal messages.
        expected = [
            _parallel([Send(c, v) for c, v in zip(reports, assignment)])
            for assignment in set(permutations(values))
        ]
        self.assertCountEqual(results, expected)

    @given(_atom, _atom, _atom, processes(), processes())
    def test_step_commutes_with_renaming(self, channel, message, x, left, right):
        """A guaranteed rendezvous consumes two prefixes and introduces no free name."""
        system = Parallel(Send(channel, message, left), Receive(channel, Abs(x, right)))
        result, = steps(system)
        self.assertEqual(_prefixes(result), _prefixes(system) - 2)
        self.assertLessEqual(support(result), support(system))
        a, b = _pool[:2]
        self.assertEqual(steps(swap(system, a, b)), (swap(result, a, b),))


class ScopeLaws(TestCase):
    @settings(deadline=None)
    @given(_atom, _atom, st.integers(1, 16))
    @example(_pool[0], _pool[0], 1200)
    def test_nested_private_delivery(self, local, report, depth):
        """Only the innermost restriction owns the message sent to a sibling."""
        request, fresh = Name(), Name()
        sender = _private_layers(Send(request, local), local, depth)
        # The report channel stays free even if written with the very
        # token the sender used privately at every level.
        client = receive(request, lambda x: Send(report, x))
        result, = steps(Parallel(sender, client))
        self.assertEqual(result, New(Nom((fresh,), Send(report, fresh))))
        self.assertEqual(support(result), {report})

    @given(_atom, _atom)
    @example(_pool[0], _pool[0])
    def test_private_reply(self, local, reply):
        """A server can answer on the private address without capturing its payload."""
        request, report = Name(), Name()
        wait = receive(local, lambda x: Send(report, x))
        client = New(Nom((local,), Send(request, local, wait)))
        server = receive(request, lambda r: Send(r, reply))
        state, = steps(Parallel(client, server))
        self.assertEqual(support(state), {report, reply})
        self.assertEqual(steps(state), (Send(report, reply),))

    @given(st.lists(st.tuples(_atom, st.booleans(), st.booleans()), max_size=8))
    @example([(_pool[0], True, True), (_pool[0], False, True)])
    def test_sibling_scopes_are_independent(self, rows):
        """No private offer can meet a receiver outside its individual scope."""
        parts = []
        public = []
        for channel, sending, private in rows:
            part = Send(channel, channel) if sending else receive(channel, lambda _: Stop())
            if private:
                part = New(Nom((channel,), part))
            else:
                public.append((channel, sending))
            parts.append(part)
        expected = sum(public.count((c, True)) * public.count((c, False)) for c in _pool)
        self.assertEqual(len(steps(_parallel(parts))), expected)
