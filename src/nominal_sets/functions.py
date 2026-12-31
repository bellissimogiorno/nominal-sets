"""Functions in nominal data, from ordinary lambdas to explicit environments.

In the example below, pair remembers x and takes a value from its caller.
Renaming that remembered x changes the first item of the pair. The second
item is still whatever the caller supplied, even when that too is x.

Swapping a function is lazy. The inputs travel through the inverse
permutation, the result through the forward one. The function itself stays
untouched, including any global variables and closure cells.

>>> from nominal_sets import Abs, Name, swap, support
>>> x, y = Name("x"), Name("y")
>>> pair = lambda value: (x, value)
>>> swap(pair, x, y)(x) == (y, x)
True
>>> a, opened = Abs(x, pair).open()
>>> opened(x) == (a, x)
True

Use supported to declare which names the function depends on. This lets
support report those names without inspecting Python code. To substitute
other data such as 42, pass the captured values explicitly to closure.

>>> support(supported(pair, x)) == {x}
True
>>> body = closure(lambda captured, value: (captured, value), x)
>>> Abs(x, body).instantiate(42)("hello")
(42, 'hello')

You can also supply pair itself to a template. The inner x belongs to
the template, so filling it leaves the function's remembered x alone.

>>> slot = Name("callback")
>>> ticket = Abs(slot, Abs(x, (x, slot))).instantiate(pair)
>>> number, handler = ticket.instantiate(42)
>>> handler(number) == (x, 42)
True

For the action on functions see Murdoch J. Gabbay, Foundations of
nominal techniques, Theorem 2.33. Compare the Haskell swapping instance.
https://doi.org/10.2178/bsl/1305810911
https://github.com/bellissimogiorno/nominal/blob/master/src/Language/Nominal/Name.hs

For substitution into functions of an environment see Gabbay,
Semantics out of context, Definition 8.2.1. The substitution equation is
on the second page of the definition.
https://doi.org/10.1145/2700819
https://gabbay.org.uk/papers/semooc.pdf#page=45
https://github.com/bellissimogiorno/nominal/blob/master/src/Language/Nominal/Sub.hs

Explore closures in ../../docs/FUNCTIONS.md
https://github.com/bellissimogiorno/nominal-sets/blob/main/docs/FUNCTIONS.md
"""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field, is_dataclass
from functools import cached_property, partial
from itertools import chain
from types import MethodType
from typing import ParamSpec, TypeVar

from ._core import (
    Abs, Name, Permutation, _Nameless, _keep_identity, _require_name, _require_sort, _syntax,
)

__all__ = [
    "abs_func_out", "closure", "equivariant", "supported",
    "substitute_context", "substitute_term",
]

P = ParamSpec("P")
R = TypeVar("R")
T = TypeVar("T")

_CAPTURE_HINT = ("To substitute data for x, write closure(lambda saved, y: (saved, y), x) "
                 "in place of lambda y: (x, y)")


def _require_callable(fn: Callable[P, R]) -> Callable[P, R]:
    if not callable(fn):
        raise TypeError("expected a callable")
    return fn


class _Wrapper:
    __slots__ = ()

    def __call__(self, /, *args, **kwargs):
        """Peel off nominal wrappers before entering user code.

        Inputs travel inwards and results travel outwards. A closure adds
        arguments *at its own level*, so its captures see only inner actions.
        The user callable runs exactly once, and exceptions pass through.
        """
        fn = self
        forwards = []
        while isinstance(fn, _Wrapper):
            if isinstance(fn, _Closure):
                captures, fn = fn.captures, fn.code
                if isinstance(fn, _Closure):
                    # Innermost captures come first. Flatten the groups once
                    # to avoid copying a growing tuple for every closure.
                    groups = [args, captures]
                    while isinstance(fn, _Closure):
                        groups.append(fn.captures)
                        fn = fn.code
                    args = tuple(chain.from_iterable(reversed(groups)))
                else:
                    args = (*captures, *args)
                fn = fn.fn if isinstance(fn, _Code) else fn
            elif isinstance(fn, _Supported):
                fn = fn._prepared
            elif isinstance(fn, _Action):
                if (forward := fn.coordinates.forward).mapping:
                    args, kwargs = forward.inverse().apply((args, kwargs))
                    forwards.append(forward)
                fn = fn.fn
            else:
                # Context and term substitutions can alternate with wrapped
                # functions. Advance one update without a nested Python call.
                fn, argument = fn._next(*args, **kwargs)
                args, kwargs = (argument,), {}
        result = fn(*args, **kwargs)
        while forwards:
            result = forwards.pop().apply(result)
        return result


class _LocalFunction(_Wrapper):
    """An opaque function and its name coordinates must stay together."""

    __slots__ = ()

    __copy__ = __deepcopy__ = _keep_identity

    def __reduce__(self):
        # Pickle can reload a top-level function by reference while it
        # recreates its support with fresh names. Its globals then disagree.
        raise TypeError("cannot pickle an opaque nominal function. Use closure with explicit data")


