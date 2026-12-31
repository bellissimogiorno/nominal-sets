"""Exchange ordered nominal syntax with zero-based de Bruijn syntax.

An index counts how many declarations to skip, starting at the nearest.
In the example x is local, so it gets Index(0). To reach the outside y,
skip x and use Index(1). The number 0 is still an ordinary literal.

encode turns a Name into an Index and an Abs into a Scope. Marking the
binder itself lets a dependent product bind in its result type (codomain)
alone. All sorts share the same stack. decode restores names.

>>> x, y = Name("x"), Name("y")
>>> tree = encode(Abs(x, (x, y, 0)), [y])
>>> tree == Scope((Index(0), Index(1), 0))
True
>>> decode(tree, [y]) == Abs(x, (x, y, 0))
True
>>> subst_under(tree, 0, Index(1)) == Scope((Index(0), Index(2), 0))
True

Use lists, tuples, string-keyed dictionaries or frozen records able to
hold both representations. Nom deliberately forgets the order of its
private names, so it has no such encoding.

N. G. de Bruijn, Lambda calculus notation with nameless dummies (1972).
Section 4 counts the binder reached. Its nearest reference depth is 1.
Here Index(0) counts the intervening binders, as in No.
https://automath.win.tue.nl/archive/pdf/aut029.pdf#page=3
https://doi.org/10.1016/1385-7258(72)90034-0

For the zero-based operations modelled here, compare the rewrite routine
in Edward Kmett's No.
https://github.com/ekmett/no/blob/2a85f5034f6df69f534b0028106ecd1628b6190a/src/core/lf.rs#L1555-L1643

Try the conversion on open terms in ../../docs/NO_LF.md
https://github.com/bellissimogiorno/nominal-sets/blob/main/docs/NO_LF.md
"""
from __future__ import annotations

from collections.abc import Sequence
from typing import Any, final

from ._core import Abs, Name, Nom, _Primitive, _natural, _require_sort, _restore, _syntax
from ._tree import _fold

__all__ = ["Index", "Scope", "encode", "decode", "loose", "weaken", "strengthen", "subst_under"]


@final
@_syntax
class Index(metaclass=_Primitive):
    """Zero-based distance to the declaration, counting every intervening binder."""

    index: int

    def __post_init__(self) -> None:
        _natural(self.index, "de Bruijn index")


@final
@_syntax
class Scope(metaclass=_Primitive):
    """An indexed body under one declaration. Keep even an unused binder's sort."""

    body: Any
    sort: str = "default"

    def __post_init__(self) -> None:
        _require_sort(self.sort)


def _stack(context: Sequence[Name]) -> list[Name]:
    """The public order is nearest first. Append and pop at the other end."""
    if type(context) is tuple and not context:
        return []  # Closed terms need no context validation.
    if not isinstance(context, Sequence) or isinstance(context, (str, bytes)):
        raise TypeError("Use a nearest-first sequence of names")
    names = list(context)
    names.reverse()
    for name in names:
        if type(name) is not Name:
            raise TypeError("Every context entry must be a Name")
    if names and len(set(names)) != len(names):
        raise ValueError("Duplicate context names would collapse distinct indices")
    return names


def _keep_scope(node, scope):
    """An indexed operation may leave the whole enclosing scope untouched."""
    body = yield node.body, scope.child()
    return node if body is node.body else Scope(body, node.sort)


def _walk(tree, variable, binder=_keep_scope, reference=Index):
    """Check the representation once, before dispatching either callback.

    Encoding consumes Names and Abs. Every other operation consumes Index
    and Scope. The rest of the tree follows the usual nominal traversal.
    The variable callback gets the number of enclosing binders. A smaller
    index belongs to a local binder, so only conversion may change it.
    Substitution also protects the newer slots of the external context.
    For example, replacing slot 1 under two binders targets Index(3).
    """
    # A bare variable has no surrounding scope or children to visit.
    if type(tree) is reference:
        return variable(tree, 0)
    wrong_variable, wrong_scope = (Index, Scope) if reference is Name else (Name, Abs)

    def select(node, scope):
        if type(node) is reference:
            return variable(node, scope.depth)
        if type(node) is wrong_variable or type(node) is wrong_scope:
            expected = "a Name or Abs" if reference is Name else "an Index or Scope"
            raise TypeError(f"Expected {expected}, found {type(node).__name__}")
        if type(node) is Nom:
            raise TypeError("Nom is unordered. Use one Abs per ordered declaration")
        if callable(node):
            raise TypeError("Use explicit syntax data instead of functions")
        return NotImplemented

    return _fold(tree, select=select, bind=binder, scope_type=Scope, reuse=True)


