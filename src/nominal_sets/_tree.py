"""Structural operations on finite trees of nominal data.

_pattern numbers the edges used in comparison and matching. _fold
rebuilds containers for substitution, permutation and rewriting.
Each operation decides how to enter a binder and rejects cycles.
_free counts free uses in a single walk for ordinary trees. When many
large subtrees overlap, _graph_free counts paths through shared nodes.

Compare substitution and matching in Murdoch J. Gabbay’s Haskell package.
https://github.com/bellissimogiorno/nominal/blob/master/src/Language/Nominal/Sub.hs
https://github.com/bellissimogiorno/nominal/blob/master/src/Language/Nominal/Unify.hs

Build a syntax tree in ../../docs/CORE.md#bring-your-own-syntax
https://github.com/bellissimogiorno/nominal-sets/blob/main/docs/CORE.md#bring-your-own-syntax
"""
from __future__ import annotations

from collections.abc import Callable, Collection, Generator, Iterable, Mapping
from dataclasses import dataclass, field, fields, is_dataclass
from itertools import chain
from operator import is_, itemgetter
from typing import Any, TypeVar

from ._core import (
    Abs, CaptureError, Name, Nom, Permutation, _Nameless, _Primitive,
    _mapping, _record_fields, _require_name, _require_sort, _restore,
)
from .functions import _Action, _CAPTURE_HINT, _Coordinates, _ORIGIN, _transport

# Count directly into a plain dict. Counter would require a full copy
# to preserve KeyError for a missing name. Keep a portable implementation.
try:
    from _collections import _count_elements
except ImportError:
    def _count_elements(counts, items):
        for item in items:
            counts[item] = counts.get(item, 0) + 1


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


def _head(term, budget, application, abstraction, apply, *, projection=(), pair=(), limit):
    """Reduce head applications, optionally allowing projections on pairs.

    For (f u) v, save the outer call and then the inner one. A lambda
    consumes the inner call first. Each language supplies its own beta
    rule. Neither arguments nor unselected fields are reduced here.
    """
    frames = []
    while True:
        # A visible beta step needs no stack. Keep subclasses on the
        # general path, where we read each field in the original order.
        while type(term) is application and type(term.function) is abstraction:
            if not budget:
                raise RuntimeError(limit)
            term = apply(term.function, term)
            budget -= 1

        pending = len(frames)
        head = term
        while True:
            while isinstance(head, application):
                frames.append(head)
                head = head.function
            if not isinstance(head, projection):
                break
            frames.append(head)
            head = head.pair
        if not frames:
            return term

        op = frames[-1]
        call = isinstance(op, application)
        if not isinstance(head, abstraction if call else pair):
            # The calls just inspected are intact inside term. Rebuild
            # only the operations pending from previous contractions.
            for i in range(pending - 1, -1, -1):
                op = frames[i]
                if isinstance(op, application):
                    term = application(term, op.argument)
                else:
                    term = projection(op.side, term)
            return term
        if not budget:
            raise RuntimeError(limit)
        frames.pop()
        budget -= 1
        if call:
            term = apply(head, op)
        else:
            term = head.left if op.side == "fst" else head.right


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
        if not isinstance(x, _Nameless):
            return False
        if cls.__base__ is _Nameless:
            return True
        # A validator may override validate. Treating extra fields as
        # part of a constant could let a private name escape its scope.
        for base in cls.__mro__:
            if base.__base__ is _Nameless:
                if fields(cls) == fields(base) and not getattr(x, "__dict__", None):
                    return True
                break
            if vars(base).get("__slots__"):
                break
        raise TypeError("A validator subclass cannot change the stored fields. "
                        "Wrap the validator in a frozen dataclass to add fields.")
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
        # itemgetter returns a tuple for two or more fields.
        if len(keys) > 1:
            return keys, itemgetter(*keys)(x)
        return keys, tuple(x.values())
    if is_dataclass(x) and not isinstance(x, type):
        names = _record_fields(cls, check_init=True)
        return names, tuple(getattr(x, name) for name in names)
    hint = "Store the relevant fields in a string-keyed dict or a frozen dataclass"
    if isinstance(x, (set, frozenset)):
        hint = "Use a list or tuple in a meaningful order. Order affects matching"
    raise TypeError(f"unsupported nominal data {cls.__qualname__!r}. {hint}")


def _rebuild(x: Any, names: tuple[str, ...] | None, children: tuple) -> Any:
    """Put transformed children back into the original kind of container."""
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


_CYCLE = "cyclic data is unsupported, use names for graph edges"


def _enter(path: set[int], key: int) -> None:
    """Track active ancestors only. A failed walk discards its whole path."""
    if key in path:
        raise ValueError(_CYCLE)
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


