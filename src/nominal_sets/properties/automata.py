"""Compare a machine that remembers one name with a small model of its inputs.

Each generated one-register machine has a start state and two control
labels, 0 and 1. It can keep its register, overwrite it with the current
letter or reject forever.
Two such machines can remember at most two distinct letters between them.
An ordinary three-letter alphabet therefore suffices for the model.

Find test commands and coverage in ../../../docs/PROPERTIES.md
https://github.com/bellissimogiorno/nominal-sets/blob/main/docs/PROPERTIES.md

Follow the search in ../../../docs/AUTOMATA.md
https://github.com/bellissimogiorno/nominal-sets/blob/main/docs/AUTOMATA.md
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

from collections import deque
from unittest import TestCase

from hypothesis import example, given, strategies as st

from .. import Name, swap
from ..automata import Automaton, State
from .strategies import atom_pool

_pool = atom_pool(5)
_words = st.lists(st.sampled_from(_pool), max_size=12)


def specifications():
    """Draw accepting labels and four instructions, one per label and equality result."""
    accepting = st.sets(st.sampled_from(("start", "0", "1")))
    target = st.none() | st.tuples(st.sampled_from(("0", "1")), st.booleans())
    return st.tuples(accepting, st.lists(target, min_size=4, max_size=4))


def _compile(spec):
    accepting, actions = spec
    a, b = Name(), Name()
    start = State("start")
    rules = [(start, a, State("0", (a,)))]
    for i, action in enumerate(actions):
        if action is None:
            continue
        before = State(str(i // 2), (a,))
        letter = (a, b)[i % 2]
        label, overwrite = action
        rules.append((before, letter, State(label, (letter if overwrite else a,))))
    finals = [start if label == "start" else State(label, (a,)) for label in accepting]
    return Automaton(start, rules, finals)


def _move(spec, state, letter):
    """Interpret one instruction directly, with no nominal operations."""
    label, register = state
    if label is None or spec is None:
        return None, None
    if label == "start":
        return "0", letter
    offset = 0 if label == "0" else 2
    action = spec[1][offset + (letter != register)]
    if action is None:
        return None, None
    target, overwrite = action
    return target, letter if overwrite else register


def _distance(first, second=None):
    """Shortest distinguishing distance by explicit search on three integers."""
    start = ("start", None)
    queue = deque([(start, start, 0)])
    seen = {(start, start)}
    while queue:
        left, right, distance = queue.popleft()
        if (left[0] in first[0]) != (second is not None and right[0] in second[0]):
            return distance
        for letter in range(3):
            pair = _move(first, left, letter), _move(second, right, letter)
            if pair not in seen:
                seen.add(pair)
                queue.append((*pair, distance + 1))
    return None


class AutomataLaws(TestCase):
    @given(st.sets(st.booleans()), _words)
    @example({True}, [_pool[0], _pool[0]])
    @example({False}, [_pool[0], _pool[1]])
    def test_acceptance_orbits(self, accepting, word):
        """Any subset of the equal and unequal pairs defines a two-letter language."""
        a, b = Name(), Name()
        start, one = State("start"), State("one", (a,))
        pairs = {True: State("pair", (a, a)), False: State("pair", (a, b))}
        machine = Automaton(start, [
            (start, a, one),
            (one, a, pairs[True]),
            (one, b, pairs[False]),
        ], [pairs[k] for k in accepting])
        expected = len(word) == 2 and (word[0] == word[1]) in accepting
        self.assertEqual(machine.accepts(iter(word)), expected)

    @given(specifications(), _words)
    def test_register_contents(self, spec, word):
        """An instruction interpreter agrees on the control label and stored identity."""
        machine = _compile(spec)
        label, register = "start", None
        for letter in word:
            label, register = _move(spec, (label, register), letter)
        expected = None
        if label is not None:
            expected = State(label, () if register is None else (register,))
        self.assertEqual(machine.run(word), expected)
        self.assertEqual(machine.accepts(word), label in spec[0])

    @given(specifications(), _words)
    def test_renaming(self, spec, word):
        """Permuting inputs permutes the final register without changing acceptance."""
        machine = _compile(spec)
        a, b = word[0] if word else _pool[0], Name()
        renamed = swap(word, a, b)
        self.assertEqual(machine.run(renamed), swap(machine.run(word), a, b))
        self.assertEqual(machine.accepts(renamed), machine.accepts(word))

    @given(specifications())
    def test_shortest_accepted_word(self, spec):
        """A returned witness must work when replayed and have minimum length."""
        machine = _compile(spec)
        word = machine.shortest_word()
        self.assertEqual(None if word is None else len(word), _distance(spec))
        if word is not None:
            self.assertTrue(machine.accepts(word))

    @given(_words)
    @example([_pool[i] for i in (0, 1, 2, 0, 2, 1)])
    def test_pattern_witness(self, word):
        """Reconstructing a path preserves every repeated register, even far apart."""
        # Store the whole prefix. This machine accepts exactly the chosen
        # word and its renamings, so compare indices of first occurrences.
        states = [State("prefix", tuple(word[:i])) for i in range(len(word) + 1)]
        machine = Automaton(states[0], zip(states, word, states[1:]), [states[-1]])
        witness = machine.shortest_word()
        self.assertIsNotNone(witness)
        self.assertEqual([witness.index(x) for x in witness], [word.index(x) for x in word])
        self.assertTrue(machine.accepts(witness))

    @given(specifications(), specifications())
    def test_equivalence(self, first, second):
        """Product search agrees with concrete reachability, including equivalent machines."""
        a, b = _compile(first), _compile(second)
        word = a.distinguish(b)
        self.assertEqual(None if word is None else len(word), _distance(first, second))
        if word is not None:
            self.assertNotEqual(a.accepts(word), b.accepts(word))
