"""Structural operations on finite trees of nominal data.

_fold handles containers and cycles for comparison, matching, substitution,
permutation and rewriting. Each operation decides how to enter a binder.
_free computes the contribution of each subtree independently so a shared
fragment can contribute to many different scopes.

Compare substitution and matching in Murdoch J. Gabbay’s Haskell package.
https://github.com/bellissimogiorno/nominal/blob/master/src/Language/Nominal/Sub.hs
https://github.com/bellissimogiorno/nominal/blob/master/src/Language/Nominal/Unify.hs

Build a syntax tree in ../../docs/CORE.md#bring-your-own-syntax
https://github.com/bellissimogiorno/nominal-sets/blob/main/docs/CORE.md#bring-your-own-syntax
"""
from __future__ import annotations

from collections.abc import Callable, Collection, Generator, Iterable, Mapping
from dataclasses import dataclass, field, is_dataclass
from operator import is_
from typing import Any, TypeVar

from ._core import (
    Abs, CaptureError, Name, Nom, Permutation, _Nameless, _Primitive,
    _mapping, _record_fields, _require_name, _require_sort,
)
from .functions import _Action, _CAPTURE_HINT, _Coordinates, _ORIGIN, _transport

T = TypeVar("T")
Variable = Callable[[object], Name | None]
_SCALARS = frozenset((type(None), bool, int, float, complex, str, bytes))


def _run(visit: Callable[..., Generator[tuple, Any, T]], *args: Any) -> T:
    """Visit a tree without recursion or a self-referencing local function.

    Yield the arguments for a child. For example, in a visitor taking
    a node and a scope, `result = yield child, scope` suspends the parent
    until the child's result is ready. For one argument use `yield (child,)`.
    An error closes suspended parents from the inside out.
    """
    stack = [visit(*args)]
    answer = None
    try:
        while stack:
            try:
                child = stack[-1].send(answer)
            except StopIteration as done:
                stack.pop()
                answer = done.value
            else:
                stack.append(visit(*child))
                answer = None
        return answer
    finally:
        # Release each suspended generator even if a caller keeps the traceback.
        while stack:
            stack.pop().close()


def _outer_frames(frames, term, frame_types):
    """Unwind just the calls and projections outside an intact term.

    Both head evaluators descend from term along its leftmost branch,
    pushing each frame as they go. A compound term is therefore in the
    stack by identity. Its own frames need no rebuilding.
    """
    if isinstance(term, frame_types):
        while frames.pop() is not term:
            pass
    return reversed(frames)


def _opaque_facts(x: object) -> _Coordinates | None:
    """Return the facts known about opaque code. Callable records have visible fields."""
    if callable(x) and not isinstance(x, type) and not is_dataclass(x):
        return x.coordinates if isinstance(x, _Action) else _ORIGIN
    return None


def _unknown_function() -> TypeError:
    return TypeError("opaque function. Declare its name dependencies with supported(fn, *names). "
                     + _CAPTURE_HINT)


def _constant(x: object) -> bool:
    """Constants have no children. Equality must be reflexive for structural keys."""
    cls = type(x)
    # A custom metaclass may make a user record’s class unhashable.
    if type(cls) is not type or cls not in _SCALARS:
        return isinstance(x, _Nameless)
    if x != x:
        raise ValueError("NaN does not have reflexive equality")
    return True


def _children(x: Any, *, ordered: bool = True) -> tuple[tuple[str, ...] | None, Collection[Any]]:
    """Read field names and values together for a container or record."""
    cls = type(x)
    if cls is tuple or cls is list:
        return None, x
    if cls is dict:
        for key in x:
            if type(key) is not str:
                raise TypeError("nominal records require string dictionary keys. "
                                "To rename keys, use a list of (key, value) pairs")
        if not ordered:
            return None, x.values()
        # A single sort fixes both first-use numbering and reconstruction.
        keys = tuple(sorted(x))
        return keys, tuple(map(x.__getitem__, keys))
    if is_dataclass(x) and not isinstance(x, type):
        names = _record_fields(cls, check_init=True)
        return names, tuple(getattr(x, name) for name in names)
    hint = "Store the relevant fields in a string-keyed dict or a frozen dataclass"
    if isinstance(x, (set, frozenset)):
        hint = "Use a list or tuple in a meaningful order. Order affects matching"
    raise TypeError(f"unsupported nominal data {cls.__qualname__!r}. {hint}")


