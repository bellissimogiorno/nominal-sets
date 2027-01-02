"""Fresh atoms, finite permutations and explicit binding scopes.

Murdoch J. Gabbay, Foundations of nominal techniques, §§2.4 and 3.
https://doi.org/10.2178/bsl/1305810911

Explore the binding operations in ../../docs/CORE.md
https://github.com/bellissimogiorno/nominal-sets/blob/main/docs/CORE.md
"""
from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping, Sequence, Set
from dataclasses import dataclass, field, fields
from itertools import chain, count, islice
from operator import indexOf
from reprlib import Repr
from types import MappingProxyType
from typing import TYPE_CHECKING, Any, Generic, TypeVar, final
from weakref import ref

T = TypeVar("T")
U = TypeVar("U")
_serial = count()


class _Primitive(type):
    """The walkers know the exact fields and scope of each primitive.

    Reject extensions at class creation, even with a mixin that doesn't
    forward __init_subclass__. Ordinary syntax records remain extensible.
    """

    def __new__(mcls, name, bases, namespace, **options):
        for base in bases:
            if isinstance(base, _Primitive):
                raise TypeError(f"Cannot subclass {base.__name__}. "
                                "Wrap it in a frozen dataclass to add fields.")
        return super().__new__(mcls, name, bases, namespace, **options)


class _Display(Repr):
    """Limit diagnostic output across both syntax nodes and Python containers."""

    def repr1(self, value, level):
        if type(value).__repr__ is not _record_repr:
            return super().repr1(value, level)
        if level <= 0:
            return "..."
        binder = type(value) is Abs or type(value) is Nom
        parts = []
        for name in _record_fields(type(value)):
            part = self.repr1(getattr(value, name), level - 1)
            parts.append(part if binder else f"{name}={part}")
        return f"{type(value).__qualname__}({', '.join(parts)})"


def _record_repr(value):
    return _Display().repr(value)


# Only the package's own syntax classes enter this table. User records
# can extend them, override fields or use custom metaclasses.
_SYNTAX_FIELDS: dict[type, tuple[str, ...]] = {}


def _record_fields(cls: type, *, check_init: bool = False) -> tuple[str, ...]:
    """Use the exact class, including any keyword-only fields."""
    if (type(cls) is type or type(cls) is _Primitive) and cls in _SYNTAX_FIELDS:
        return _SYNTAX_FIELDS[cls]
    fs = fields(cls)
    if check_init and (not cls.__dataclass_params__.frozen or any(not f.init for f in fs)):
        raise TypeError("use a frozen dataclass with ordinary init fields")
    return tuple(f.name for f in fs)


def _syntax_equal(left, right, *, strict=False):
    """Compare like ordinary dataclasses, leaving binder equality to Abs and Nom.

    In particular, a Python payload can compare 1 equal to True. Use
    alpha_eq to require the same scalar types throughout a value.

    The bisimulation shortcut uses strict mode. Only identity and binder
    equality can establish equality at a leaf. If a process overrides
    equality, decline the shortcut and let the transition rules decide.
    """
    if type(left) is not type(right):
        return False if strict else NotImplemented
    pending = [(left, right)]
    seen = set()
    while pending:
        a, b = pending.pop()
        if a is b:
            continue
        cls = type(a)
        sequence = cls is tuple or cls is list
        if cls is not type(b) or (not sequence and cls is not dict and cls.__eq__ is not _syntax_equal):
            if strict and (cls is not type(b) or cls is not Abs and cls is not Nom):
                return False
            if not a == b:
                return False
            continue
        # A shared subtree may be reached from more than one field.
        pair = (id(a), id(b))
        if pair in seen:
            continue
        seen.add(pair)
        if cls is dict:
            if a.keys() != b.keys():
                return False
            pending.extend((a[k], b[k]) for k in reversed(a))
        elif sequence:
            if len(a) != len(b):
                return False
            pending.extend(zip(reversed(a), reversed(b)))
        else:
            for k in reversed(_record_fields(cls)):
                pending.append((getattr(a, k), getattr(b, k)))
    return True


class _Prehashed:
    """Pass a full-width child hash to Python's native tuple hash."""

    __slots__ = ("value",)

    def __init__(self, value):
        self.value = value

    def __hash__(self):
        return self.value