def _fold(value, *, select, bind=None, renaming=None, share=True, reuse=False,
          scope_type=Nom, names_only=False):
    """Walk ordinary data once, letting each operation define binding.

    select always handles a Name. For other values, NotImplemented asks
    to descend. With names_only, call select only on names and callables.
    bind handles Abs and the chosen scope type (Nom, or Scope
    for de Bruijn operations). With a uniform renaming every binder
    has the same action, so a single layer needs no suspended visitor.
    Rebuild other containers using the transformed children and the
    original field names.
    share caches completed results within one scope. Switch it off to
    visit every occurrence. reuse lets a rewrite return a container as
    is when every child was returned unchanged.
    """
    path: set[int] = set()

    def visit(x, scope, direct=None):
        key = id(x)
        if share and key in scope.done:
            return scope.done[key]
        # Check cycles before invoking a rule, even if a rule has just
        # introduced a back edge in a previously valid list.
        _enter(path, key)
        try:
            cls = type(x)
            if not names_only or cls is Name or callable(x):
                if (result := select(x, scope)) is not NotImplemented:
                    return result
            if cls is Abs or cls is scope_type:
                if bind is not None:
                    result = yield from bind(x, scope)
                else:
                    child = x._body
                    if type(child) is Name:
                        item = renaming.get(child, child)
                    elif type(child) is Abs or type(child) is Nom:
                        item = yield from _rename_prefix(child, scope, renaming)
                    else:
                        item = yield child, scope
                    result = _rename_layer(x, item, renaming)
            else:
                if cls is tuple or cls is list:
                    names, children = None, x
                elif _constant(x):
                    return x
                else:
                    names, children = _children(x)
                results = []
                for child in children:
                    # Leaves cannot share a back edge. Handle them in the
                    # parent without allocating a suspended visitor per field.
                    cls = type(child)
                    if cls is Name:
                        item = select(child, scope)
                    elif cls is str or cls is int or cls is bool or child is None:
                        item = child if names_only else select(child, scope)
                        if item is NotImplemented:
                            item = child
                    elif direct is not None:
                        item = yield from direct(child, scope)
                    else:
                        item = yield child, scope
                    results.append(item)
                unchanged = reuse and all(map(is_, children, results))
                result = x if unchanged else _rebuild(x, names, tuple(results))
            if share:
                scope.done[key] = result
            return result
        finally:
            path.remove(key)

    def step(x, scope):
        # Handle one level of children directly. A child receives no direct
        # visitor, so deeper requests always go back to the explicit stack.
        return visit(x, scope, visit)

    return _run(step, value, _Scope())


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


def _enter_binders(item, env, depth):
    """Follow a single path of declarations, saving their undo records.

    Only the outermost binder has siblings, so intermediate binders
    need neither a frame nor a cache of completed subtrees.
    """
    trail = []
    chain = None
    while True:
        if type(item) is Abs:
            before = env.get(item._name)
            env[item._name] = depth, None
        else:
            # Number locals by first use, ignoring declaration order
            # and unused names. Each Nom starts its own numbering.
            before = _save(env, item._names)
            level = depth, {}
            for name in item._names:
                env[name] = level
        trail.append((item, before))
        depth += 1
        item = item._body
        if type(item) is not Abs and type(item) is not Nom:
            return item, depth, trail
        if chain is None:
            chain = set()
        _enter(chain, id(item))