def _rebuild(x: Any, names: tuple[str, ...] | None, children: tuple | None) -> Any:
    """Put transformed children back into the original kind of container."""
    if children is None:
        return x
    if names is None:
        return type(x)(children)  # list or tuple
    if type(x) is dict:
        # Children arrived in sorted order. Preserve the user's iteration order.
        result = x.copy()
        result.update(zip(names, children))
        return result
    return _rebuild_record(type(x), dict(zip(names, children)))


def _rebuild_record(cls: type, values: dict[str, Any]) -> Any:
    """Every field is an init field and is supplied by this walk."""
    result = cls(**values)
    # Rebuilding a record must not silently change the data being matched.
    # For example, a __post_init__ that regenerates a name breaks identity.
    if any(getattr(result, k) is not v for k, v in values.items()):
        raise TypeError("dataclass constructors must retain the supplied fields")
    return result


def _enter(path: set[int], key: int) -> None:
    """Track active ancestors only. A failed walk discards its whole path."""
    if key in path:
        raise ValueError("cyclic data is unsupported, use names for graph edges")
    path.add(key)


def _check_sort(sort: str | None) -> None:
    if sort is not None:
        _require_sort(sort)


@dataclass(slots=True, eq=False)
class _Scope:
    """Reusable work for one binding environment, local to a single call."""

    depth: int = 0
    # Each shared node (object id) and inserted callback argument (Name)
    # needs transforming only once within this scope.
    done: dict[int | Name, Any] = field(default_factory=dict)
    action: Callable | None = None
    incoming: Callable | None = None

    def child(self):
        return _Scope(self.depth + 1)


def _fold(value, *, select, bind, finish=_rebuild, share=True, reuse=False, scope_type=Nom):
    """Walk ordinary data once, letting each operation define binding.

    select always handles a Name. For other values, NotImplemented asks
    to descend. bind handles Abs and the chosen scope type (Nom, or Scope
    for de Bruijn operations). finish takes the original node, its field
    names (if any) and the transformed children.
    share caches completed results within one scope. Switch it off to
    visit every occurrence. reuse lets a rewrite return a container as
    is when every child was returned unchanged.
    """
    path: set[int] = set()

    def visit(x, scope):
        key = id(x)
        if share and key in scope.done:
            return scope.done[key]
        # Check cycles before invoking a rule, even if a rule has just
        # introduced a back edge in a previously valid list.
        _enter(path, key)
        try:
            if (result := select(x, scope)) is not NotImplemented:
                return result
            if type(x) is Abs or type(x) is scope_type:
                result = yield from bind(x, scope)
            elif _constant(x):
                return finish(x, None, None)
            else:
                names, children = _children(x)
                results = []
                for child in children:
                    # A name has no children, so the selection rule completes its visit.
                    item = select(child, scope) if type(child) is Name else (yield child, scope)
                    results.append(item)
                unchanged = reuse and all(map(is_, children, results))
                result = x if unchanged else finish(x, names, tuple(results))
            if share:
                scope.done[key] = result
            return result
        finally:
            path.remove(key)

    return _run(visit, value, _Scope())


def _declarations(x):
    return (x._name,) if type(x) is Abs else x._names


def _save(table, names):
    """Remember only previous entries that this binder can shadow."""
    return {n: table[n] for n in names if n in table} if table else {}


def _leave(table, names, saved):
    """Remove only new entries. Updating old ones preserves first-use order."""
    # Saved keys are still present. If they account for the whole table
    # there is nothing to remove, even for a long list of unused names.
    if len(table) > len(saved):
        for name in names:
            if name not in saved:
                table.pop(name, None)
    table.update(saved)


def _rebind(x, names, body):
    return Abs(names[0], body) if type(x) is Abs else Nom(names, body)


