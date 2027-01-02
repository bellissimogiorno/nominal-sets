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
            if type(name) is not Name:
                raise TypeError("each register must hold a Name")


def _key(state: State | None, slots: dict[Name, int], *letters: Name) -> tuple:
    """Number distinct names in order of first use, as in orbit_key.

    All registers and letters have the same sort. For example (a, a, b)
    followed by a gives (0, 0, 1, 0), with slots {a: 0, b: 1}.
    Share the slots across two states to record equalities between them.
    """
    if state is None:
        return ()  # Every live state has a label and a register pattern.
    pattern = [slots.setdefault(n, len(slots)) for n in state.registers + letters]
    return state.control, tuple(pattern)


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
                if type(name) is not Name or name.sort != sort:
                    self._check_letter(name)
            return state

        self._initial = check(initial)
        if initial.registers:
            raise ValueError("the initial state must have empty registers")
        self._accepting = {_key(check(q), {}) for q in accepting}
        self._rules: dict[tuple, tuple[str, tuple[int, ...]]] = {}
        for before, letter, after in rules:
            self._check_letter(letter)
            check(after)
            slots: dict[Name, int] = {}
            key = _key(check(before), slots, letter)
            # A rule only copies input names. Compile each output register
            # to the slot supplying it, checking support at the same time.
            try:
                positions = tuple(map(slots.__getitem__, after.registers))
            except KeyError:
                raise ValueError("result has a free name absent from its key") from None
            if key in self._rules:
                raise ValueError("duplicate transition pattern under renaming")
            self._rules[key] = after.control, positions

    def __setstate__(self, state):
        """Compile the OrbitMap stored by earlier versions once on loading."""
        # A subclass can also have slots. Preserve their values and any
        # extra attributes when restoring either version of the table.
        if isinstance(state, tuple):
            state, slots = state
            for name, value in slots.items():
                object.__setattr__(self, name, value)
        if state:
            self.__dict__.update(state)
        if isinstance(self._rules, OrbitMap):
            rules = [(q, letter, dest) for (q, letter), dest in self._rules.items()]
            # The old set holds keys, not representative states. Every
            # reachable state is initial or the target of a transition.
            candidates = [self._initial] + [dest for _, _, dest in rules]
            accepting = [q for q in candidates if orbit_key(q) in self._accepting]
            Automaton.__init__(self, self._initial, rules, accepting, sort=self._sort)

    def _step(self, state: State, letter: Name) -> State | None:
        slots: dict[Name, int] = {}
        rule = self._rules.get(_key(state, slots, letter))
        if rule is None:
            return None
        control, positions = rule
        inputs = tuple(slots)  # The actual names in first-use order.
        return State(control, tuple(map(inputs.__getitem__, positions)))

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
                state = self._step(state, letter)
        return state

    def accepts(self, word: Iterable[Name]) -> bool:
        """Whether the final state belongs to an accepting orbit."""
        return _key(self.run(word), {}) in self._accepting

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
            # The left key still starts at slot zero. The right key in
            # the joint pattern can use those slots, so it may differ
            # from the right machine's own key for acceptance.
            slots = {}
            left_key = _key(left, slots)
            key = left_key if other is None else (left_key, _key(right, slots))
            if key not in seen:
                seen.add(key)
                queue.append((left, right, left_key, path))

        enqueue(self._initial, other._initial if other is not None else None, None)
        while queue:
            left, right, left_key, path = queue.popleft()
            accepts_left = left_key in self._accepting
            accepts_right = other is not None and _key(right, {}) in other._accepting
            if accepts_left != accepts_right:
                word = []
                while path is not None:
                    path, letter = path
                    word.append(letter)
                return tuple(reversed(word))

            # An input equals one remembered letter or is fresh for both
            # states. Any two such fresh choices are related by a swap
            # fixing the current pair, so they lead to the same orbit.
            names = (left.registers if left else ()) + (right.registers if right else ())
            for letter in (*dict.fromkeys(names), Name(sort=self._sort)):
                # Every extension can point back to the same prefix.
                next_left = None if left is None else self._step(left, letter)
                next_right = None if other is None or right is None else other._step(right, letter)
                # A joint rejection persists for every continuation.
                if next_left is not None or next_right is not None:
                    enqueue(next_left, next_right, (path, letter))
        return None