def _syntax_hash(value):
    """Compute child hashes once, even for deep, shared syntax.

    Ordinary records compare by type and fields. A tuple can also equal a
    named tuple or a user record, so its hash must match Python's exactly.
    A plain integer cannot carry an arbitrary child hash into a tuple,
    since hashing the integer again can truncate it. _Prehashed preserves
    all the bits without asking Python to traverse the child again.
    """
    # Only suspend a parent when we actually descend. Root and leaf
    # records can finish without putting a frame on the stack.
    memo = {}
    stack = []
    node, is_tuple = value, False
    cls = type(node)
    entries = iter(_record_fields(cls))
    parts = [cls if type(cls) is type else id(cls)]
    # Siblings often share a subtree. Keep its completed hash at hand
    # so the next occurrence needs neither a type check nor a memo lookup.
    previous = result = None
    while True:
        for entry in entries:
            child = entry if is_tuple else getattr(node, entry)
            if child is previous:
                parts.append(result)
                continue
            cls = type(child)
            # Names and text labels can skip the scalar table lookup.
            if cls is Name or cls is str or (type(cls) is type and cls in _tree._SCALARS):
                parts.append(child)
                continue
            # Reuse a completed subtree before deciding how to visit it.
            cached = memo.get(id(child))
            if cached is not None:
                if cached is child:
                    # This flat tuple is shared. Cache its hash from now on.
                    cached = memo[id(child)] = _Prehashed(hash(child))
                parts.append(cached)
            elif cls is tuple and child and type(child[0]) is tuple and len(child) <= 4:
                # Descend immediately through short branches. Wide tuples
                # may be tables of scalar rows, checked below.
                stack.append((node, entries, parts, is_tuple))
                # In (t, t) there is no second branch to explore. A
                # missing iterator marks a pending pair of equal hashes.
                while len(child) == 2 and child[0] is child[1]:
                    left = child[0]
                    if type(left) is not tuple or len(left) > 4 or id(left) in memo:
                        break
                    stack.append((child, None, None, True))
                    child = left
                node, entries, parts, is_tuple = child, iter(child), [], True
                break
            elif cls.__hash__ is _syntax_hash:
                stack.append((node, entries, parts, is_tuple))
                # The same shortcut works for a repeated binary record,
                # such as Arrow(t, t). Only inspect the built-in layouts.
                # Subclasses may add fields or override attribute access.
                if type(cls) is type and (names := _SYNTAX_FIELDS.get(cls)) is not None:
                    if len(names) == 2:
                        a, b = names
                        while type(left := getattr(child, a)) is cls:
                            if left is not getattr(child, b, None) or id(left) in memo:
                                break
                            stack.append((child, None, None, False))
                            child = left
                    entries, parts = iter(names), [cls]
                else:
                    entries = iter(_record_fields(cls))
                    parts = [cls if type(cls) is type else id(cls)]
                node, is_tuple = child, False
                break
            elif cls is tuple or cls.__hash__ is tuple.__hash__:
                # Inspect the stored fields even when a tuple subclass
                # overrides iteration or indexing. Flat tuples and tables
                # of short rows need no copies or child frames.
                items = tuple.__iter__(child)
                row = None
                for item in items:
                    kind = type(item)
                    if kind is str or kind is Name or kind is int:
                        continue
                    # Bound the work per row when a table repeats rows.
                    # Nested or user-defined fields still use the memo.
                    if kind is tuple and len(item) <= 4:
                        if item is row:
                            continue
                        for field in item:
                            leaf = type(field)
                            if leaf is not Name and leaf is not int and leaf is not str:
                                break
                        else:
                            row = item
                            continue
                    if type(kind) is not type or kind not in _tree._SCALARS:
                        break
                else:
                    memo[id(child)] = child
                    parts.append(child)
                    continue

                # Only mixed tuples need a list of parts. Copy the flat
                # prefix without comparing or hashing user objects. Its
                # first non-flat item cannot occur earlier by identity.
                prefix = []
                for part in tuple.__iter__(child):
                    if part is item:
                        break
                    prefix.append(part)
                stack.append((node, entries, parts, is_tuple))
                node, entries, parts, is_tuple = child, chain((item,), items), prefix, True
                break
            else:
                # Fail on an unhashable field before reading the next one.
                parts.append(_Prehashed(hash(child)))
        else:
            if not stack:
                return hash(tuple(parts))
            previous = node
            result = _Prehashed(hash(tuple(parts)))
            memo[id(node)] = result
            node, entries, parts, is_tuple = stack.pop()
            # Memoise each skipped level too. Another branch of the
            # outer tree may still point to the middle of this chain.
            while entries is None:
                previous = node
                data = (result, result) if is_tuple else (type(node), result, result)
                result = memo[id(node)] = _Prehashed(hash(data))
                node, entries, parts, is_tuple = stack.pop()
            parts.append(result)


if TYPE_CHECKING:
    # Python 3.10 type checkers also understand the PEP 681 backport.
    from typing_extensions import dataclass_transform

    @dataclass_transform(frozen_default=True)
    def _syntax(cls: type[T]) -> type[T]: ...
else:
    def _syntax(cls):
        """A frozen syntax dataclass whose generated methods cannot exhaust the stack."""
        cls.__eq__ = _syntax_equal
        cls.__hash__ = _syntax_hash
        cls.__repr__ = _record_repr
        # Older versions of typing set __orig_class__ on e.g. Labelled[int](...).
        # With frozen slots that can raise TypeError instead of AttributeError.
        cls = dataclass(frozen=True, slots=Generic not in cls.__mro__, eq=False, repr=False)(cls)
        _SYNTAX_FIELDS[cls] = _record_fields(cls, check_init=True)
        return cls


def _keep_identity(self: T, memo: dict | None = None) -> T:
    """Copying a name or opaque code must preserve what its occurrences refer to."""
    return self


class _Nameless:
    """Internal constant with stable equality, hashing and empty support."""

    __slots__ = ()

    # Copying a partial or bound method inside a token would change its orbit key.
    __deepcopy__ = _keep_identity


def _require_sort(sort: str) -> None:
    if type(sort) is not str:
        raise TypeError("sort must be a string")
    if not sort:
        raise ValueError("sort must be nonempty")


@final
@dataclass(frozen=True, eq=False, slots=True)
class Name(metaclass=_Primitive):
    """A fresh identity with a display hint and a sort.

    Two calls to Name("x") yield distinct names. The hint and serial number
    help you read a value. The sort determines which names can be exchanged,
    for example keeping term variables separate from type variables.
    """

    hint: str = ""
    sort: str = "default"
    _serial: int = field(default_factory=_serial.__next__, init=False)

    def __post_init__(self) -> None:
        if type(self.hint) is not str:
            raise TypeError("hint must be a string")
        _require_sort(self.sort)

    def fresh(self) -> Name:
        """Create another name with the same hint and sort."""
        return Name(self.hint, self.sort)

    def __repr__(self) -> str:
        s = "" if self.sort == "default" else f"{self.sort}:"
        return f"<{s}{self.hint or '_'}#{self._serial}>"

    __copy__ = __deepcopy__ = _keep_identity

    def __reduce__(self):
        # Unpickling creates new identities but preserves sharing within a value.
        return Name, (self.hint, self.sort)