@dataclass(frozen=True, slots=True, eq=False)
class _RecordType:
    """Keep the class alive in a key and ignore its metaclass's equality and hash."""

    cls: type

    def __hash__(self):
        return id(self.cls)

    def __eq__(self, other):
        return isinstance(other, _RecordType) and self.cls is other.cls


def _pattern(value: object, free: dict[Name, int] | None, sort: str | None = None) -> tuple:
    """Number distinct subexpressions in order of first completion.

    Store a fixed name directly in its parent. Every other child is
    represented by its row number. A name can never equal an integer.
    Equal subexpressions get the same number whether the Python objects
    are shared or separate. The last row describes the root. All rows are
    shallow, so comparing and hashing keys is safe even for deep binders.
    With free=None every free name keeps its identity. Pass an empty
    dictionary to number the movable ones, recording each name's first
    position in that dictionary. Orbit rules can use the index directly.
    """
    _check_sort(sort)
    # setdefault gives a repeated row its original number, even when
    # reached through a different field.
    rows: dict[tuple, int] = {}
    env: dict[Name, tuple[int, dict[Name, int]]] = {}

    def select(x, scope):
        if type(x) is not Name:
            if _opaque_facts(x):
                raise _unknown_function()
            return NotImplemented
        if x in env:
            level, slots = env[x]
            row = ("bound", scope.depth - level, x.sort, slots.setdefault(x, len(slots)))
        elif free is not None and (sort is None or x.sort == sort):
            row = ("variable", x.sort, free.setdefault(x, len(free)))
        else:
            return x
        return rows.setdefault(row, len(rows))

    def bind(x, scope):
        names = _declarations(x)
        saved = _save(env, names)
        # Number the private names by first use, ignoring declaration
        # order and unused names. Each scope starts its own numbering.
        level = scope.depth, {}
        for name in names:
            env[name] = level
        body = yield x._body, scope.child()
        _leave(env, names, saved)
        row = (Abs, x._name.sort, body) if type(x) is Abs else (Nom, body)
        return rows.setdefault(row, len(rows))

    def finish(x, names, edges):
        # A scalar contributes its value. Only dictionaries need explicit field names.
        content = x if edges is None else edges
        cls = type(x)
        tag = cls if type(cls) is type or type(cls) is _Primitive else _RecordType(cls)
        row = (dict, names, content) if cls is dict else (tag, content)
        return rows.setdefault(row, len(rows))

    root = _fold(value, select=select, bind=bind, finish=finish)
    # A bare fixed name has no parent to carry it.
    return tuple(rows) if rows else (root,)


def _describe(value: object, *, sort: str | None = None) -> tuple[tuple, tuple[Name, ...]]:
    """An orbit pattern with its free names in first-use order."""
    free: dict[Name, int] = {}
    # Computing the pattern fills the index before we read its keys.
    return _pattern(value, free, sort), tuple(free)


def _siblings(children, tally):
    """Combine repeated references without comparing their contents.

    Keep first-visit order so freshen assigns names consistently. Work in
    small batches to bound temporary storage even on very wide lists.
    Only free_counts needs to increment a repeated child's multiplicity.
    """
    group = {}
    for child in children:
        key = id(child)
        if (previous := group.get(key)) is None:
            group[key] = child, 1
            if len(group) == 32:
                yield from group.values()
                group.clear()
        elif tally:
            group[key] = child, previous[1] + 1
            del previous  # Do not retain an obsolete pair at each suspended level.
    yield from group.values()


