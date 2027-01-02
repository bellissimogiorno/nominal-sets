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
from types import MethodType, MappingProxyType
from typing import ParamSpec, TypeVar

from . import _tree
from ._core import (
    Abs, Name, Permutation, _Nameless, _from_moves, _keep_identity, _require_name, _require_sort, _syntax,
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
                coordinates = fn.coordinates
                steps = coordinates._steps
                if steps:
                    if kwargs or len(args) > 1:
                        # Walk together so shared arguments stay shared.
                        args, kwargs = coordinates._pull((args, kwargs))
                    elif args:
                        if (len(steps) > 1 and type(args[0]) is Name
                                and not forwards and not isinstance(fn.fn, _Wrapper)):
                            return coordinates._call_one(fn.fn, args[0])
                        args = (coordinates._pull(args[0]),)
                    # A dense argument may have combined the pending blocks.
                    steps = coordinates._steps
                    forward = steps[0] if len(steps) == 1 else coordinates
                    if not forwards and not isinstance(fn.fn, _Wrapper):
                        return forward.apply(fn.fn(*args, **kwargs))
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


_IDENTITY = Permutation()


def _collapse(steps: tuple[Permutation, ...]) -> Permutation:
    """Compose consecutive blocks in a single working table.

    The first two blocks account for most of the stored moves. Fold any
    longer middle separately, so even overlapping actions require only
    a bounded number of scans of the largest table. The incoming action
    comes last and can be arbitrarily large.
    """
    if len(steps) > 4:
        steps = (steps[0], steps[1], Permutation.compose(steps[2:-1]), steps[-1])
    first, second = steps[0].mapping, steps[1].mapping
    if first.keys().isdisjoint(second):
        moved = first | second
        tail = steps[2:]
    else:
        moved = first.copy()
        tail = steps[1:]
    for step in tail:
        following = step.mapping
        if moved.keys().isdisjoint(following):
            # Updating from a mapping proxy can allocate a list of keys.
            for a, b in following.items():
                moved[a] = b
        else:
            # Change values in place first. Only a name moved by the
            # next action can have returned to its original position.
            for a, b in moved.items():
                if b in following:
                    moved[a] = following[b]
            for a, b in following.items():
                if a not in moved:
                    moved[a] = b
                elif moved[a] is a:
                    del moved[a]
    if len(moved) * 2 < len(first):
        moved = moved.copy()
    return _from_moves(moved)


def _overlaps(table, steps):
    keys = table.keys()
    for step in steps:
        if not keys.isdisjoint(step.mapping):
            return True
    return False


def _cancel_pair(first, second, tail):
    """Cancel whole cycles without joining two independent tables.

    An undo can touch both groups, in any order. Copy just one,
    keeping the remaining changes pending if they are small enough.
    Other edits use ordinary composition.
    """
    # A suffix that reuses a name has to be composed in order.
    # Otherwise we can read its edges directly, without another copy.
    for i, step in enumerate(tail[:-1]):
        if _overlaps(step.mapping, tail[i + 1:]):
            tail = (_collapse(tail),)
            break

    a, b = first.mapping, second.mapping
    left = right = extra = 0
    for step in tail:
        for name in step.mapping:
            if name in a:
                left += 1
            elif name in b:
                right += 1
            else:
                extra += 1

    # Normally shrink the more affected group. When both are touched,
    # the smaller one can absorb independent cycles in the same copy.
    # Bound its new size by the original size of the larger group.
    fill = left and right and 0 < extra <= len(a) - len(b)
    if fill or right > left:
        a, b = b, a
        second = first

    # Every edge into a must reverse its own edge in a. In particular
    # no edge enters a from outside. Bijection then rules out exits,
    # and the removed edges form whole cycles.
    moved = a.copy()
    rest = {}
    for step in tail:
        for x, y in step.mapping.items():
            if y in a:
                if a[y] is not x:
                    return None
                del moved[y]
            elif fill and y not in b:
                # A new cycle must stay outside both groups.
                if x in b:
                    return None
                moved[x] = y
            else:
                rest[x] = y
    size = len(moved)
    if 2 * len(rest) >= min(size, len(b)):
        return None
    reduced = _from_moves(moved)
    heads = (reduced, second) if size > len(b) else (second, reduced)
    return heads + (_from_moves(rest),) if rest else heads


def _append(previous: _Coordinates, action: Permutation) -> tuple[Permutation, ...]:
    """Merge a suffix using the total size as a bound before cancellation.

    Neighbours normally differ by a factor greater than four. A disjoint
    leading pair may be closer, with the larger first. The pair can
    carry a tail whose first group is less than half the smaller head.
    """
    steps = previous._steps
    size = len(action.mapping)
    last = steps[-1].mapping
    width = len(last)
    if width > 4 * size:
        return steps + (action,)
    if size == 2 and width == 2 and last == action.mapping:
        return steps[:-1]
    i = len(steps) - 1
    size += width
    # Bring a single leading block into the merge at a factor of five.
    # With two independent heads, merging a growing tail at six limits
    # the size of temporary tables. Allow overlapping edits to cancel
    # in the tail first.
    while i:
        width = len(steps[i - 1].mapping)
        if width > (5 if i == 1 else 4) * size:
            if (i != 2 or width > 6 * size or len(steps[0].mapping) > 4 * width
                    or _overlaps(action.mapping, steps[2:])):
                break
        i -= 1
        size += width
    if not i and len(steps) > 1 and hasattr(previous, "_remaining"):
        first, second = steps[:2]
        a, b = first.mapping, second.mapping
        paired = len(a) <= 4 * len(b)  # These groups must be disjoint.
        tail = steps[2:] + (action,)
        touches_first = _overlaps(a, tail)
        if (paired and len(tail) > 1 and len(action.mapping) < len(b)
                and (touches_first or _overlaps(b, tail))):
            reduced = _cancel_pair(first, second, tail)
            if reduced is not None:
                return reduced
        if not touches_first and (paired or a.keys().isdisjoint(b)):
            other = _collapse((second,) + tail)
            if not other.mapping:
                return (first,)
            # Independent groups commute. Grow the smaller one next.
            return (other, first) if len(other.mapping) > len(a) else (first, other)
    if i == len(steps) - 1:
        if last.keys().isdisjoint(action.mapping):
            action = _from_moves(last | action.mapping)
        else:
            action = steps[i].then(action)
    else:
        action = _collapse(steps[i:] + (action,))
    return steps[:i] + (action,) if action.mapping else steps[:i]


@dataclass(frozen=True, slots=True, eq=False)
class _Coordinates:
    """A deferred renaming and known facts in the original coordinates.

    Callbacks moved together share this record. Identity equality allows a
    traversal to look it up without hashing a potentially large permutation.
    """
    _steps: tuple[Permutation, ...] = ()
    sorts: frozenset[str] = frozenset()
    fresh: frozenset[Name] = frozenset()

    # Charge for names looked up, including across calls on the same
    # callback. A new edit gets a new allowance. Edits alone do no work
    # on this field and never retain a caller's data.
    _remaining: int = field(init=False, repr=False)

    @property
    def forward(self) -> Permutation:
        """Materialise the complete map once for callbacks moved together."""
        steps = self._steps
        if not steps:
            return _IDENTITY
        if len(steps) == 1:
            return steps[0]
        combined = _collapse(steps)
        object.__setattr__(self, "_steps", (combined,))
        return combined

    def _allowance(self):
        left = getattr(self, "_remaining", None)
        if left is None:
            return max(16, len(self._steps[0].mapping) // 4)
        return left

    def _call_one(self, fn, name):
        """Reserve one lookup for each direction of a small call."""
        remaining = self._allowance() - 2
        if remaining <= 0:
            forward = self.forward
            return forward.apply(fn(forward._preimage(name)))
        object.__setattr__(self, "_remaining", remaining)
        # The function can re-enter this callback and combine its blocks.
        # Charge before the call and read the current steps on return.
        result = fn(_backwards(self._steps, name))
        if type(result) is Name:
            return _forwards(self._steps, result)
        return self.apply(result)

    def _pull(self, value):
        """Move a caller's input into the original function's coordinates."""
        steps = self._steps
        if len(steps) == 1:
            step = steps[0]
            cached = step._inverse
            if cached is None:
                return step.apply(value)
            if type(cached) is Permutation:
                return cached.apply(value)
            if type(value) is Name:
                return step._preimage(value)
            if type(cached) is MappingProxyType or len(step.mapping) <= 16:
                return step.inverse().apply(value)
        return self._through(value, True)

    def apply(self, value):
        """Move a result out through several still separate blocks."""
        return self._through(value, False)

    def _through(self, value, back):
        """Share the cost of preparing a full table across repeated calls."""
        if type(value) is Name:
            left = self._allowance() - 1
            if not left:
                return self._direction(back).apply(value)
            object.__setattr__(self, "_remaining", left)
            return _backwards(self._steps, value) if back else _forwards(self._steps, value)
        if _tree._constant(value):
            return value
        left = self._allowance()
        if ((type(value) is list or type(value) is tuple) and len(value) >= left
                and _tree._name_sequence(value)):
            return _tree._rename_names(value, self._direction(back).mapping)
        lookup = _Lookup(self, back, left)
        result = _tree._map(value, lookup, lookup)
        if 0 < lookup.remaining < left:
            object.__setattr__(self, "_remaining", lookup.remaining)
        return result

    def _direction(self, back):
        forward = self.forward
        return forward.inverse() if back else forward

    def excludes(self, name: Name) -> bool:
        if name.sort in self.sorts:
            return True
        if not self.fresh:
            return False
        # Look up just this name. Asking after every edit should not
        # materialise a succession of ever larger composite maps.
        return _backwards(self._steps, name) in self.fresh

    def move(self, action: Permutation, binders: dict[Name, Name] | None = None,
             sorts: frozenset[str] = frozenset(), fresh: frozenset[Name] = frozenset()) -> _Coordinates:
        """Combine renamings and remember new facts in the original coordinates."""
        steps, known = self._steps, self.fresh
        # Swaps within sorts of empty support have no effect.
        if action.mapping and (not self.sorts or any(n.sort not in self.sorts for n in action.mapping)):
            if (binders is not None and known
                    and all(self.excludes(n) for n, new in binders.items() if n is not new)):
                # Only absent parameters moved, and all their targets are new.
                # Move just the evidence, omitting obsolete swaps.
                forward = self.forward.mapping
                steps = self._steps
                known = frozenset(action.mapping.get(forward.get(n, n), n) for n in known)
            else:
                steps = _append(self, action) if steps else (action,)
        if fresh and steps:
            for step in reversed(steps):
                if len(fresh) == 1 and len(step.mapping) > 16:
                    fresh = frozenset(map(step._preimage, fresh))
                else:
                    back = step.inverse().mapping
                    fresh = frozenset(back.get(n, n) for n in fresh)
        if (sorts or fresh) and not (sorts <= self.sorts and fresh <= known):
            return _Coordinates(steps, self.sorts | sorts, known | fresh)
        if steps is self._steps and known is self.fresh:
            return self
        return (_Coordinates(steps, self.sorts, known)
                if steps or self.sorts or known else _ORIGIN)


def _forwards(steps, name):
    for step in steps:
        table = step.mapping
        if name in table:
            name = table[name]
    return name


def _backwards(steps, name):
    for step in reversed(steps):
        if name in step.mapping:
            name = step._preimage(name)
    return name


class _Lookup:
    """A uniform renaming for one walk of a callback input or result.

    Consult the pending blocks only for names reached by the walker.
    For a large traversal, switch to a shared table once enough names
    have been visited to justify building it. No preliminary scan of
    free names is needed, and the same rule covers binder declarations.
    """

    __slots__ = ("coordinates", "back", "remaining", "table", "transport")

    def __init__(self, coordinates, back, remaining):
        self.coordinates = coordinates
        self.back = back
        self.remaining = remaining
        self.table = None
        self.transport = None

    def get(self, name, default):
        if self.table is not None:
            return self.table.get(name, default)
        self.remaining -= 1
        if not self.remaining:
            self.table = self.coordinates._direction(self.back).mapping
            return self.table.get(name, default)
        steps = self.coordinates._steps
        if self.back:
            return _backwards(steps, name)
        return _forwards(steps, name)

    def __call__(self, fn):
        # An opaque function can later be called with any name. Give it
        # every pending move, but never inherit the outer function's
        # freshness facts. It might have captured a caller's argument.
        if not self.back and not isinstance(fn, _Action):
            coords = self.coordinates
            if not coords.fresh and not coords.sorts:
                return _Action(fn, coords)
        if self.transport is None:
            self.transport = _transport(self.coordinates._direction(self.back))
        return self.transport(fn)


# The unique empty record belongs to unwrapped functions. Composing
# inverse actions can return here if there are no further facts to keep.
_ORIGIN = _Coordinates()


class _Action(_LocalFunction):
    """An opaque callable together with its current coordinates."""

    __slots__ = ("fn", "coordinates")

    def __init__(self, fn: Callable, coordinates: _Coordinates):
        self.fn, self.coordinates = fn, coordinates


def _rebase(fn: Callable, before: _Coordinates, after: _Coordinates) -> Callable:
    """Reuse the original code, unwrapping if all moves and facts disappear."""
    if after is before:
        return fn
    code = fn if before is _ORIGIN else fn.fn
    return code if after is _ORIGIN else _Action(code, after)


def _transport(action: Permutation = _IDENTITY, *,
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
        return _rebase(fn, before, after)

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