@dataclass(frozen=True, slots=True, eq=False)
class _Coordinates:
    """A deferred renaming and known facts in the original coordinates.

    Callbacks moved together share this record. Identity equality allows a
    traversal to look it up without hashing a potentially large permutation.
    """
    forward: Permutation = Permutation()
    sorts: frozenset[str] = frozenset()
    fresh: frozenset[Name] = frozenset()

    def excludes(self, name: Name) -> bool:
        return name.sort in self.sorts or self.forward.inverse().mapping.get(name, name) in self.fresh

    def move(self, action: Permutation, binders: dict[Name, Name] | None,
             sorts: frozenset[str], fresh: frozenset[Name]) -> _Coordinates:
        """Combine renamings and remember new facts in the original coordinates."""
        forward, known = self.forward, self.fresh
        # Swaps within sorts of empty support have no effect.
        if action.mapping and (not self.sorts or any(n.sort not in self.sorts for n in action.mapping)):
            if (binders is not None and known
                    and all(self.excludes(n) for n, new in binders.items() if n is not new)):
                # Only absent parameters moved, and all their targets are new.
                # Move just the evidence, omitting obsolete swaps.
                known = frozenset(action.mapping.get(forward.mapping.get(n, n), n) for n in known)
            else:
                forward = forward.then(action) if forward.mapping else action
        if fresh and forward.mapping:
            back = forward.inverse().mapping
            fresh = frozenset(back.get(n, n) for n in fresh)
        if not (sorts <= self.sorts and fresh <= known):
            return _Coordinates(forward, self.sorts | sorts, known | fresh)
        if forward is self.forward and known is self.fresh:
            return self
        return (_Coordinates(forward, self.sorts, known)
                if forward.mapping or self.sorts or known else _ORIGIN)


# The unique empty record belongs to unwrapped functions. Composing
# inverse actions can return here if there are no further facts to keep.
_ORIGIN = _Coordinates()


class _Action(_LocalFunction):
    """An opaque callable together with its current coordinates."""

    __slots__ = ("fn", "coordinates")

    def __init__(self, fn: Callable, coordinates: _Coordinates):
        self.fn, self.coordinates = fn, coordinates


def _transport(action: Permutation = _ORIGIN.forward, *,
               binders: dict[Name, Name] | None = None,
               sorts: frozenset[str] = frozenset(),
               fresh: frozenset[Name] = frozenset()) -> Callable:
    """Prepare one local change of coordinates for all callbacks in a scope.

    Compose once per starting record, even on successive openings. Only the
    coordinates are shared. Each callback retains its own code and captures.
    """
    changed: dict[_Coordinates, _Coordinates] = {}

    def move(fn: Callable) -> Callable:
        before = fn.coordinates if isinstance(fn, _Action) else _ORIGIN
        if (after := changed.get(before)) is None:
            after = changed[before] = before.move(action, binders, sorts, fresh)
        if after is before:
            return fn
        code = fn if before is _ORIGIN else fn.fn
        return code if after is _ORIGIN else _Action(code, after)

    return move


@dataclass(frozen=True, slots=True, eq=False)
class _Code(_Nameless):
    """Fixed code token. The nominal dependencies live in separate fields."""

    fn: Callable = field(repr=False)
    original: tuple[Name, ...] = ()

    def __eq__(self, other: object) -> bool:
        return isinstance(other, _Code) and self.fn is other.fn and self.original == other.original

    def __hash__(self) -> int:
        return hash((id(self.fn), self.original))


@_syntax
class _Closure(_Wrapper):
    code: _Code | Callable
    captures: tuple


def closure(fn: Callable[..., R], /, *captures: object) -> Callable[..., R]:
    """Partially apply equivariant code to explicit, traversable captures.

    closure(fn, a, b)(x) calls fn(a, b, x). Give fn one extra leading
    parameter per capture. For example, turn lambda y: (x, y) into
    closure(lambda saved, y: (saved, y), x).

    Put all name dependencies of ordinary code in the captures.
    closure(fn) alone promises that fn has no hidden name dependencies.
    It does not discover Python closure cells, defaults or globals.
    Captures can be arbitrary nominal data, including binders. Supplying
    more arguments to an existing closure retains its previous captures.
    Callable dataclass instances retain their fields. A supported function
    keeps its declared dependencies and their restrictions on renaming.
    Structural comparison uses the identity of the underlying code
    and the structure of these environments.
    """
    _require_callable(fn)
    # Only the underlying code is a constant. Hiding a nominal wrapper
    # in _Code would lose its dependencies and could leak a bound name.
    record = is_dataclass(fn) and not isinstance(fn, type)
    return _Closure(fn if record or isinstance(fn, _LocalFunction) else _Code(fn), captures)