def _free(value, *, sort=None, only=None, ordered=False, allow_unknown=False, tally=False):
    """Collect free names. Only free_counts needs exact path multiplicities.

    Repeated children in one scope contribute their weight in a single
    visit. A binder cancels just its body's uses. For sharing across
    branches, save the contribution of one copy on its second visit,
    before the enclosing binders act.
    """
    _check_sort(sort)

    def count_leaf(x, counts, weight):
        """Handle names and constants without suspending the parent."""
        if type(x) is not Name:
            return _constant(x)
        if (sort is None or x.sort == sort) and (only is None or x in only):
            counts[x] = counts.get(x, 0) + weight if tally else 1
        return True

    counts: dict[Name, int] = {}
    if count_leaf(value, counts, 1):
        return counts, False

    path: set[int] = set()
    memo: dict[int, dict[Name, int] | None] = {}
    visits = 0
    known_fresh = set()
    unknown = False

    def add(counts, contribution, weight):
        for n, count in contribution.items():
            prior = counts.get(n, 0)
            counts[n] = prior + count * weight if tally else prior or count

    def visit(x, outer, weight):
        nonlocal unknown, visits
        if (facts := _opaque_facts(x)) is not None:
            if only is None and sort not in facts.sorts:
                if not allow_unknown:
                    raise _unknown_function()
                unknown = True
            elif only is not None and facts not in known_fresh:
                # Cache only complete answers, which hold across all binders.
                missing = only if facts is _ORIGIN else [n for n in only if not facts.excludes(n)]
                if not missing:
                    known_fresh.add(facts)
                # Zero marks a possible use. A visible use settles the
                # question and a binder cancels it.
                for n in missing:
                    outer.setdefault(n, 0)
            return

        key = id(x)
        if key not in memo:
            counts, child_weight = outer, weight
        elif (saved := memo[key]) is None:
            # Measure one copy before scaling it for this parent.
            counts, child_weight = {}, 1
        else:
            return add(outer, saved, weight)
        start = visits
        _enter(path, key)
        if type(x) is Abs or type(x) is Nom:
            visits += 1
            names = _declarations(x)
            before = _save(counts, names)
            if not count_leaf(x._body, counts, child_weight):
                yield x._body, counts, child_weight
            _leave(counts, names, before)
        else:
            children = _children(x, ordered=ordered)[1]
            for child, copies in _siblings(children, tally):
                visits += 1
                copies *= child_weight
                if not count_leaf(child, counts, copies):
                    yield child, counts, copies
        path.remove(key)

        if counts is not outer:
            memo[key] = counts
            add(outer, counts, weight)
        elif visits - start > 16:
            # A wide list of tiny records should not need a cache entry
            # per record. Only remember walks costly enough to warrant one.
            memo[key] = None

    _run(visit, value, counts, 1)
    return counts, unknown


def support(value: object, *, sort: str | None = None) -> frozenset[Name]:
    """Return all free names, or only those of the requested sort.

    A name bound in one branch can still occur freely in another. For
    example, support((Abs(x, x), x)) contains x. The traversal collects
    free names directly without constructing a structural comparison key.
    An arbitrary function has unknown support. For a declared function,
    this reports the supplied support, which can include redundant names.
    """
    return frozenset(_free(value, sort=sort)[0])


def free_counts(value: object, *, sort: str | None = None) -> dict[Name, int]:
    """Count free occurrences of each name, optionally in one sort.

    The keys are exactly the names in support(value, sort=sort). Each
    path to a shared subtree contributes separately. For functions this
    counts explicit captures or declared dependencies. It cannot tell
    how often the code uses them when called.
    """
    return _free(value, sort=sort, tally=True)[0]


def _used_locals(value: object, order: dict[Name, int]) -> list[Name]:
    """Distribution needs a definite answer for each local in declaration order."""
    counts, _ = _free(value, only=order)
    if 0 in counts.values():
        raise _unknown_function()
    return sorted(counts, key=order.__getitem__)


def _fresh_for_all(names: Collection[Name], value: object) -> bool:
    """One visible use refutes freshness, even if other uses are unknown."""
    if not names:
        return True
    counts, _ = _free(value, only=names)
    if counts and not any(counts.values()):
        raise _unknown_function()
    return not counts


def fresh_for(name: Name, value: object) -> bool:
    """Whether name is absent from the free names of value.

    For example, x is fresh for Abs(x, x) because the x in the body is bound.
    An inserted callback can be known to avoid a particular fresh binder
    even when its other dependencies are unknown. Raise TypeError if the
    available information cannot settle the question.
    """
    return _fresh_for_all((_require_name(name),), value)