def _require_name(a: Name) -> Name:
    """Validate before using a name as a key. Keep the original identity."""
    if type(a) is not Name:
        if isinstance(a, str):
            raise TypeError('expected a Name, got a string. Create x = Name("x") once and reuse x')
        if isinstance(a, Labelled):
            raise TypeError("expected a Name. Use the .name field of the Labelled occurrence")
        raise TypeError(f"expected a Name, got {type(a).__qualname__}")
    return a


@_syntax
class Labelled(Generic[T]):
    """An occurrence with a semantic label, such as a variable's type.

    The identity is the Name. The label is ordinary nominal data, so its
    own free names take part in support, renaming and substitution. Bind
    the name field to abstract over the identity wherever it occurs.
    """

    name: Name
    label: T

    def __post_init__(self) -> None:
        _require_name(self.name)

    def with_label(self, label: U) -> Labelled[U]:
        """Replace the label without changing the underlying identity."""
        return Labelled(self.name, label)


def _check_move(a: Name, b: Name) -> bool:
    """Check that a can move to b and return whether it actually changes."""
    # Keep the detailed diagnostics off the fast path through large maps.
    if type(a) is not Name:
        _require_name(a)
    if type(b) is not Name:
        _require_name(b)
    if a.sort != b.sort:
        raise ValueError(f"different name sorts {a.sort!r} and {b.sort!r}")
    return a is not b


def _mapping(mapping: Mapping[Name, T]) -> Mapping[Name, T]:
    """Reject ambiguous sequences of pairs before dict can discard a repeated source."""
    if type(mapping) is not dict and not isinstance(mapping, Mapping):
        raise TypeError("expected a mapping with Name keys, such as {x: y}")
    return mapping


def _exchange(origins: dict[Name, Name], a: Name, b: Name) -> None:
    """Exchange two current images, forgetting names that return home."""
    left, right = origins.get(a, a), origins.get(b, b)
    # If b maps to a, bijectivity guarantees an entry for b as well.
    if left is b:
        del origins[b]
    else:
        origins[b] = left
    if right is a:
        del origins[a]
    else:
        origins[a] = right


def _validated_action(action: Permutation) -> Permutation:
    """Check subclass data before using the fast paths for known bijections."""
    if type(action) is Permutation:
        return action
    if not issubclass(type(action), Permutation):
        raise TypeError("expected a Permutation")
    return Permutation(_mapping(action.mapping))