def _pattern_tag(cls):
    return cls if type(cls) is type or type(cls) is _Primitive else _RecordType(cls)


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
    if free is not None and _name_sequence(value):
        # Variable rows come first, in order of first occurrence. Their
        # row numbers are exactly the indices in the free-name table.
        # A name whose sort is fixed appears directly in the edge vector.
        edges = tuple(free.setdefault(n, len(free)) if sort is None or n.sort == sort else n
                      for n in value)
        variables = tuple(("variable", n.sort, i) for n, i in free.items())
        return variables + ((type(value), edges),)

    # setdefault gives a repeated row its original number, even when
    # reached through a different field.
    rows: dict[tuple, int] = {}
    # An Abs has exactly one possible slot. Only a Nom needs a numbering table.
    env: dict[Name, tuple[int, dict[Name, int] | None]] = {}

    # Number edges in place. Every entry of the stack saves an unfinished
    # row and its remaining children. Binding scopes save the declarations
    # to restore and the cache belonging to the enclosing scope.
    stack = []
    path = set()
    depth = 0
    done = {}
    children = iter((value,))
    previous = None
    edges = []
    while True:
        for x in children:
            # A repeated field has the same edge even when the field
            # itself is an entire subtree. Never call user equality.
            if x is previous and edges:
                edges.append(edges[-1])
                continue
            previous = x
            cls = type(x)
            if cls is Name:
                if (binding := env.get(x)) is not None:
                    level, slots = binding
                    slot = 0 if slots is None else slots.setdefault(x, len(slots))
                    row = ("bound", depth - level, x.sort, slot)
                elif free is not None and (sort is None or x.sort == sort):
                    row = ("variable", x.sort, free.setdefault(x, len(free)))
                else:
                    edges.append(x)
                    continue
                edges.append(rows.setdefault(row, len(rows)))
                continue
            if cls is int or cls is str or cls is bool or x is None:
                edges.append(rows.setdefault((cls, x), len(rows)))
                continue
            key = id(x)
            if key in done:
                edges.append(done[key])
                continue
            if cls is Abs or cls is Nom:
                # Equal declarations over a shared body have the same
                # pattern in this scope. Cache the row by declaration
                # first, then by identity on subsequent occurrences.
                cache = (x._name if cls is Abs else x._names, id(x._body))
                if cache in done:
                    done[key] = done[cache]
                    edges.append(done[key])
                    continue
                _enter(path, key)
                item, depth, trail = _enter_binders(x, env, depth)
                # A sequence body can be completed in this same frame.
                # Any cycle must revisit the binder or another field.
                kind = type(item)
                if kind is tuple or kind is list:
                    items, sequence = item, kind
                else:
                    items, sequence = (item,), None
                state = done, cache, trail, sequence
                done = {}
            else:
                if cls is list or cls is tuple:
                    _enter(path, key)
                    state, items = None, x
                else:
                    if callable(x) and _opaque_facts(x):
                        raise _unknown_function()
                    if _constant(x):
                        edges.append(rows.setdefault((_pattern_tag(cls), x), len(rows)))
                        continue
                    _enter(path, key)
                    state, items = _children(x)

            # Suspend this row until the child is complete.
            stack.append((x, children, edges, state))
            children = iter(items)
            edges = []
            break
        else:
            if not stack:
                # A bare fixed name has no parent to carry it.
                return tuple(rows) if rows else (edges[0],)
            result = edges
            x, children, edges, state = stack.pop()
            previous = x
            key = id(x)
            path.remove(key)
            cls = type(x)
            if cls is Abs or cls is Nom:
                done, cache, trail, sequence = state
                body = rows.setdefault((sequence, tuple(result)), len(rows)) if sequence else result[0]
                for item, before in reversed(trail):
                    depth -= 1
                    if type(item) is Abs:
                        _restore(env, item._name, before)
                        row = Abs, item._name.sort, body
                    else:
                        _leave(env, item._names, before)
                        row = Nom, body
                    body = rows.setdefault(row, len(rows))
                done[cache] = body
            else:
                # Only a dictionary needs to record its field names.
                row = (dict, state, tuple(result)) if cls is dict else (_pattern_tag(cls), tuple(result))
                body = done[key] = rows.setdefault(row, len(rows))
            edges.append(body)


def _describe(value: object, *, sort: str | None = None) -> tuple[tuple, tuple[Name, ...]]:
    """An orbit pattern with its free names in first-use order."""
    free: dict[Name, int] = {}
    # Computing the pattern fills the index before we read its keys.
    return _pattern(value, free, sort), tuple(free)


def _same_reference(items):
    """Check a nonempty sequence without invoking user equality."""
    first = items[0]
    if len(items) == 2:
        return first is items[1]
    for item in items:
        if item is not first:
            return False
    return True


def _siblings(items, tally):
    """Combine repeated subtrees by identity, preserving first-use order.

    A pair or triple needs no suspended generator or dictionary.
    Only free_counts requires the exact multiplicity of a repeated child.
    """
    size = len(items)
    if size == 3:
        a, b, c = items
        if a is c:
            if a is b:
                return iter(((a, 3 if tally else 1),))
            return iter(((a, 2 if tally else 1), (b, 1)))
        if b is c:
            return iter(((a, 1), (b, 2 if tally else 1)))
        if a is b:
            return iter(((a, 2 if tally else 1), (c, 1)))
        return iter(((a, 1), (b, 1), (c, 1)))
    if size == 2:
        a, b = items
        if a is b:
            return iter(((a, 2 if tally else 1),))
        return iter(((a, 1), (b, 1)))
    if size == 1:
        return iter(((next(iter(items)), 1),))
    if not size:
        return iter(())
    return _batches(items, tally)


def _batches(items, tally):
    """Combine even nonadjacent aliases with space for just 32 distinct children."""
    group = {}
    previous = None
    for child in items:
        if not tally:
            if child is previous:
                continue
            previous = child
        key = id(child)
        if key in group:
            if tally:
                group[key][1] += 1
        else:
            group[key] = [child, 1] if tally else (child, 1)
            if len(group) == 32:
                yield from group.values()
                group.clear()
    yield from group.values()


