"""Deterministic automata reading an infinite alphabet of names.

Imagine reading a stream of session IDs. A machine can remember an ID
and recognise it later. Rules depend on which IDs are equal, so a finite
table can handle arbitrarily many different IDs. The one rule below
accepts any single letter of its sort. There is no rule for a second.

>>> initial, final = State("start"), State("done")
>>> machine = Automaton(initial, [(initial, Name(), final)], accepting=[final])
>>> machine.accepts([Name("a")]), machine.accepts([Name("a"), Name("b")])
(True, False)

See examples/automata.py for two recognisers that remember earlier inputs.

The three-letter lesson uses Bojańczyk, Klin and Lasota,
Automata theory in nominal sets, Example 3.2.
https://doi.org/10.2168/LMCS-10(3:4)2014
https://www.cs.ox.ac.uk/people/bartek.klin/papers/lmcs14.pdf#page=8

For reachability and emptiness see Bojańczyk and Toruńczyk,
Imperative Programming in Sets with Atoms, Examples 5 and 6.
https://doi.org/10.4230/LIPIcs.FSTTCS.2012.4
https://drops.dagstuhl.de/storage/00lipics/lipics-vol018-fsttcs2012/LIPIcs.FSTTCS.2012.4/LIPIcs.FSTTCS.2012.4.pdf#page=10

Follow the search in ../../docs/AUTOMATA.md
https://github.com/bellissimogiorno/nominal-sets/blob/main/docs/AUTOMATA.md
"""
from __future__ import annotations

from collections import deque
from collections.abc import Iterable
from dataclasses import dataclass

from nominal_sets import Name, OrbitMap, orbit_key
from nominal_sets._core import _AMBIGUOUS_INPUTS, _require_name, _require_sort

__all__ = ["State", "Automaton"]


@dataclass(frozen=True, slots=True)
class State:
    """A control label and a tuple of remembered letters. Repeats are allowed."""

    control: str
    registers: tuple[Name, ...] = ()

    def __post_init__(self) -> None:
        if type(self.control) is not str or type(self.registers) is not tuple:
            raise TypeError("State expects a string control label and a tuple of names")
        for name in self.registers:
            if not isinstance(name, Name):
                raise TypeError("each register must hold a Name")


class Automaton:
    """Read names of one sort using a finite table of transition patterns.

    A rule (before, letter, after) applies under every uniform renaming.
    The next state can retain registers and store the input. Each of its
    names must come from the old state or the letter. A missing rule leads
    to a permanent rejecting state, represented by None.

    Supply an initial state with empty registers and one representative
    per accepting orbit. For example State("pair", (a, a)) marks all equal
    pairs as accepting, leaving distinct pairs unaffected.
    """

    def __init__(self, initial: State, rules: Iterable[tuple[State, Name, State]],
                 accepting: Iterable[State], *, sort: str = "default") -> None:
        _require_sort(sort)
        self._sort = sort

        def check(state: State) -> State:
            if type(state) is not State:
                raise TypeError("expected an automaton State")
            for name in state.registers:
                self._check_letter(name)
            return state

        self._initial = check(initial)
        if initial.registers:
            raise ValueError("the initial state must have empty registers")
        self._accepting = {orbit_key(check(q)) for q in accepting}
        self._rules: OrbitMap[tuple[State, Name], State | None] = OrbitMap(default=None)
        for count, (before, letter, after) in enumerate(rules, 1):
            self._check_letter(letter)
            # OrbitMap checks the result's support. Each target is a State,
            # never the default None, so every new orbit adds exactly one rule.
            self._rules[check(before), letter] = check(after)
            if len(self._rules) != count:
                raise ValueError("duplicate transition pattern under renaming")

    def _check_letter(self, letter: Name) -> None:
        if _require_name(letter).sort != self._sort:
            raise ValueError(f"expected a letter of sort {self._sort!r}")

    def run(self, word: Iterable[Name]) -> State | None:
        """Read a finite word once, returning the final state or None for a missing rule."""
        if isinstance(word, _AMBIGUOUS_INPUTS):
            raise TypeError("Give the names in order, using a list, tuple or iterator")
        state: State | None = self._initial
        for letter in word:
            self._check_letter(letter)
            if state is not None:
                state = self._rules[state, letter]
        return state

    def accepts(self, word: Iterable[Name]) -> bool:
        """Whether the final state belongs to an accepting orbit."""
        return orbit_key(self.run(word)) in self._accepting

    def shortest_word(self) -> tuple[Name, ...] | None:
        """Return a shortest accepted word, () for the empty word or None for no word."""
        return self._search(None) if self._accepting else None

    def distinguish(self, other: Automaton) -> tuple[Name, ...] | None:
        """Find a shortest word accepted by exactly one machine, or None for equivalence."""
        if not isinstance(other, Automaton):
            raise TypeError("expected another Automaton")
        if self._sort != other._sort:
            raise ValueError("both machines must use the same alphabet sort")
        return self._search(other)

    def _search(self, other: Automaton | None) -> tuple[Name, ...] | None:
        """Explore one representative per reachable orbit, in order of distance."""
        queue = deque()
        seen = set()

        def enqueue(left, right, path):
            # For one machine the orbit key also decides acceptance. For
            # two we need a joint key to preserve sharing between registers.
            key = orbit_key(left if other is None else (left, right))
            if key not in seen:
                seen.add(key)
                queue.append((left, right, key, path))

        enqueue(self._initial, other._initial if other is not None else None, None)
        while queue:
            left, right, key, path = queue.popleft()
            accepts_left = (key if other is None else orbit_key(left)) in self._accepting
            accepts_right = other is not None and orbit_key(right) in other._accepting
            if accepts_left != accepts_right:
                word = []
                while path is not None:
                    path, letter = path
                    word.append(letter)
                return tuple(reversed(word))

            # An input equals one remembered letter or is fresh for both
            # states. Any two such fresh choices are related by a swap
            # fixing the current pair, so they lead to the same orbit.
            letters = dict.fromkeys(n for q in (left, right) if q is not None for n in q.registers)
            letters[Name(sort=self._sort)] = None
            for letter in letters:
                # Every extension can point back to the same prefix.
                next_left = None if left is None else self._rules[left, letter]
                next_right = None if other is None or right is None else other._rules[right, letter]
                # A joint rejection persists for every continuation.
                if next_left is not None or next_right is not None:
                    enqueue(next_left, next_right, (path, letter))
        return None