def apart(left: object, right: object, *, sort: str | None = None) -> bool:
    """Whether the two supports are disjoint, optionally in just one sort."""
    return support(left, sort=sort).isdisjoint(support(right, sort=sort))


def filter_apart(names: Iterable[Name], values: Iterable[T]) -> list[T]:
    """Keep only elements with no free occurrence of any of the given names.

    This implements list restriction. A match drops the entire element.
    A bound occurrence inside an element is harmless.
    """
    hidden = set(map(_require_name, names))
    return [x for x in values if _fresh_for_all(hidden, x)] if hidden else list(values)


def point_at(name: Name, values: Iterable[T]) -> list[T]:
    """Move the first element mentioning name freely to the front.

    Keep every other item in order, including later matches. Raise
    LookupError if no item mentions the name.
    """
    target = (_require_name(name),)
    items = list(values)
    for index, item in enumerate(items):
        if not _fresh_for_all(target, item):
            items.insert(0, items.pop(index))
            return items
    raise LookupError("no item contains the given free name")


def freshen(value: T, *, sort: str | None = None) -> Nom[T]:
    """Make free names private, keeping any unselected sorts public.

    Use freshen(value).open() to get one consistently renamed copy. The
    returned locals follow first occurrence order, as in orbit matching.
    """
    names, _ = _free(value, ordered=True, sort=sort)
    return Nom(names, value)


def alpha_key(value: object) -> tuple:
    """Return a hashable snapshot up to renaming bound names.

    Use this as an in-memory dictionary key when free identities matter.
    Recompute the key after editing mutable input data.
    """
    return _pattern(value, None)


def orbit_key(value: object, *, sort: str | None = None) -> tuple:
    """A key up to permuting free names of all sorts or one selected sort.

    The key preserves sorts and repeated uses. For distinct names x and y
    of one sort, (x, y) and (y, x) share a key, while (x, x) has another.
    """
    return _pattern(value, {}, sort)


def alpha_eq(left: object, right: object) -> bool:
    """Compare structure up to renaming bound names only.

    For distinct x and y of one sort, Abs(x, x) and Abs(y, y) agree.
    Abs(x, y) differs from both because its result is the free name y.
    Field values and scalar types matter. For example True and 1 differ
    here even though Python's ordinary equality identifies them.
    """
    return alpha_key(left) == alpha_key(right)


def unify(left: object, right: object, *, sort: str | None = None) -> Permutation | None:
    """Find p with alpha_eq(p.apply(left), right), or return None.

    The witness can exchange free names of the same sort. Supply sort
    to hold every other free name fixed. Use substitute when a variable
    should stand for a whole expression.
    """
    x, xs = _describe(left, sort=sort)
    y, ys = _describe(right, sort=sort)
    if x != y:
        return None
    del x, y  # Release both structural keys before constructing the permutation.
    # The same pattern of first and repeated uses fixes exactly one pairing
    # on the two supports. Complete it to a permutation on all names.
    return Permutation.from_partial(dict(zip(xs, ys)))


def unify_prefix(prefix: list | tuple, sequence: list | tuple, *,
                 newest_first: bool = False, sort: str | None = None) -> Permutation | None:
    """Match the earliest part of a sequence with one consistent permutation.

    With newest_first=True both inputs use newest-first storage, as in
    a transaction history. The earliest entries then lie at the end.
    The empty prefix always matches. Lists and tuples are interchangeable
    at the outer level, and nested container types still matter.
    """
    if type(prefix) not in (tuple, list) or type(sequence) not in (tuple, list):
        raise TypeError("prefix and sequence must be lists or tuples")
    if type(newest_first) is not bool:
        raise TypeError("newest_first must be a bool")
    # An empty prefix must match an empty slice even when reading from the end.
    part = sequence[-len(prefix):] if newest_first and prefix else sequence[:len(prefix)]
    return unify(tuple(prefix), tuple(part), sort=sort)