def _scan_fields(row, output, budget, local=None, bound=None, previous=None):
    """Scan a small scope in source order, charging even nested containers.

    For simple support queries record names immediately. If the scan must
    restart, a second visit cannot change their order. Exact counts and
    filtered queries wait until the entire row succeeds. Only the direct
    scan can skip a repeated name, including on entry to a nested row.
    Each recursive call costs a field, so even cycles exhaust the budget.
    """
    budget -= len(row)
    if budget < 0:
        return None
    for item in row:
        kind = type(item)
        if kind is not Name:
            if kind is list or kind is tuple:
                if len(item) != 1 or type(item[0]) is not Name or not budget:
                    budget = _scan_fields(item, output, budget, local, bound, previous)
                    if budget is None:
                        return None
                    continue
                budget -= 1
                item = item[0]
            elif kind is int or kind is str or kind is bool or item is None or _constant(item):
                continue
            else:
                return None
        if bound is None:
            output.append(item)
        elif item is not previous and item is not local:
            previous = item
            if item not in bound:
                output[item] = 1
    return budget


def _graph_free(value, weight, sort, only, ordered, allow_unknown, tally, membership):
    """Count paths through shared rows. Child rows precede their parents.

    Number each terminal and each shortcut to a previously visited row,
    in source order. An expanded leaf's address consists of the shortcuts
    taken to reach it, followed by the terminal number. A first visit
    stores the negative start of its region for ordering sibling edges.
    Each edge records target, position, certainty and exclusions. The
    last field holds either bound names or a callback's existing facts.
    """
    seen = {}
    projections = {}
    possible = {}
    first = {}
    path = set()
    unknown = False
    hidden = set()
    nodes = []
    stack = []
    edges = []
    step = 0
    children = iter((value,))
    while True:
        for x in children:
            cls = type(x)
            if cls is Name:
                if (sort is None or x.sort == sort) and (only is None or x in only):
                    step += 1
                    first.setdefault(x, step)
                    edges.append((x, step, True, ()))
            elif (cls is not tuple and cls is not list and cls is not Abs
                  and cls is not Nom and _constant(x)):
                continue
            elif (key := id(x)) in seen:
                saved = seen[key]
                if saved is not None:
                    step += 1
                    edges.append((saved[0], step, saved[2], saved[3]))
            elif callable(x) and (facts := _opaque_facts(x)) is not None:
                if only is None and sort not in facts.sorts:
                    if not allow_unknown:
                        raise _unknown_function()
                    unknown = True
                elif only is not None:
                    # Omit the first set of excluded sorts from one row.
                    # Other callbacks can share an unrestricted row.
                    # This bounds the table at two rows, even if every
                    # callback has different freshness guarantees.
                    sorts = facts.sorts
                    if sorts not in possible and any(possible):
                        sorts = frozenset()
                    if sorts not in possible:
                        site = -(step + 1)
                        row = []
                        for n in only:
                            if n.sort in sorts:
                                continue
                            step += 1
                            if n not in first and facts.excludes(n):
                                hidden.add(n)
                            first.setdefault(n, step)
                            row.append((n, step, False, ()))
                        possible[sorts] = len(nodes)
                        nodes.append(row)
                    else:
                        step += 1
                        site = step
                    target = possible[sorts]
                    if nodes[target]:
                        mask = facts if facts.fresh or facts.sorts != sorts else ()
                        edges.append((target, site, True, mask))
            else:
                _enter(path, key)
                stack.append((x, children, edges, step))
                if cls is Abs or cls is Nom:
                    children = iter((x._body,))
                else:
                    items = x if cls is tuple or cls is list else _children(x, ordered=ordered)[1]
                    children = iter(items)
                edges = []
                break
        else:
            if not stack:
                break
            row = edges
            x, children, edges, start = stack.pop()
            path.remove(id(x))
            if not row:
                seen[id(x)] = None
                continue
            bound = ()
            if type(x) is Abs:
                if x._name in first:
                    bound = (x._name,)
            elif type(x) is Nom:
                if len(x._names) == 1:
                    if x._names[0] in first:
                        bound = x._names
                else:
                    # Names first seen later cannot occur in this body.
                    # Share the projection even as it grows on later visits.
                    bound = projections.setdefault(id(x._names), set())
                    if len(bound) < len(x._names) and len(bound) < len(first):
                        bound.update(first.keys() & x._names)
                    if bound and len(row) == 1 and type(row[0][0]) is int:
                        child = nodes[row[0][0]]
                        if len(child) == 1 and child[0][3] is bound:
                            bound = ()  # Already hidden along the only path.
            # A unary declaration can live on its child's edge. Keep
            # another row only if that edge already has a declaration.
            if len(row) == 1 and not (bound and row[0][3]):
                result = row[0]
                if bound:
                    result = result[0], result[1], result[2], bound
            else:
                result = len(nodes), -(start + 1), True, bound
                nodes.append(row)
            if bound:
                for n in bound:
                    if first[n] > start:
                        hidden.add(n)
                # Keep multi-name declarations on a single row, even
                # when many later edges point to the same scope.
                if len(bound) > 1:
                    nodes.append([result])
                    result = len(nodes) - 1, -(start + 1), True, ()
            seen[id(x)] = result
            edges.append(result)

    # If every first occurrence is free, later binders cannot change order.
    if not tally and only is None and not hidden:
        return dict.fromkeys(first, 1), unknown
    del seen, path, projections
    nodes.append(edges)
    return _path_counts(nodes, first, hidden, weight, tally, membership, only), unknown