@dataclass(frozen=True, init=False)
class Permutation:
    """A finite, sort-preserving bijection. Unmentioned names stay fixed.

    Distinct names stay distinct, so this renaming can always be undone.
    To exchange just x and y, use Permutation.swap(x, y).
    To apply a series of swaps in one traversal, use from_swaps.
    For a series of existing permutations, use compose.
    The mapping must have the same set of keys and values. Use from_partial
    to extend a one-to-one correspondence that leaves some cycles open.
    Permutation() is the identity.
    """

    __slots__ = ("mapping", "__owner", "_inverse", "__weakref__")
    mapping: MappingProxyType[Name, Name]

    def __init_subclass__(cls, **kwargs):
        # A subclass may replace its mapping, even after construction.
        # Give it a validating method in place of the private cache link.
        super().__init_subclass__(**kwargs)
        cls.__owner = _checked_inverse

    def __init__(self, mapping: Mapping[Name, Name] | None = None) -> None:
        # Check every supplied edge, including fixed points, but keep
        # only the ones that move. Use the common diagnostic on failure.
        moved = {}
        if mapping is not None:
            for a, b in _mapping(mapping).items():
                if type(a) is not Name or type(b) is not Name or a.sort != b.sort:
                    _check_move(a, b)
                if a is not b:
                    moved[a] = b
        if moved and moved.keys() != set(moved.values()):
            raise ValueError("permutation keys and values must be the same set of names. "
                             "Use Permutation.from_partial to complete a one-to-one mapping")
        if type(self) is Permutation:
            _from_moves(moved, self)
        else:
            object.__setattr__(self, "mapping", MappingProxyType(moved))

    def __hash__(self) -> int:
        return hash(frozenset(self.mapping.items()))

    def __reduce__(self):
        # Reconstruct the read-only mapping via the validating constructor.
        # MappingProxyType itself cannot be copied or pickled.
        return type(self), (dict(self.mapping),)

    @classmethod
    def _from_cycles(cls, moved: dict[Name, Name]) -> Permutation:
        """Take ownership of a private, already validated dictionary of cycles."""
        if cls is not Permutation:
            return cls(moved)
        return _from_moves(moved)

    @classmethod
    def from_partial(cls, pairs: Mapping[Name, Name]) -> Permutation:
        """Extend a one-to-one mapping by closing each open path into a cycle.

        Given a → b and b → c, the result also sends c → a. Leaving c fixed
        would make b and c collide. Existing cycles need no extra edges.
        """
        # Count fixed points towards injectivity, even when no edge
        # needs storing. Subclass constructors still get the full map.
        edges = {}
        targets = set()
        for a, b in dict(_mapping(pairs)).items():
            if _check_move(a, b) or cls is not Permutation:
                edges[a] = b
            if b in targets:
                raise ValueError("two inputs cannot map to one name")
            targets.add(b)
        # Only the first name in an open path has no incoming edge.
        for start in edges.keys() - targets:
            end = start
            while end in edges:
                end = edges[end]
            edges[end] = start
        return cls._from_cycles(edges)

    @classmethod
    def swap(cls, a: Name, b: Name) -> Permutation:
        """Exchange two names of the same sort, fixing every other name."""
        moves = _check_move(a, b)
        if cls is not Permutation:
            return cls._from_cycles({a: b, b: a})
        result = _allocate(cls)
        _put_mapping(result, MappingProxyType({a: b, b: a} if moves else {}))
        _put_inverse(result, None)
        _put_owner(result, None)
        return result

    @classmethod
    def from_swaps(cls, swaps: Iterable[tuple[Name, Name]]) -> Permutation:
        """Combine ordered swaps. In [(x, y), (y, z)] the name x ends up at z.

        Read the pairs once. An empty stream gives the identity. Call apply
        on the result to rename an entire value in a single traversal.
        """
        if type(swaps) is list or type(swaps) is tuple:
            if len(swaps) == 1 and cls is Permutation:
                pair = swaps[0]
                if (type(pair) is tuple or type(pair) is list) and len(pair) == 2:
                    return cls.swap(*pair)
        elif isinstance(swaps, _AMBIGUOUS_INPUTS):
            raise TypeError("pass ordered pairs of names, e.g. [(x, y), (y, z)]")
        origins = {}
        for pair in swaps:
            if not isinstance(pair, (tuple, list)) or len(pair) != 2:
                raise TypeError("each swap must be a pair of names, e.g. (x, y)")
            a, b = pair
            if _check_move(a, b):
                _exchange(origins, a, b)
        return cls._from_cycles({start: end for end, start in origins.items()})

    @classmethod
    def compose(cls, permutations: Iterable[Permutation]) -> Permutation:
        """Combine a stream in order. compose([p, q]) equals p.then(q).

        An empty stream gives the identity. Each step visits just the names
        it moves, even if many earlier steps moved other names.
        """
        if type(permutations) is list or type(permutations) is tuple:
            if len(permutations) == 1 and cls is Permutation:
                return _validated_action(permutations[0])
        elif isinstance(permutations, _AMBIGUOUS_INPUTS):
            raise TypeError("pass ordered permutations, e.g. [p, q]")
        # Work backwards from each current image to its original name.
        # When a step moves x to y, the origin at x must follow it to y.
        origins = {}
        for action in permutations:
            moves = _validated_action(action).mapping
            if len(moves) == 2:
                a, b = moves
                _exchange(origins, a, b)
            elif moves:
                # Read every origin before writing any part of a cycle.
                changes = {}
                for x, y in moves.items():
                    start = origins.pop(x, x)
                    if start is not y:
                        changes[y] = start
                origins.update(changes)
                del changes
        return cls._from_cycles({start: end for end, start in origins.items()})

    def without_block(self, names: Iterable[Name]) -> Permutation | None:
        """Forget cycles within a group of local names, if it is closed.

        Return None if any name moves across the boundary. Simply deleting
        such a mapping would hide an attempted match of a local to a free
        name and could leave a non-bijection.
        """
        if type(self) is not Permutation:
            return _validated_action(self).without_block(names)
        block = set(map(_require_name, names))
        if any(self.mapping.get(n, n) not in block for n in block):
            return None
        return _from_moves({a: b for a, b in self.mapping.items() if a not in block})

    def _preimage(self, name: Name) -> Name:
        """Read one edge backwards in a validated block.

        Reverse short cycles directly. For longer cycles remember
        up to two requested edges. A third distinct request prepares
        the reverse index, limiting linear searches to two per block.
        """
        table = self.mapping
        pending = self.__owner
        if pending is not _NO_SOURCES:
            cached = self._inverse
            if cached is None:
                return table.get(name, name)
            if cached is not _UNREVERSED:
                if type(cached) is Permutation:
                    return cached.mapping.get(name, name)
                return cached.get(name, name)
            if pending.target is name:
                return pending.source
            if pending.previous_target is name:
                return pending.previous_source
        image = table.get(name, name)
        if image is name:
            return image
        other = table[image]
        if other is name:
            return image
        if table[other] is name:
            return other
        if pending.previous_source is not None:
            return self.inverse().mapping[name]
        # A single open path in from_partial closes with the final entry.
        source = next(reversed(table))
        if table[source] is not name:
            # Dictionary views have matching iteration orders. Find
            # the destination first, then read the corresponding key
            # from the nearer end without copying either sequence.
            index = indexOf(table.values(), name)
            distance = len(table) - 1 - index
            if index <= distance:
                source = next(islice(table, index, None))
            else:
                source = next(islice(reversed(table), distance, None))
        # Keep these hints separate from the full answer, even when a
        # nested request finishes that answer during a point lookup.
        entry = _Sources(name, source, pending.target, pending.source)
        if self.__owner is pending:
            _put_owner(self, entry)
        return source

    def inverse(self) -> Permutation:
        """Reverse every cycle to undo this permutation."""
        # The owner keeps its inverse alive. The other direction has
        # a weak link and the immutable forward table. This avoids a
        # reference cycle and lets a surviving inverse reuse the table.
        try:
            link = self.__owner
        except AttributeError:
            # A mixin may have skipped __init_subclass__.
            if type(self) is Permutation:
                raise
            return _checked_inverse(self)
        if link is None:
            # Two None values mean that every move undoes itself.
            return self._inverse or self
        inverse = link()
        if inverse is not None:
            return inverse
        other = self._inverse
        if other is _UNREVERSED:
            other = self._reverse_table()
            if other is None:
                _put_inverse(self, None)
                _put_owner(self, None)
                return self
        elif type(other) is not MappingProxyType:
            # A nested lookup may still hold an earlier link. It can
            # never overwrite the complete answer in the other slot.
            return other or self
        inverse = _allocate(Permutation)
        _put_mapping(inverse, other)
        _put_inverse(inverse, self.mapping)
        _put_owner(inverse, ref(self))
        # A reentrant request can finish while we prepare the index.
        if self.__owner is not link:
            return self.inverse()
        _put_inverse(self, inverse)
        _put_owner(self, None)
        return inverse

    def _reverse_table(self):
        """Return the reverse table, or None for a group of swaps."""
        table = self.mapping
        if len(table) == 3:
            # Only two three-cycles are possible in this key order.
            a, b, c = table
            if table[a] is b:
                return MappingProxyType({a: c, b: a, c: b})
            return MappingProxyType({a: b, b: c, c: a})
        # Edges in two-cycles already point the right way in both
        # directions. Copy only when we reach a longer cycle.
        pairs = iter(table.items())
        for a, b in pairs:
            if table[b] is not a:
                break
        else:
            return None
        moved = table.copy()
        if len(table) > 128 and a is next(iter(table)):
            # On long cycles a single bulk update avoids a Python
            # assignment per move. Preserve any run of swaps
            # already checked by continuing the iterator below.
            moved.update(zip(table.values(), table))
        else:
            moved[b] = a
            for a, b in pairs:
                moved[b] = a
        return MappingProxyType(moved)

    def then(self, other: Permutation) -> Permutation:
        """Apply self first, then other. For long sequences, use compose."""
        if type(self) is not Permutation or type(other) is not Permutation:
            return _validated_action(self).then(_validated_action(other))
        if not self.mapping:
            return other
        if not other.mapping:
            return self
        # Outside self's domain the composite agrees with other. If a
        # returns to itself via b, other must also have an entry for a.
        following = other.mapping
        moved = following.copy()
        for a, b in self.mapping.items():
            c = following.get(b, b)
            if c is a:
                del moved[a]
            else:
                moved[a] = c
        # Release the space left by a large number of cancellations.
        if len(moved) * 2 < len(following):
            moved = moved.copy()
        return _from_moves(moved)

    def apply(self, value: T) -> T:
        """Rename data uniformly, acting on functions by conjugation.

        For a function the inverse acts on the supplied arguments and
        the forward permutation acts on its result. Calls remain lazy.
        """
        if type(self) is not Permutation:
            return _validated_action(self).apply(value)
        if type(value) is Name:
            return self.mapping.get(value, value)
        if type(value) is functions._Action:
            before = value.coordinates
            return functions._rebase(value, before, before.move(self))
        if _tree._constant(value):
            return value
        if callable(value):
            # A single callback needs no table of shared coordinates.
            if (before := _tree._opaque_facts(value)) is not None:
                return functions._rebase(value, before, before.move(self))
        return _tree._map(value, self.mapping, functions._transport(self))


