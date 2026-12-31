"""Fresh atoms, finite permutations and explicit binding scopes.

Murdoch J. Gabbay, Foundations of nominal techniques, §§2.4 and 3.
https://doi.org/10.2178/bsl/1305810911

Explore the binding operations in ../../docs/CORE.md
https://github.com/bellissimogiorno/nominal-sets/blob/main/docs/CORE.md
"""
from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping, Set
from dataclasses import dataclass, field, fields
from functools import cached_property
from itertools import chain, count
from reprlib import Repr
from types import MappingProxyType
from typing import TYPE_CHECKING, Any, Generic, TypeVar, final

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
    def record(node, cls):
        # The built-in records have a fixed field list. Subclasses can
        # add fields or use an unhashable metaclass.
        if type(cls) is type and (names := _SYNTAX_FIELDS.get(cls)) is not None:
            return node, iter(names), [cls], False
        tag = cls if type(cls) is type else id(cls)
        return node, iter(_record_fields(cls)), [tag], False

    memo = {}
    stack = [record(value, type(value))]
    while True:
        node, entries, parts, is_tuple = stack[-1]
        # A resumed iterator already contains a completed subtree.
        flat = is_tuple and not parts
        for entry in entries:
            child = entry if is_tuple else getattr(node, entry)
            cls = type(child)
            # Names and text labels can skip the scalar table lookup.
            if cls is Name or cls is str or (type(cls) is type and cls in _tree._SCALARS):
                parts.append(child)
                continue
            flat = False
            # Reuse a completed subtree before deciding how to visit it.
            cached = memo.get(id(child))
            if cached is not None:
                if cached is child:
                    # This flat tuple is shared. Cache its hash from now on.
                    cached = memo[id(child)] = _Prehashed(hash(child))
                parts.append(cached)
            elif cls.__hash__ is _syntax_hash:
                stack.append(record(child, cls))
                break  # Resume this iterator when the child finishes.
            elif cls.__hash__ is tuple.__hash__:
                stack.append((child, tuple.__iter__(child), [], True))
                break
            else:
                # Fail on an unhashable field before reading the next one.
                parts.append(_Prehashed(hash(child)))
        else:
            stack.pop()
            if not stack:
                return hash(tuple(parts))
            # A tuple of scalar leaves can go straight into its parent.
            # Only a second use warrants a separate hash object.
            result = node if flat else _Prehashed(hash(tuple(parts)))
            memo[id(node)] = result
            _, _, parent_parts, _ = stack[-1]
            parent_parts.append(result)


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
    if _require_name(a).sort != _require_name(b).sort:
        raise ValueError(f"different name sorts {a.sort!r} and {b.sort!r}")
    return a != b


def _mapping(mapping: Mapping[Name, T]) -> Mapping[Name, T]:
    """Reject ambiguous sequences of pairs before dict can discard a repeated source."""
    if type(mapping) is not dict and not isinstance(mapping, Mapping):
        raise TypeError("expected a mapping with Name keys, such as {x: y}")
    return mapping