def _path_counts(nodes, first, hidden, weight, tally, membership, only):
    """Count ordinary paths once. Revisit only the names a binder can affect."""
    counts = dict.fromkeys(first)
    parents = [[] for _ in nodes]
    uses = {}
    ceiling = {}
    shared = {}
    for i, row in enumerate(nodes):
        for j, (child, site, definite, bound) in enumerate(row):
            # For a nonterminal child only its index is needed on descent.
            if type(child) is int:
                row[j] = child
                parents[child].append((i, site, True, bound))
            elif tally or only is not None or child in hidden:
                uses.setdefault(child, []).append((i, site, definite, bound))
            if bound:
                # Project only the names on this callback's row. Keep the
                # original facts on the edge for testing individual paths.
                names = bound
                if type(bound) is _Coordinates:
                    names = [n for n, _, _, _ in nodes[child] if bound.excludes(n)]
                for n in names:
                    if tally or only is not None or n in hidden:
                        if len(names) > 1 and n not in ceiling:
                            shared[n] = i, site
                        elif n in shared:
                            del shared[n]
                        ceiling[n] = i

    pending = {}
    # Names used once in the same row and hidden only by the same
    # declaration follow identical paths. Keep their distinct leaf sites.
    groups = {}
    for n, end in ceiling.items():
        if n in shared and len(uses[n]) == 1:
            row, _, certain, _ = uses[n][0]
            key = shared[n], row, certain, n in hidden
            if key in groups:
                groups[key].append(n)
                continue
            groups[key] = group = [n]
        else:
            group = [n]
        pending.setdefault(end, []).append(group)
    del shared, groups
    # Give the root an incoming edge so it too can be the earliest path.
    parents[-1].append((len(nodes), -1, True, ()))
    order = None
    if hidden and not membership and len(first) > 1:
        order = {p: n for n, p in first.items() if n not in hidden}
    # At the highest row declaring n, paths still pending below count
    # arrivals from outside that region. None can have crossed a binder
    # for n. Combine them with the visible uses calculated from below.
    absent = None if only is not None else 0
    subtotal = [absent] * len(nodes)
    paths = [0] * len(nodes)
    paths[-1] = weight
    for end in reversed(range(len(nodes))):
        for group in pending.pop(end, ()):
            n = group[0]
            # The virtual leaf starts just before its earliest use.
            # Filtered queries reserve zero for a possible opaque use.
            start = uses[n][0][0] - 1
            selected = {} if order is not None and n in hidden else None
            counts_only = tally and only is None and selected is None
            total = counts[n]
            for i in range(start, end + 1):
                if i == start:
                    routes = uses[n]
                    count = 1
                else:
                    count = subtotal[i]
                    subtotal[i] = absent
                    if count == absent:
                        continue
                    routes = parents[i]
                    if paths[i]:
                        total = (total or 0) + count * paths[i]
                if counts_only:
                    for parent, _, _, bound in routes:
                        if parent <= end and n not in bound:
                            subtotal[parent] += count
                    continue
                if not tally:
                    count = bool(count)
                for parent, site, definite, bound in routes:
                    if only is not None and type(bound) is _Coordinates:
                        if bound.excludes(n):
                            continue
                    elif n in bound:
                        continue
                    if selected is not None:
                        target = parent if parent <= end else None
                        if target not in selected or abs(site) < abs(selected[target][0]):
                            selected[target] = site, i
                    if parent <= end:
                        subtotal[parent] = (subtotal[parent] or 0) + (count if definite else 0)
            for member in group:
                counts[member] = total
            if selected is not None and total is not None:
                # Store shared shortcut prefixes only once.
                branch = order
                j = None
                while j != start:
                    site, j = selected[j]
                    if j == start:
                        branch[site] = n
                        for member in group[1:]:
                            branch[uses[member][0][1]] = member
                    elif site > 0:
                        branch = branch.setdefault(site, {})

        for child in nodes[end]:
            if type(child) is int:
                paths[child] = paths[child] + paths[end] if tally else 1
            else:
                n, _, definite, _ = child
                if end > ceiling.get(n, -1):
                    counts[n] = (counts[n] or 0) + (paths[end] if definite else 0)
        paths[end] = 0
        nodes[end] = parents[end] = None
    keys = _path_order(order) if order is not None else first
    return {n: counts[n] if tally else int(bool(counts[n]))
            for n in keys if counts[n] is not None}