def _from_moves(moved: dict[Name, Name], action: Permutation | None = None) -> Permutation:
    """Take ownership of validated moves, allocating only outside __init__."""
    if action is None:
        action = _allocate(Permutation)
    _put_mapping(action, MappingProxyType(moved))
    if len(moved) <= 2:
        _put_inverse(action, None)
        _put_owner(action, None)
    else:
        _put_inverse(action, _UNREVERSED)
        _put_owner(action, _NO_SOURCES)
    return action


def _checked_inverse(action):
    return _validated_action(action).inverse()


class _Sources:
    """At most two preimages, in place of a weak link until inversion."""

    __slots__ = ("target", "source", "previous_target", "previous_source")

    def __init__(self, target=None, source=None, previous_target=None, previous_source=None):
        self.target = target
        self.source = source
        self.previous_target = previous_target
        self.previous_source = previous_source

    def __call__(self):
        # Use the same interface as the weak link on a completed pair.
        # A partial index has no live inverse to return.
        return None


_NO_SOURCES = _Sources()
_UNREVERSED = object()
# Internal constructors initialise slots on frozen permutations.
_allocate = object.__new__
_put_mapping = Permutation.mapping.__set__
_put_owner = Permutation._Permutation__owner.__set__
_put_inverse = Permutation._inverse.__set__


# Applying the identity copies containers while preserving name identities.
_snapshot = Permutation().apply


def _open_fresh(body: T, sources: Sequence[Name], targets: Sequence[Name]) -> T:
    """Open one or more layers, ordered from outermost to innermost."""
    # Only the old names can occur in the body. The last declaration of
    # a repeated source shadows earlier ones.
    if type(body) is Name:
        for source, target in zip(reversed(sources), reversed(targets)):
            if body is source:
                return target
        return body
    if _tree._constant(body):
        return body
    moves = dict(zip(sources, targets))
    transport = None

    def move(fn):
        nonlocal transport
        if transport is None:
            # A callback may be called on *any* name. Complete the cycles
            # only when we actually need this inverse action.
            if len(moves) == len(sources):
                moves.update(zip(targets, sources))
            else:
                # A shadowed x gives x -> inner -> outer -> x.
                moves.clear()
                for source, target in zip(sources, targets):
                    moves[target] = moves.get(source, source)
                    moves[source] = target
            transport = functions._transport(_from_moves(moves))
        return transport(fn)

    return _tree._map(body, moves, move)