def _map(value, renaming, function):
    """Apply a uniform change to every occurrence, including declarations.

    A permutation moves a name in exactly the same way on either side of
    a binder. Likewise, recording a fresh name on an incoming callback
    never changes the binding structure. Neither needs a substitution.
    """
    def select(x, scope):
        if type(x) is Name:
            return renaming.get(x, x)
        return function(x) if _opaque_facts(x) else NotImplemented

    def bind(x, scope):
        body = yield x._body, scope
        return _rebind(x, tuple(renaming.get(n, n) for n in _declarations(x)), body)

    return _fold(value, select=select, bind=bind)


def transform(value: Any, *, replacements: dict[Name, Any] | None = None,
              variable: Variable | None = None, require_complete: bool = False,
              fresh_binders: bool = False) -> Any:
    """Substitute free variables or prepare fresh scopes for a rewrite.

    bound tracks the current spelling of each local variable. Its presence
    also blocks substitution at uses of that variable. Abs.instantiate
    requires complete substitution because it removes a binder.
    """
    bound: dict[Name, Name] = {}
    substitutions = {} if replacements is None else replacements
    if variable is not None and not callable(variable):
        raise TypeError("variable must be a callable that returns a Name or None")
    avoid: set[Name] = set()
    opaque_targets: set[Name] = set()
    shadowed: set[Name] = set()

    for n, replacement in substitutions.items():
        _require_name(n)
        names, unknown = _free(replacement, allow_unknown=True)
        if unknown:
            opaque_targets.add(n)
        avoid.update(names)

    # A bare name has no binders. Still validate every replacement above.
    if variable is None and type(value) is Name:
        return substitutions.get(value, value)

    # Incoming opaque code may use any name. Otherwise only an actual
    # clash with a free name in a replacement needs a new spelling.
    rename_all = fresh_binders or bool(opaque_targets)

    def insert(key: Name, scope: _Scope):
        if not bound or key not in opaque_targets:
            return substitutions[key]
        # All current parameters are fresh for the incoming function.
        # Remember this on the inserted occurrence so the next instantiate
        # can use it. Repeated slots in this scope share one argument.
        if key not in scope.done:
            if scope.incoming is None:
                scope.incoming = _transport(fresh=frozenset(bound.values()) | shadowed)
            scope.done[key] = _map(substitutions[key], {}, scope.incoming)
        return scope.done[key]

    def bind(x, scope):
        old = _declarations(x)
        new = tuple(a.fresh() if rename_all or a in avoid else a for a in old)
        saved = _save(bound, old)
        # An inner binder takes over all uses of its old token. Any
        # freshly allocated outer spelling it hides is thus absent even
        # from opaque code already present in the template.
        if saved:
            hidden = [b for a, b in saved.items() if a is not b]
            shadowed.update(hidden)
        bound.update(zip(old, new))
        body = yield x._body, scope.child()
        if saved:
            shadowed.difference_update(hidden)
        _leave(bound, old, saved)
        return _rebind(x, new, body)

    def select(x, scope):
        # A recogniser can replace a complete node, including a wrapped
        # variable. It never sees a binder, or the inside of a replacement.
        if variable is not None and substitutions and type(x) is not Abs and type(x) is not Nom:
            key = variable(x)
            if key is not None and _require_name(key) in substitutions and key not in bound:
                return insert(key, scope)
        if type(x) is Name:
            if x in substitutions and x not in bound:
                if variable is None:
                    return insert(x, scope)
                # A custom recogniser may ignore a label, but removing an
                # abstraction must never let its parameter escape.
                if require_complete:
                    raise CaptureError("variable recogniser missed a bound occurrence")
            return bound.get(x, x)
        if (facts := _opaque_facts(x)) is not None:
            # Existing code could refer to any unshadowed target
            # unless a declaration or a prior insertion rules it out.
            if fresh_binders or any(n not in bound and not facts.excludes(n) for n in substitutions):
                raise _unknown_function()
            # Sibling functions share the same action and its inverse.
            if scope.action is None:
                scope.action = _transport(Permutation.from_partial(bound),
                                          binders=bound, fresh=frozenset(shadowed))
            return scope.action(x)
        return NotImplemented

    return _fold(value, select=select, bind=bind, share=not fresh_binders)