class _UnboundName(ValueError):
    """An escaping occurrence, distinct from a malformed syntax tree."""


def encode(value: Any, context: Sequence[Name] = ()) -> Any:
    """Turn Names and Abs into indices and scopes. List all free names in context."""
    return _encode(value, _stack(context))


def _encode(value: Any, stack: list[Name]) -> Any:
    """Encode against a validated stack, oldest declaration first."""
    levels = {n: i for i, n in enumerate(stack)}
    base = len(levels)

    def variable(name, depth):
        if (level := levels.get(name)) is None:
            raise _UnboundName(f"Free name absent from the context: {name!r}")
        return Index(base + depth - 1 - level)

    def binder(node, scope):
        # Remember a shadowed declaration, including one supplied by context.
        name = node._name
        saved = levels.get(name)
        levels[name] = base + scope.depth
        body = yield node._body, scope.child()
        _restore(levels, name, saved)
        return Scope(body, name.sort)

    return _walk(value, variable, binder, reference=Name)


def decode(tree: Any, context: Sequence[Name] = ()) -> Any:
    """Give every Scope a fresh name. Reject indices outside the local and external slots."""
    names = _stack(context)

    def variable(node, depth):
        if node.index >= len(names):
            raise ValueError(f"Unbound index {node.index} at depth {len(names)}")
        return names[-1 - node.index]

    def binder(node, scope):
        names.append(Name(sort=node.sort))
        body = yield node.body, scope.child()
        return Abs(names.pop(), body)

    return _walk(tree, variable, binder)


def loose(tree: Any) -> int:
    """Minimum external context length. A single occurrence of #4 needs five slots."""
    size = 0

    def count(node, depth):
        nonlocal size
        # Local variables and slots already counted need no extra context.
        if node.index >= depth + size:
            size = node.index - depth + 1
        return node

    _walk(tree, count)
    return size


def weaken(tree: Any, by: int = 1) -> Any:
    """Insert 'by' newer slots. Local indices below the cutoff stay fixed."""
    _natural(by, "weakening amount")

    def shift(node, depth):
        return Index(node.index + by) if by and node.index >= depth else node

    return _walk(tree, shift)


def strengthen(tree: Any) -> Any:
    """Drop the nearest external slot, raising ValueError if it occurs anywhere."""
    def drop(node, depth):
        if node.index == depth:
            raise ValueError("Cannot strengthen a tree that uses the nearest slot")
        return node if node.index < depth else Index(node.index - 1)

    return _walk(tree, drop)


def subst_under(tree: Any, depth: int, argument: Any) -> Any:
    """Remove external slot 'depth' and fill its occurrences with argument.

    The argument lives in the older context, outside this slot and the
    'depth' newer declarations. Each occurrence may also lie under local
    scopes. Lift across both prefixes, preserving argument-local binders.
    Uses at one depth may share the same lifted argument. Treat the tree
    and its replacements as immutable.
    """
    _natural(depth, "substitution depth")
    # Validate even an unused argument. Closed terms have no external
    # references to lift, regardless of how many scopes we cross.
    lifted = {0: argument} if loose(argument) else None

    def replace(node, local):
        cutoff = local + depth
        if node.index < cutoff:
            return node
        # Older slots move one place nearer when this slot disappears.
        if node.index > cutoff:
            return Index(node.index - 1)
        if lifted is None:
            return argument
        # All uses at the same depth need the same shift, even
        # across independent binders. Only the number of slots matters.
        if cutoff not in lifted:
            lifted[cutoff] = weaken(argument, cutoff)
        return lifted[cutoff]

    return _walk(tree, replace)