def swap(value: T, a: Name, b: Name) -> T:
    """Exchange two names throughout a value."""
    return Permutation.swap(a, b).apply(value)


class CaptureError(ValueError):
    """An operation would capture a free name or expose a private one."""


@final
@dataclass(frozen=True, eq=False, init=False, repr=False, match_args=False)
class Abs(Generic[T], metaclass=_Primitive):
    """Bind the free occurrences of one name in a body.

    For distinct x and y, Abs(x, (x, y)).instantiate(7) gives (7, y).
    The y still refers outside the abstraction. If another Abs inside
    the body binds x, that inner parameter owns the uses in its scope.

    Abs(x, x) equals Abs(y, y) when x and y have the same sort. The sort
    matters even for an unused parameter. Use open to inspect the body with
    a fresh parameter, or instantiate to supply an argument. In a match,
    use case Abs() as term, then call term.open() once. Positional
    patterns would expose the original parameter without freshening it.
    """

    _name: Name
    _body: T

    def __init__(self, name: Name, body: T) -> None:
        object.__setattr__(self, "_name", _require_name(name))
        object.__setattr__(self, "_body", body)

    @classmethod
    def fresh(cls, fn: Callable[[Name], U], *, hint: str = "",
              sort: str = "default") -> Abs[U]:
        """Build a body with a guaranteed fresh variable, then bind it."""
        n = Name(hint, sort)
        return Abs(n, fn(n))

    __repr__ = _record_repr

    def __eq__(self, other: object) -> bool:
        return type(other) is Abs and _tree.alpha_eq(self, other)

    def open(self) -> tuple[Name, T]:
        """Return a fresh binder and a body using that same fresh name.

        Unpack both results from one call. A second call gives a different
        parameter, so it won't identify the uses in the first body.
        """
        n = self._name.fresh()
        return n, _open_fresh(self._body, (self._name,), (n,))

    def open_at(self, name: Name) -> T:
        """Return the body using a chosen parameter of the original sort.

        Raise CaptureError if the chosen name is free in this abstraction.
        It may be bound deeper inside the body. Swapping the two names also
        renames any such inner binder, keeping the two scopes distinct.
        """
        _check_move(self._name, name)
        if not _tree.fresh_for(name, self):
            raise CaptureError(f"{name!r} is already free in the abstraction")
        return swap(self._body, self._name, name)

    def map(self, fn: Callable[[T], U]) -> Abs[U]:
        """Transform the body and bind the fresh parameter in the result.

        Opening first protects any names that fn brings in from outside.
        """
        name, body = self.open()
        return Abs(name, fn(body))

    def apply(self: Abs[Callable[[U], T]], argument: Abs[U]) -> Abs[T]:
        """Apply a function to an argument under one shared fresh parameter.

        Both abstractions must bind the same sort. A free name in either
        body stays free even when it is the other abstraction's binder.
        """
        name, fn, value = _open_pair(self, argument)
        return Abs(name, fn(value))

    def instantiate(self, replacement: object, *,
                    variable: Callable[[object], Name | None] | None = None) -> Any:
        """Supply an argument and remove the binder, avoiding capture.

        By default substitution targets bare names. For wrapped variables,
        pass a recogniser as in substitute_many. If it misses an occurrence
        of this parameter, raise CaptureError before the name can escape.
        A nested binder may shadow the parameter and the argument may
        itself contain the original name freely. Use closure for a
        function whose captured values admit structural substitution.

        You can supply an ordinary pure lambda as the replacement. The
        traversal keeps its own captures free by using fresh inner binders.
        It remembers that those binders are fresh for the lambda, so
        you can supply the remaining arguments in stages. Substituting
        into the lambda's hidden captures needs explicit data.

        Both entries of Abs(x, [x, x]).instantiate(d) refer to d. Under
        inner binders, an argument containing opaque code may be rebuilt
        with a wrapper for that scope. Treat arguments as immutable.
        """
        return _tree.transform(self._body, replacements={self._name: replacement},
                               variable=variable, require_complete=True)