def _path_order(order):
    """Visit the terminal after each sequence of shortcut positions."""
    stack = [order]
    while stack:
        branch = stack.pop()
        if type(branch) is Name:
            yield branch
        else:
            stack.extend(branch[i] for i in sorted(branch, reverse=True))


def _free(value, *, sort=None, only=None, ordered=False, allow_unknown=False, tally=False,
          membership=False):
    """Collect free names. Only free_counts needs exact path multiplicities.

    Repeated children in one scope contribute their weight in a single
    visit. Skip uses of names currently bound. If a large branch
    repeats and its contribution was not saved, restart on the shared
    graph. The ordinary walk never builds that graph.
    """
    _check_sort(sort)

    counts: dict[Name, int] = {}
    path: set[int] = set()
    weight = 1
    # Peel off single-child levels, including any number of references
    # to the same child. There is no sibling to resume, so only the
    # accumulated multiplicity and the cycle check need to survive.
    while type(value) is list or type(value) is tuple:
        if value and _same_reference(value):
            _enter(path, id(value))
            if tally:
                weight *= len(value)
            value = value[0]
            continue
        if sort is None and only is None and _all_names(value):
            # The sequence lists every free occurrence in first-use order.
            if not tally:
                return dict.fromkeys(value, 1), False
            _count_elements(counts, value)
            if weight != 1:
                for n in counts:
                    counts[n] *= weight
            return counts, False
        break

    # Test visibility before adding. A hidden use can have an enormous
    # multiplicity, even when the final answer is empty.
    unfiltered = sort is None and only is None

    # For exact counts a second visit matters even if no new key was
    # inserted. Track the visit that last contributed to an exact sum.
    last_change = visits = 0

    def count_leaf(x, counts, weight, bound):
        """Count a terminal or a whole small scope without suspending its parent."""
        nonlocal last_change
        cls = type(x)
        if cls is Name:
            if x not in bound and (sort is None or x.sort == sort) and (only is None or x in only):
                counts[x] = counts.get(x, 0) + weight if tally else 1
                last_change = visits
            return True
        if cls is tuple or cls is list:
            return False
        if cls is not Abs and cls is not Nom:
            return _constant(x)

        # A single local augments the surrounding scope. A short Nom
        # can supply the whole scope when there is no enclosing binder.
        body = x._body
        local = hidden = None
        if unfiltered:
            if cls is Abs:
                local, hidden = x._name, bound
            elif not bound and len(x._names) <= 8:
                hidden = x._names
        if type(body) is Name:
            names = (body,)
        elif type(body) is list or type(body) is tuple:
            if hidden is not None and not tally:
                empty = not counts
                if _scan_fields(body, counts, 16, local, hidden, local) is not None:
                    return True
                if empty:
                    counts.clear()  # The full walk may still cache this prefix.
                return False
            # Test visibility just once for a run of identical names.
            # For repeated subtrees the ordinary walk has a multiplier.
            if body and body[0] is body[-1] and len(body) > 1 and _same_reference(body):
                if type(body[0]) is not Name:
                    return False
                names = (body[0],)
                if tally:
                    weight *= len(body)
            else:
                names = []
                if _scan_fields(body, names, 16) is None:
                    return False
        elif type(body) is Abs or type(body) is Nom:
            return False
        else:
            return _constant(body)

        if hidden is not None:
            for n in names:
                if n is not local and n not in hidden:
                    counts[n] = counts.get(n, 0) + weight if tally else 1
                    last_change = visits
            return True

        declared = _declarations(x)
        for n in names:
            if unfiltered or (sort is None or n.sort == sort) and (only is None or n in only):
                # Fall back at the first selected name if testing each
                # name against a long declaration list would be costly.
                if len(declared) > 8:
                    return False
                if n not in declared and (not bound or n not in bound):
                    counts[n] = counts.get(n, 0) + weight if tally else 1
                    last_change = visits
        return True

    if count_leaf(value, counts, weight, ()):
        return counts, False

    # A sequence of small scopes needs no stack or cache. Process
    # each short body directly, preserving the sibling batch boundary.
    # Start the ordinary walk only at the first more complicated child.
    if (unfiltered and not tally and (type(value) is list or type(value) is tuple)
            and value and (type(value[0]) is Abs or type(value[0]) is Nom)):
        items = iter(value)
        seen = set()
        previous = None
        for item in items:
            if item is previous:
                continue
            previous = item
            key = id(item)
            if key in seen:
                continue
            seen.add(key)
            if len(seen) == 32:
                seen.clear()
            if type(item) is Abs:
                local, hidden = item._name, ()
            elif type(item) is Nom and len(item._names) <= 8:
                local, hidden = None, item._names
            else:
                break
            row = item._body
            if type(row) is Name:
                if row is not local and row not in hidden:
                    counts[row] = 1
            elif type(row) is list or type(row) is tuple:
                if _scan_fields(row, counts, 16, local, hidden, local) is None:
                    break
            else:
                break
        else:
            return counts, False
        # Counts refer to the processed prefix. Repeating a field of
        # the interrupted scope cannot affect first-use order.
        del seen
        _enter(path, id(value))
        parents = [(value, (), None, 1, 0, False)]
        siblings = _batches(chain((item,), items), False)
    else:
        siblings = iter(((value, 1),))
        parents = []

    # Cache at most one composite prefix and a bounded set of flat rows.
    # Reuse a prefix only while the names omitted from it remain bound.
    bound = set()
    cache = {}
    recent = {}
    saved_scope = None
    root_weight = weight
    unknown = False
    known_fresh = set()
    while True:
        for x, copies in siblings:
            visits += 1
            contribution = weight if copies == 1 else copies * weight
            if parents and count_leaf(x, counts, contribution, bound):
                continue
            cls = type(x)
            key = id(x)
            if callable(x) and (facts := _opaque_facts(x)) is not None:
                key = facts if facts.fresh else facts.sorts
            else:
                facts = None
            if key in cache:
                flat = cache[key]
                if type(flat) is tuple:
                    depth, stamp, guard = flat
                    if depth < len(parents) and parents[depth][4] == stamp and guard in bound:
                        continue
                    flat = None
                if flat is None or not saved_scope <= bound:
                    del parents, path, bound, counts, cache, recent, saved_scope
                    return _graph_free(value, root_weight, sort, only, ordered,
                                       allow_unknown, tally, membership)
            elif key in recent:
                flat = recent[key]
            elif cls is Abs or cls is Nom:
                # Leaving the scope must keep names already bound above.
                if cls is Abs:
                    added = () if x._name in bound else (x._name,)
                else:
                    added = [n for n in x._names if n not in bound] if bound else x._names
                if added:
                    bound.update(added)
                children = iter(((x._body, 1),))
                flat = None
            elif facts is not None:
                if only is None and sort not in facts.sorts:
                    if not allow_unknown:
                        raise _unknown_function()
                    unknown = True
                elif only is not None and len(counts) < len(only) and key not in known_fresh:
                    possible = False
                    for n in only:
                        if facts is _ORIGIN or not facts.excludes(n):
                            possible = True
                            if n not in bound:
                                counts.setdefault(n, 0)
                    if not possible:
                        known_fresh.add(key)
                    elif len(only) > 16 and len(counts) < len(only):
                        cache[key] = None
                continue
            else:
                added = flat = None
                items = x if cls is list or cls is tuple else _children(x, ordered=ordered)[1]
                if (len(items) > 16 and unfiltered and (cls is list or cls is tuple)
                        and type(items[-1]) is Name and _all_names(items)):
                    if len(recent) == 64:
                        recent.clear()
                    if tally:
                        flat = {}
                        _count_elements(flat, items)
                    else:
                        flat = dict.fromkeys(items, 1)
                    recent[key] = flat
                else:
                    children = _siblings(items, tally)
            if flat is not None:
                last_change = visits
                if not tally and not bound:
                    counts.update(flat)
                else:
                    for n, amount in flat.items():
                        if n not in bound:
                            counts[n] = counts.get(n, 0) + amount * contribution if tally else 1
                continue
            _enter(path, key)
            prefix = not counts and contribution == 1 and only is None
            parents.append((x, siblings, added, copies, visits, prefix))
            siblings = children
            weight = contribution
            break
        else:
            if not parents:
                return counts, unknown
            x, siblings, added, copies, start, prefix = parents.pop()
            if added:
                bound.difference_update(added)
            path.remove(id(x))
            if parents and visits - start > 16:
                # Only record a guard when the binder added a name. A
                # repeated shadow adds none and can lead to a long walk
                # before the graph fallback. The entry number distinguishes
                # two parents at the same depth. While that parent is live
                # and the same local is bound, a repeat cannot reveal new
                # names. Exact sums also require a zero first contribution.
                if (parents[-1][2] and start > last_change and len(parents) > 1
                        and type(parents[-1][0]) is Abs):
                    cache[id(x)] = len(parents) - 2, parents[-2][4], parents[-1][0]._name
                elif prefix and saved_scope is None:
                    cache[id(x)] = counts.copy()
                    saved_scope = frozenset(bound)
                else:
                    cache[id(x)] = None
            # Recover the parent weight without keeping a growing integer per level.
            if copies == 2:
                weight >>= 1
            elif copies != 1:
                weight //= copies