def rewrite(value: object, target: type | tuple[type, ...], fn: Callable[[Any], Any]) -> Any:
    """Apply a top-down rule to nodes of the given exact type or types.

    Return NotImplemented to descend into a matching node. Otherwise the
    result must belong to one of the selected types and replaces the whole
    node. Leave the input unchanged. Inserted data is never visited again.

    The rule sees freshly opened bodies so names supplied from outside
    remain free. To preserve an existing bound occurrence, reuse the name
    received by the rule. Dictionary keys and display hints stay fixed.
    """
    targets = target if type(target) is tuple else (target,)
    if not targets or not all(isinstance(cls, type) for cls in targets):
        raise TypeError("expected a type or a nonempty tuple of types")
    # Class equality may be overloaded. The rule requests exact types.
    target_ids = {id(cls) for cls in targets}
    if not callable(fn):
        raise TypeError("expected a callable rewrite rule")
    # One pass both validates the complete input (even a subtree a rule
    # will discard) and freshens all binders. Repeatedly opening each
    # nested binder during descent would copy a deep body at every level.
    prepared = transform(value, fresh_binders=True)

    def select(node, scope):
        if id(type(node)) not in target_ids or (result := fn(node)) is NotImplemented:
            return node if type(node) is Name else NotImplemented
        if id(type(result)) not in target_ids:
            raise TypeError("rewrite must return a selected type or NotImplemented")
        support(result)  # Reject cycles, NaN and unsupported data.
        return result

    def bind(x, scope):
        body = yield x._body, scope
        return x if body is x._body else _rebind(x, _declarations(x), body)

    # Preparation already copied the input. Rules still see every occurrence.
    return _fold(prepared, select=select, bind=bind, share=False, reuse=True)


def fixed_point(value: T, step: Callable[[T], T], *, max_steps: int = 100) -> T:
    """Apply step until two successive values are alpha-equivalent.

    Use a step that never mutates its input. The final comparison counts
    towards the budget. A nonconvergent rule raises RuntimeError after
    exactly max_steps calls, even when it keeps generating fresh names.
    """
    if type(max_steps) is not int:
        raise TypeError("max_steps must be an integer")
    if max_steps < 1:
        raise ValueError("max_steps must be positive")
    key = alpha_key(value)
    for _ in range(max_steps):
        result = step(value)
        next_key = alpha_key(result)
        if next_key == key:
            return value
        value, key = result, next_key
    raise RuntimeError(f"no fixed point after {max_steps} steps")


def substitute_many(value: object, replacements: Mapping[Name, Any], *,
                    variable: Variable | None = None) -> Any:
    """Simultaneously replace free occurrences without capture.

    By default variables are bare Name objects. A custom recogniser receives
    a candidate node and returns its Name to replace the whole node, or
    None to descend into its children. A matching occurrence under a binder
    for that name is protected. Use a pure recogniser. The traversal may
    reuse the result for a shared subtree in the same scope.

    Replacements do not affect one another. For distinct x, y and z, applying
    {x: y, y: z} to (x, y) produces (y, z) in one pass.

    A replacement may itself contain a pure Python function. Inserting it
    freshens enclosing binders if its dependencies are unknown. A wrapper
    remembers that these particular binders are fresh for the callback.
    When passing existing opaque code, each target must be shadowed or
    known fresh for it.
    Use closure with explicit captures to substitute into a function.
    """
    # Snapshot the caller’s mapping before invoking a variable recogniser.
    return transform(value, replacements=dict(_mapping(replacements)), variable=variable)


def substitute(value: object, name: Name, replacement: object, *,
               variable: Variable | None = None) -> Any:
    """Replace free uses of name, renaming inner binders to avoid capture.

    For distinct x and y, replacing x with y in Abs(y, x) leaves the
    inserted y free. A fresh parameter keeps the two roles separate.
    Pass variable as in substitute_many to recognise wrapped variables.
    """
    return transform(value, replacements={_require_name(name): replacement}, variable=variable)