@final
@dataclass(frozen=True, eq=False, init=False, repr=False, match_args=False)
class Nom(Generic[T], metaclass=_Primitive):
    """Keep a collection of distinct names private in a single body.

    For example, Nom((r,), [(a, r), (r, b)]) hides the relay r shared
    by two edges. With distinct a, b and r, only a and b remain public.

    Equality ignores declaration order and unused locals. Repeated uses of
    one local must still refer to the same local, and nested scopes remain
    distinct. Open the scope once for all values that need to share names.
    Match the kind with case Nom() as scope, then call scope.open().
    """

    _names: tuple[Name, ...]
    _body: T

    def __init__(self, names: Iterable[Name], body: T) -> None:
        if type(names) is Name:
            raise TypeError("Nom takes a collection of private names. For one name use Nom([x], body)")
        local = tuple(names)
        if local and len({_require_name(n) for n in local}) != len(local):
            raise ValueError("each local name must be declared only once")
        object.__setattr__(self, "_names", local)
        object.__setattr__(self, "_body", body)

    @classmethod
    def _from_distinct(cls, names: tuple[Name, ...], body: U) -> Nom[U]:
        """Wrap already validated, distinct names without building another set."""
        result = object.__new__(cls)
        object.__setattr__(result, "_names", names)
        object.__setattr__(result, "_body", body)
        return result

    @classmethod
    def pure(cls, value: U) -> Nom[U]:
        """Put a value in an empty scope, leaving all its free names visible."""
        return Nom((), value)

    @classmethod
    def fresh(cls, hint: str = "", *, sort: str = "default") -> Nom[Name]:
        """Create a scope whose body is its single private name."""
        a = Name(hint, sort)
        return Nom((a,), a)

    @classmethod
    def fresh_many(cls, hints: Iterable[str], *, sort: str = "default") -> Nom[tuple[Name, ...]]:
        """Make one distinct private name per hint, e.g. Nom.fresh_many(["a", "b"])."""
        if isinstance(hints, str):
            raise TypeError("use Nom.fresh(hint) for one name or Nom.fresh_many([hint]) "
                            "for a one-item tuple. Use list(hint) for one name per character")
        _require_sort(sort)  # Check even if the batch is empty.
        names = tuple(Name(hint, sort) for hint in hints)
        return cls._from_distinct(names, names)

    @classmethod
    def collect(cls, scopes: list[Nom[U]] | tuple[Nom[U], ...] | dict[str, Nom[U]]) -> Nom:
        """Move independent scopes outside a list, tuple or string-keyed dict.

        Each position gets its own opening, even for repeated uses of the
        same scope. The result retains the original container shape.
        """
        names: list[Name] = []

        def unpack(scope: Nom[U]) -> U:
            local, body = _require_nom(scope, "each element must be a Nom").open()
            names.extend(local)
            return body

        values = _map_container(scopes, unpack)
        return cls(names, values)

    __repr__ = _record_repr

    def __eq__(self, other: object) -> bool:
        return type(other) is Nom and _tree.alpha_eq(self, other)

    def open(self) -> tuple[tuple[Name, ...], T]:
        """Return fresh locals in declaration order and the renamed body.

        Shared containers and records stay shared within this opening.
        Wrappers for the same opaque function can be distinct. Each later
        call allocates different locals, even for the very same scope.
        """
        if not self._names:
            return (), _snapshot(self._body)
        names = tuple(a.fresh() for a in self._names)
        return names, _open_fresh(self._body, self._names, names)

    def open_at(self, names: Iterable[Name]) -> T:
        """Open with one distinct, correctly sorted name per declaration.

        Supply the names in declaration order, including unused locals.
        This order is observable here even though scope equality ignores
        it. A single permutation handles overlapping source and target
        names, including exchanges. No target may occur free in the scope.
        """
        targets = tuple(names)
        if len(targets) != len(self._names):
            raise ValueError("expected one target per local name")
        permutation = Permutation.from_partial(dict(zip(self._names, targets)))
        if not _tree._fresh_for_all(frozenset(targets), self):
            raise CaptureError("a target name is already free in the scope")
        return permutation.apply(self._body)

    def map(self, fn: Callable[[T], U]) -> Nom[U]:
        """Transform one fresh opening, keeping all its local names private."""
        names, body = self.open()
        return Nom(names, fn(body))

    def call(self: Nom[Callable[..., U]], /, *args, **kwargs) -> Nom[U]:
        """Call a private function on public arguments, retaining the scope.

        Each call opens independently. To share private names between
        calls, open once or perform all calls inside one map.
        """
        return self.map(lambda fn: fn(*args, **kwargs))

    def apply(self: Nom[Callable[[U], T]], argument: Nom[U]) -> Nom[T]:
        """Apply a private function to an independently scoped argument.

        Each scope gets its own locals, even when the original declarations
        use the same token. Use Abs.apply to share a parameter instead.
        """
        _require_nom(argument, "Nom.apply expects a Nom argument")
        left, fn = self.open()
        right, value = argument.open()
        return Nom(left + right, fn(value))

    def bind(self, fn: Callable[[T], Nom[U]]) -> Nom[U]:
        """Apply a function returning a Nom and combine the two scopes.

        The function receives the opened body. Its result may still use the
        outer locals and introduce private names of its own. Both sets of
        locals stay private in the single resulting scope.
        """
        outer, body = self.open()
        inner, result = _require_nom(fn(body), "Nom.bind expects a function returning a Nom").open()
        return Nom(outer + inner, result)

    def restrict(self, names: Iterable[Name]) -> Nom[T]:
        """Make additional names private in this scope, ignoring repeats.

        The original declarations and uses already agree. Combining the
        declarations needs no fresh copy of the body or extra scope layer.
        """
        combined = chain(self._names, map(_require_name, names))
        return Nom(dict.fromkeys(combined), self._body)

    def distribute(self) -> list[Nom] | tuple[Nom, ...] | dict[str, Nom]:
        """Give each list, tuple or dictionary element its own scope.

        Each element keeps just the declarations it uses, in their original
        order. Opening two elements creates independent locals. If a
        private identity must be shared across elements, keep the original
        scope and use map or open it once instead.
        """
        names, values = self.open()
        if not names:
            return _map_container(values, Nom.pure)
        order = {name: i for i, name in enumerate(names)}

        return _map_container(values, lambda item: Nom(_tree._used_locals(item, order), item))

    def transpose(self: Nom[Nom[U]]) -> Nom[Nom[U]]:
        """Exchange two nested scopes without merging them.

        Open both layers in one traversal. Each declaration gets a fresh
        name, including unused declarations and shadowed outer names.
        """
        nested = _require_nom(self._body, "transpose requires two nested Nom scopes")
        outer = tuple(n.fresh() for n in self._names)
        inner = tuple(n.fresh() for n in nested._names)
        body = _open_fresh(nested._body, self._names + nested._names, outer + inner)
        return Nom._from_distinct(inner, Nom._from_distinct(outer, body))

    def is_trivial(self) -> bool:
        """Whether the scope can be released without exposing any locals."""
        return _tree._fresh_for_all(frozenset(self._names), self._body)

    def release(self) -> T:
        """Remove the scope or raise CaptureError if a local would escape.

        For example, a count computed by map can be released even if the
        original collection contains private names.
        """
        if not self.is_trivial():
            raise CaptureError("the result still contains local names")
        return self._body