def support(value: object, *, sort: str | None = None) -> frozenset[Name]:
    """Return all free names, or only those of the requested sort.

    A name bound in one branch can still occur freely in another. For
    example, support((Abs(x, x), x)) contains x. The traversal collects
    free names directly without constructing a structural comparison key.
    An arbitrary function has unknown support. For a declared function,
    this reports the supplied support, which can include redundant names.
    """
    return frozenset(_free(value, sort=sort, membership=True)[0])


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
    _require_name(name)
    # A single opaque callback has no visible occurrences to check.
    # Its recorded exclusions can settle the query directly.
    if callable(value) and (facts := _opaque_facts(value)) is not None:
        if facts.excludes(name):
            return True
        raise _unknown_function()
    return _fresh_for_all((name,), value)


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

    freshen(value) collects names and wraps the value in a scope. Calling
    .open() allocates fresh identities and returns them with the renamed
    copy. The locals follow first occurrence order, as in orbit matching.
    """
    names, _ = _free(value, ordered=True, sort=sort)
    return Nom._from_distinct(tuple(names), value)


def _all_names(items):
    for item in items:
        if type(item) is not Name:
            return False
    return True


def _name_sequence(value):
    """A sequence of free names has no scopes or internal nodes to visit."""
    if type(value) is not list and type(value) is not tuple:
        return False
    # A trailing annotation rules out a vector without reading its prefix.
    return (not value or type(value[-1]) is Name) and _all_names(value)


def alpha_key(value: object) -> tuple:
    """Return a hashable snapshot up to renaming bound names.

    Use this as an in-memory dictionary key when free identities matter.
    Recompute the key after editing mutable input data.
    """
    # A flat collection of free names is already the entire edge vector
    # of a one-row key. There are no binders to open or subtrees to number.
    cls = type(value)
    if cls is Name:
        return (value,)
    if _name_sequence(value):
        return ((cls, tuple(value)),)
    if cls is dict and _all_names(value.values()):
        keys, edges = _children(value)
        return ((dict, keys, edges),)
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
    # In flat sequences each position supplies a pair directly. A repeated
    # source must always point to the same target. The permutation constructor
    # checks the remaining constraints, including sorts and distinct targets.
    if sort is None and type(left) is type(right) and _name_sequence(left) and _name_sequence(right):
        if len(left) != len(right):
            return None
        pairs = {}
        for a, b in zip(left, right):
            if pairs.setdefault(a, b) is not b:
                return None
        try:
            return Permutation.from_partial(pairs)
        except ValueError:
            return None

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


def _rename_names(value, renaming):
    """Rename an entire list or tuple of names, preserving the sequence type."""
    # A name is its own default when it is outside the permutation.
    return type(value)(map(renaming.get, value, value))


def _rename_layer(x, body, renaming):
    if type(x) is Abs:
        return Abs(renaming.get(x._name, x._name), body)
    return Nom._from_distinct(_rename_names(x._names, renaming), body)


def _rename_prefix(inner, scope, renaming):
    """Keep one stack for adjacent binders, sharing completed suffixes."""
    pending = {}
    while type(inner) is Abs or type(inner) is Nom:
        key = id(inner)
        if key in scope.done:
            body = scope.done[key]
            break
        if key in pending:
            raise ValueError(_CYCLE)
        pending[key] = inner
        inner = inner._body
    else:
        body = yield inner, scope
    for key, layer in reversed(pending.items()):
        body = scope.done[key] = _rename_layer(layer, body, renaming)
    return body


def _map(value, renaming, function):
    """Apply a uniform change to every occurrence, including declarations.

    A permutation moves a name in exactly the same way on either side of
    a binder. Likewise, recording a fresh name on an incoming callback
    never changes the binding structure. Neither needs a substitution.
    """
    if _name_sequence(value):
        return _rename_names(value, renaming)
    # A short row of names and literals, such as a message with a
    # numeric tag, needs neither a traversal stack nor an alias table.
    # Leave records, callable fields and checked values to the walker.
    if (type(value) is list or type(value) is tuple) and len(value) <= 16:
        row = []
        for item in value:
            kind = type(item)
            if kind is Name:
                item = renaming.get(item, item)
            elif item is not None and kind is not str and kind is not int and kind is not bool:
                break
            row.append(item)
        else:
            return row if type(value) is list else tuple(row)
    if _opaque_facts(value) is not None:
        return function(value)

    def select(x, scope):
        if type(x) is Name:
            return renaming.get(x, x)
        return function(x) if _opaque_facts(x) else NotImplemented

    return _fold(value, select=select, renaming=renaming, names_only=True)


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
        if type(x) is Abs:
            name = x._name
            new_name = name.fresh() if rename_all or name in avoid else name
            previous = bound.get(name)
            hides_fresh = previous is not None and previous is not name
            if hides_fresh:
                shadowed.add(previous)
            bound[name] = new_name
            body = yield x._body, scope.child()
            if hides_fresh:
                shadowed.remove(previous)
            _restore(bound, name, previous)
            return Abs(new_name, body)

        old = x._names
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
        return Nom(new, body)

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

    return _fold(value, select=select, bind=bind, share=not fresh_binders,
                 names_only=variable is None)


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
