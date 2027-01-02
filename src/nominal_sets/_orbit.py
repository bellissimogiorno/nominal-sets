"""Choose representatives and define rules that respect renaming.

Compare the finite maps in Murdoch J. Gabbay’s Haskell module Equivar.
https://github.com/bellissimogiorno/nominal/blob/master/src/Language/Nominal/Equivar.hs

See how to choose rules in ../../docs/CORE.md#rules-that-work-for-any-fresh-names
https://github.com/bellissimogiorno/nominal-sets/blob/main/docs/CORE.md#rules-that-work-for-any-fresh-names
"""
from __future__ import annotations

from collections.abc import Iterable, Iterator, Mapping
from dataclasses import dataclass, field
from typing import Any, Generic, TypeVar

from ._core import Name, Permutation, _snapshot
from ._tree import _check_sort, _describe, _name_sequence, _pattern, _rename_names, orbit_key

K = TypeVar("K")
V = TypeVar("V")
_MISSING: Any = object()  # None is a valid default.


def orbit_representatives(values: Iterable[K], *, sort: str | None = None) -> Iterator[K]:
    """Yield the first value from each orbit, in encounter order.

    An orbit groups values that differ only by a consistent renaming.
    For distinct names x and y of one sort, (x, x) and (y, y) share an
    orbit. The two different entries in (x, y) put it in another orbit.

    Only the structural keys are hashed, so the values can include lists
    and dictionaries. Pass a sort to hold all other free names fixed.
    """
    _check_sort(sort)
    seen = set()
    for value in values:
        shape = orbit_key(value, sort=sort)
        if shape not in seen:
            seen.add(shape)
            yield value


@dataclass(frozen=True, slots=True)
class _Rule:
    """A result pattern and the input positions supplying its free names.

    For (x, y, z) ↦ (z, x, z) the result uses positions (2, 0), in
    first-use order. The two patterns and those positions define the
    rule. The concrete names and examples are only for applying it and
    iterating over the table.
    """

    pattern: tuple
    positions: tuple[int, ...]
    names: tuple[Name, ...] = field(compare=False)
    key: Any = field(compare=False)
    result: Any = field(compare=False)

    def apply(self, inputs):
        if not self.names:
            return _snapshot(self.result)
        if isinstance(self.result, Name):
            # A single movable result is just one of the caller's names.
            return inputs[self.positions[0]]
        pairs = {n: inputs[i] for n, i in zip(self.names, self.positions)}
        if _name_sequence(self.result):
            # Every position is either an input or a name of a fixed
            # sort. There is no binder that needs a completed permutation.
            return _rename_names(self.result, pairs)
        return Permutation.from_partial(pairs).apply(self.result)


class OrbitMap(Generic[K, V]):
    """Store one rule for all keys related by sort-preserving renaming.

    Supply a mapping or ordered (key, result) pairs. Use pairs
    when the example keys include unhashable data such as lists.

    For distinct names x, y and z of one sort, setting table[x, y] = y
    makes table[y, z] return z. The repeated pair (x, x) belongs to a
    different orbit. Assigning an equivalent key replaces the rule.
    Call table((x, y)) for the same result as table[x, y].

    Missing keys raise KeyError unless a default is supplied. For example,
    OrbitMap([((x, x), True)], default=False) tests equality of two names
    of the same sort as x. Assigning the default removes an override.

    A movable name in a result must occur free in the key. The default
    must have no movable free names. By default all sorts can move. Supply
    sort="term" to rename only term names and keep other free names fixed.
    """

    def __init__(self, items: Mapping[K, V] | Iterable[tuple[K, V]] = (), *,
                 default: V = _MISSING, sort: str | None = None) -> None:
        if isinstance(items, OrbitMap):
            raise TypeError("pass table.items() for the explicit rules and choose the default and sort")
        _check_sort(sort)
        self._sort = sort
        self._table: dict[tuple, _Rule] = {}
        self._default_key: tuple | None = None
        if default is not _MISSING:
            self._default_key, names = _describe(default, sort=sort)
            if names:
                raise ValueError("default has a free name that can be renamed")
            self._default = _snapshot(default)
        # Iterating a mapping directly would silently unpack a two-part
        # key as a rule and discard its result.
        if isinstance(items, (set, frozenset, str, bytes, bytearray)):
            raise TypeError("pass a mapping or ordered (key, result) pairs, e.g. [(x, True)]")
        entries = items.items() if isinstance(items, Mapping) else items
        for index, entry in enumerate(entries):
            # A two-letter string or a record with two fields would
            # otherwise unpack into a plausible but unintended rule.
            if not isinstance(entry, (tuple, list)) or len(entry) != 2:
                raise TypeError(f"rule {index} must be a (key, result) pair")
            key, value = entry
            self[key] = value

    @property
    def default(self) -> V:
        """Return a copy of the fallback. A partial map has no such attribute."""
        if self._default_key is None:
            raise AttributeError("this OrbitMap has no default")
        return _snapshot(self._default)

    def __iter__(self) -> Iterator[K]:
        """Yield copies of the explicit representative keys in insertion order."""
        for rule in self._table.values():
            yield _snapshot(rule.key)

    def __reversed__(self) -> Iterator[K]:
        """Yield the same representative keys in reverse insertion order."""
        for rule in reversed(self._table.values()):
            yield _snapshot(rule.key)

    def items(self) -> Iterator[tuple[K, V]]:
        """Yield a copy of the most recent key and result for each explicit orbit.

        Each pair uses the stored representative's names. Overwriting an
        orbit preserves its position in insertion order.
        """
        for rule in self._table.values():
            yield _snapshot((rule.key, rule.result))

    def __len__(self) -> int:
        """Count explicit rules, even when a default covers every other key."""
        return len(self._table)

    def __setitem__(self, key: K, value: V) -> None:
        """Store a rule or remove the orbit's override by assigning the default."""
        # Check support and compare with the default in one traversal. A
        # default has no movable names, so its orbit is exactly its alpha class.
        # Even a partial table needs comparable results for table equality.
        result_shape, free = _describe(value, sort=self._sort)
        # Keep the key's name-to-position index for this operation only.
        # Describing the result first avoids holding two large indices at once.
        index: dict[Name, int] = {}
        shape = _pattern(key, index, self._sort)
        if result_shape == self._default_key:
            self._table.pop(shape, None)
            return
        # A movable name outside the key could move while the key stayed
        # fixed. The lookup would have no way to decide its image.
        try:
            positions = tuple(map(index.__getitem__, free))
        except KeyError:
            raise ValueError("result has a free name absent from its key") from None
        # Snapshot both examples so later edits cannot invalidate the support check.
        self._table[shape] = _Rule(
            result_shape, positions, free, _snapshot(key), _snapshot(value)
        )

    def __getitem__(self, key: K) -> V:
        """Transport the result to the caller's names or use the default."""
        shape, names = _describe(key, sort=self._sort)
        if (rule := self._table.get(shape)) is not None:
            return rule.apply(names)
        if self._default_key is None:
            raise KeyError(key)
        return self.default

    def __call__(self, key: K) -> V:
        """Evaluate the table as a unary function, with the same rules as table[key]."""
        return self[key]

    def __contains__(self, key: object) -> bool:
        """Test whether the orbit has an explicit rule, ignoring the default."""
        return orbit_key(key, sort=self._sort) in self._table

    def __eq__(self, other: object) -> bool:
        """Compare defaults and rules up to renaming, for the same choice of sort."""
        if not isinstance(other, OrbitMap):
            return NotImplemented
        return (self._sort == other._sort and self._default_key == other._default_key
                and self._table == other._table)