def open_prefix(
    scope: Abs | Nom, layers: int | None = None,
) -> tuple[tuple[Name | tuple[Name, ...], ...], Any]:
    """Open adjacent binders from outside to inside and rename the body once.

    Each Abs contributes a fresh Name. Each Nom contributes a tuple,
    including () for an empty scope. Preserve declaration order, unused
    parameters and shadowing. With layers omitted, stop at the first
    non-binder. Otherwise layers must be a positive integer and the
    prefix must contain at least that many binders.

    Only the final body is materialised. Use separate calls to open if
    intermediate data, constructor checks or edits matter.
    """
    if layers is not None:
        _natural(layers, "layers")
        if layers == 0:
            raise ValueError("layers must be positive")
    if type(scope) is not Abs and type(scope) is not Nom:
        raise TypeError("open_prefix expects an Abs or Nom")

    opened: list[Name | tuple[Name, ...]] = []
    sources = []
    targets = []
    seen = set()
    while type(scope) is Abs or type(scope) is Nom:
        _tree._enter(seen, id(scope))
        if type(scope) is Abs:
            name = scope._name.fresh()
            opened.append(name)
            sources.append(scope._name)
            targets.append(name)
        else:
            names = tuple(n.fresh() for n in scope._names)
            opened.append(names)
            sources.extend(scope._names)
            targets.extend(names)
        scope = scope._body
        if len(opened) == layers:
            break
    if layers is not None and len(opened) != layers:
        raise ValueError(f"expected {layers} nested binders, found {len(opened)}")
    del seen  # Release the cycle check before rebuilding the body.
    return tuple(opened), _open_fresh(scope, sources, targets)


def _require_nom(value: Nom[T], message: str) -> Nom[T]:
    if type(value) is not Nom:
        raise TypeError(message)
    return value


def _map_container(values: Any, fn: Callable[[Any], Any]) -> Any:
    """Traverse exactly one layer, preserving order and dictionary keys."""
    if type(values) is tuple or type(values) is list:
        return type(values)(fn(item) for item in values)
    if type(values) is dict and all(type(k) is str for k in values):
        return {k: fn(v) for k, v in values.items()}
    raise TypeError("expected a list, tuple or string-keyed dictionary")


def _open_pair(left: Abs[T], right: Abs[U]) -> tuple[Name, T, U]:
    """Share one fresh parameter without a second opening or support query."""
    if type(left) is not Abs or type(right) is not Abs:
        raise TypeError("expected two abstractions")
    _check_move(left._name, right._name)
    name, body = left.open()
    return name, body, swap(right._body, right._name, name)


def fuse(left: Abs[T], right: Abs[U]) -> Abs[tuple[T, U]]:
    """Give two abstractions of the same sort one shared parameter.

    Opening on a fresh name keeps a free reference in either body from
    being captured by the other body's parameter.
    """
    name, first, second = _open_pair(left, right)
    return Abs(name, (first, second))


def _pair(value: object) -> tuple[Any, Any]:
    if type(value) is not tuple or len(value) != 2:
        raise TypeError("expected a pair (a two-element tuple)")
    return value


def unfuse(pair: Abs[tuple[T, U]]) -> tuple[Abs[T], Abs[U]]:
    """Split a pair under a binder into two independent abstractions."""
    if type(pair) is not Abs:
        raise TypeError("unfuse expects an Abs containing a pair")
    name, body = pair.open()
    left, right = _pair(body)
    return Abs(name, left), Abs(name, right)


def abs_to_nom(abstraction: Abs[T]) -> Nom[tuple[Name, T]]:
    """Keep the parameter and body together inside a private scope."""
    if type(abstraction) is not Abs:
        raise TypeError("abs_to_nom expects an Abs")
    name, body = abstraction.open()
    return Nom((name,), (name, body))


def nom_to_abs(scope: Nom[tuple[Name, T]]) -> Abs[T]:
    """Recover a unary binder from a private parameter paired with a body.

    The first component identifies which local becomes the parameter.
    Reject a free parameter or any additional locals still used by the
    result. Only additional locals need a support check, so a single
    private parameter can be recovered even when the body is a function
    of unknown support.
    """
    names, pair = _require_nom(scope, "nom_to_abs expects a Nom containing a pair").open()
    name, body = _pair(pair)
    if _require_name(name) not in names:
        raise CaptureError("the parameter must be private to the scope")
    if not _tree._fresh_for_all(set(names) - {name}, body):
        raise CaptureError("the body still uses another private name")
    return Abs(name, body)


# Mappings and sets can discard repeats. A single string or byte sequence
# can masquerade as a whole stream of records or input letters.
_AMBIGUOUS_INPUTS = (Mapping, Set, str, bytes, bytearray)


def _natural(value: int, label: str) -> None:
    """Validate a non-negative integer, rejecting booleans."""
    if type(value) is not int:
        raise TypeError(f"{label} must be an integer")
    if value < 0:
        raise ValueError(f"{label} must be non-negative")


def _restore(table: dict[Name, T], name: Name, previous: T | None) -> None:
    """Leave a binder. None means there was no shadowed declaration."""
    if previous is None:
        table.pop(name, None)
    else:
        table[name] = previous


# Both modules use the binder classes above. Import them once the classes
# exist so calls to open, instantiate and apply need no local imports.
from . import _tree, functions