@dataclass(frozen=True)
class _Supported(_LocalFunction):
    code: _Code
    names: tuple[Name, ...]

    def __post_init__(self):
        # supported has already checked and deduplicated the original tuple.
        if self.names is self.code.original:
            return
        # General substitution may try to merge two dependencies, change
        # their sort or insert an integer. None determines a permutation.
        if len(self.names) != len(self.code.original):
            raise ValueError("the number of declared dependencies cannot change")
        for source, target in zip(self.code.original, self.names):
            if not isinstance(target, Name):
                raise TypeError("supported functions require name replacements. " + _CAPTURE_HINT)
            if source.sort != target.sort:
                raise ValueError(f"expected dependency sort {source.sort!r}, got {target.sort!r}")
        if len(set(self.names)) != len(self.names):
            raise ValueError("cannot merge declared dependencies. "
                             "Move them into explicit closure captures to allow merging")

    @cached_property
    def _prepared(self) -> Callable:
        """Resolve the declared names once. The function still runs on every call."""
        if self.names == self.code.original:
            return self.code.fn
        action = Permutation.from_partial(dict(zip(self.code.original, self.names)))
        return _transport(action)(self.code.fn)


def supported(fn: Callable[P, R], /, *names: Name) -> Callable[P, R]:
    """Declare a finite support for a pure function, allowing redundant names.

    You promise that every permutation fixing those names leaves the
    function unchanged. This includes dependencies reached through globals.
    Opening a binder transports the function to its new dependencies by
    conjugation. Only injective, sort-preserving renamings are available
    for opaque code. Use closure for arbitrary data substitution.
    """
    _require_callable(fn)
    dependencies = tuple(dict.fromkeys(map(_require_name, names)))
    return _Supported(_Code(fn, dependencies), dependencies)


def equivariant(fn: Callable[P, R], /, *, sort: str | None = None) -> Callable[P, R]:
    """Promise that fn commutes with renaming, for all sorts or just one.

    With no sort this is supported(fn), also usable as @equivariant.
    Repeat with different sorts to declare empty support in each.
    Permutations of other sorts still act by conjugation. No promise
    can be verified by a finite collection of calls.
    """
    if sort is None:
        return supported(fn)
    _require_callable(fn)
    _require_sort(sort)
    if is_dataclass(fn) and not isinstance(fn, type):
        # Keep structural captures visible when they already imply this
        # promise. A nested opaque callable can leave the answer unknown.
        from ._tree import support
        try:
            if not support(fn, sort=sort):
                return fn
        except TypeError:
            pass
    return _transport(sorts=frozenset((sort,)))(fn)


def _lift(transform, parameter: Name, /, value):
    """Apply the transform at a common fresh parameter on both sides."""
    result = transform(Abs(parameter, value))
    if not isinstance(result, Abs):
        raise TypeError("the transformation must return an Abs")
    return result.open_at(parameter)


def abs_func_out(transform: Callable[[Abs[T]], Abs[R]], *,
                 sort: str = "default") -> Abs[Callable[[T], R]]:
    """Turn an operation on abstractions into an abstraction of a function.

    For a sort-preserving transform that respects freshening, applying the
    result to an abstraction with Abs.apply recovers transform on that input.
    The output of transform must support checked opening at a chosen name.
    """
    # Lifting an already lifted operation's apply method is a round trip.
    # Do not shortcut arbitrary abstractions: they may need the checked
    # open_at above, or may bind a different sort.
    if isinstance(transform, MethodType) and transform.__func__ is Abs.apply:
        _require_sort(sort)
        operation = transform.__self__
        body = operation._body
        if type(body) is partial and body.func is _lift and operation._name.sort == sort:
            return operation
    _require_callable(transform)
    parameter = Name(sort=sort)
    return Abs(parameter, partial(_lift, transform, parameter))


class _Update(_LocalFunction):
    """A pending substitution. On a context the first matching update wins."""

    __slots__ = ("parent", "name", "replacement")

    def __init__(self, parent, name, replacement):
        self.parent = parent
        self.name = name
        self.replacement = replacement

    def _next(self, key):
        return (self.replacement, self.parent) if key is self.name else (self.parent, key)


class _TermUpdate(_Update):
    """Delay updates until a caller supplies the context, without nested calls."""

    __slots__ = ()

    def _next(self, context):
        return self.parent, _Update(context, self.name, self.replacement)


def substitute_context(context: Callable[[Name], T], name: Name,
                       replacement: Callable[[Callable[[Name], T]], T]) -> Callable[[Name], T]:
    """Update one lookup, computing its new value in the original context.

    A context maps names to values. A term maps contexts to values. The
    replacement term is evaluated on demand only for the selected name.
    """
    return _Update(_require_callable(context), _require_name(name), _require_callable(replacement))


def substitute_term(term: Callable[[Callable[[Name], T]], R], name: Name,
                    replacement: Callable[[Callable[[Name], T]], T]) -> Callable[[Callable[[Name], T]], R]:
    """Evaluate a semantic term in a context updated by substitute_context.

    This is substitution for functions of a lookup environment. For a
    syntax tree, use the structural substitute operation instead.
    See Gabbay, Semantics out of context, Definition 8.2.1.
    https://doi.org/10.1145/2700819
    https://gabbay.org.uk/papers/semooc.pdf#page=45
    """
    return _TermUpdate(_require_callable(term), _require_name(name), _require_callable(replacement))