@dataclass(frozen=True, init=False)
class Permutation:
    """A finite, sort-preserving bijection. Unmentioned names stay fixed.

    Distinct names stay distinct, so this renaming can always be undone.
    To exchange just x and y, use Permutation.swap(x, y).
    The mapping must have the same set of keys and values. Use from_partial
    to extend a one-to-one correspondence that leaves some cycles open.
    Permutation() is the identity.
    """

    mapping: Mapping[Name, Name]

    def __init__(self, mapping: Mapping[Name, Name] | None = None) -> None:
        # The comprehension already creates a private copy. Discard
        # fixed points before comparing the sets of moved names.
        moved = {} if mapping is None else {
            a: b for a, b in _mapping(mapping).items() if _check_move(a, b)
        }
        if moved and moved.keys() != set(moved.values()):
            raise ValueError("permutation keys and values must be the same set of names. "
                             "Use Permutation.from_partial to complete a one-to-one mapping")
        object.__setattr__(self, "mapping", MappingProxyType(moved))

    def __hash__(self) -> int:
        return hash(frozenset(self.mapping.items()))

    def __reduce__(self):
        # Reconstruct the read-only mapping via the validating constructor.
        # MappingProxyType itself cannot be copied or pickled.
        return type(self), (dict(self.mapping),)

    @classmethod
    def from_partial(cls, pairs: Mapping[Name, Name]) -> Permutation:
        """Extend a one-to-one mapping by closing each open path into a cycle.

        Given a → b and b → c, the result also sends c → a. Leaving c fixed
        would make b and c collide. Existing cycles need no extra edges.
        """
        edges = dict(_mapping(pairs))
        # The constructor checks both ends and their sorts. Check the
        # targets here too, before hashing them to establish injectivity.
        targets = set(map(_require_name, edges.values()))
        if len(targets) != len(edges):
            raise ValueError("two inputs cannot map to one name")
        # Only the first name in an open path has no incoming edge.
        for start in edges.keys() - targets:
            end = start
            while end in edges:
                end = edges[end]
            edges[end] = start
        return cls(edges)

    @classmethod
    def swap(cls, a: Name, b: Name) -> Permutation:
        """Exchange two names of the same sort, fixing every other name."""
        # Validate before hashing either key. The constructor checks the sorts.
        return cls({_require_name(a): b, _require_name(b): a})

    def without_block(self, names: Iterable[Name]) -> Permutation | None:
        """Forget cycles within a group of local names, if it is closed.

        Return None if any name moves across the boundary. Simply deleting
        such a mapping would hide an attempted match of a local to a free
        name and could leave a non-bijection.
        """
        block = set(map(_require_name, names))
        if any(self.mapping.get(n, n) not in block for n in block):
            return None
        return Permutation({a: b for a, b in self.mapping.items() if a not in block})

    def inverse(self) -> Permutation:
        """Reverse every cycle to undo this permutation."""
        return self._inverse if self.mapping else self

    @cached_property
    def _inverse(self) -> Permutation:
        # Callbacks under the same binders share one immutable permutation.
        # Share its inverse too, so each callback needn't copy the whole scope.
        inverse = Permutation({b: a for a, b in self.mapping.items()})
        # Alternating directions should retain just this pair of maps.
        object.__setattr__(inverse, "_inverse", self)
        return inverse

    def then(self, other: Permutation) -> Permutation:
        """Compose left to right. p.then(q).apply(x) equals q.apply(p.apply(x))."""
        # Where self fixes a name, the composite agrees with other.
        following = other.mapping
        return Permutation(following | {a: following.get(b, b) for a, b in self.mapping.items()})

    def apply(self, value: T) -> T:
        """Rename data uniformly, acting on functions by conjugation.

        For a function the inverse acts on the supplied arguments and
        the forward permutation acts on its result. Calls remain lazy.
        """
        if type(value) is Name:
            return self.mapping.get(value, value)
        if _tree._constant(value):
            return value
        return _tree._map(value, self.mapping, functions._transport(self))


# Applying the identity copies containers while preserving name identities.
_snapshot = Permutation().apply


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
        return n, swap(self._body, self._name, n)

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
        return cls(names, names)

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

        Shared occurrences stay shared within this opening. Each later call
        allocates different locals, even when opening the very same scope.
        """
        if not self._names:
            return (), _snapshot(self._body)
        names = tuple(a.fresh() for a in self._names)
        # Fresh targets are disjoint, so these are independent swaps.
        swaps = dict(zip(self._names + names, names + self._names))
        return names, Permutation(swaps).apply(self._body)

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

        Open both layers before reordering declarations so that an inner
        declaration shadowing an outer name never changes its meaning.
        """
        outer, inner_scope = self.open()
        inner, body = _require_nom(inner_scope, "transpose requires two nested Nom scopes").open()
        return Nom(inner, Nom(outer, body))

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
    name, body = pair.open()
    left, right = _pair(body)
    return Abs(name, left), Abs(name, right)


def abs_to_nom(abstraction: Abs[T]) -> Nom[tuple[Name, T]]:
    """Keep the parameter and body together inside a private scope."""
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
    names, pair = scope.open()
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
