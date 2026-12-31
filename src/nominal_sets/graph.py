"""Directed graphs with private vertices.

This implements the graph syntax and fold from Murdoch J. Gabbay's
Language.Nominal.Examples.Graph. The concrete interpretation follows
its proposed rule that only exposed vertices participate in a new
connection. A restriction leaves edges already inside it intact.

In the example b is a private relay. The original edge from a to b
survives, but only a is visible when Connect adds edges to c.

>>> from nominal_sets import Name
>>> a, b, c = Name("a"), Name("b"), Name("c")
>>> path = Restrict(Nom((b,), Connect(Vertex(a), Vertex(b))))
>>> graph = Connect(path, Vertex(c))
>>> public_vertices(graph) == (a, c)
True
>>> (local,), network = to_network(graph).open()
>>> network.edges == ((a, local), (a, c))
True

See examples/private_graph.py for a network with two private relays.

Compare the original Haskell code in Murdoch J. Gabbay's nom package.
https://github.com/bellissimogiorno/nominal/blob/master/src/Language/Nominal/Examples/Graph.hs

Trace two paths with private relays in ../../docs/PROGRAMS.md#graphs-with-private-vertices
https://github.com/bellissimogiorno/nominal-sets/blob/main/docs/PROGRAMS.md#graphs-with-private-vertices
"""
from __future__ import annotations

from collections import OrderedDict, defaultdict
from collections.abc import Callable
from typing import Generic, TypeAlias, TypeVar

from nominal_sets import Name, Nom, support
from nominal_sets._core import _syntax
from nominal_sets._tree import _describe, _run, transform

__all__ = [
    "Graph", "Empty", "Vertex", "Overlay", "Connect", "Restrict",
    "fold", "public_vertices", "Network", "to_network",
]

A = TypeVar("A")
B = TypeVar("B")


@_syntax
class Empty:
    """A graph containing no vertices or edges."""


@_syntax
class Vertex(Generic[A]):
    """One vertex labelled by any supported nominal value."""

    value: A

    def __post_init__(self) -> None:
        # Isolated vertices obey the same rules as labels deduplicated in a union.
        support(self.value)


@_syntax
class _Binary(Generic[A]):
    left: Graph[A]
    right: Graph[A]

    def __post_init__(self) -> None:
        _require_graph(self.left)
        _require_graph(self.right)


@_syntax
class Overlay(_Binary[A]):
    """Combine the two graphs, sharing equal public vertices."""


@_syntax
class Connect(_Binary[A]):
    """Overlay and add an edge from each public left vertex to each public right one."""


@_syntax
class Restrict(Generic[A]):
    """Hide every vertex whose label depends on a name bound by scope."""

    scope: Nom[Graph[A]]

    def __post_init__(self) -> None:
        if not isinstance(self.scope, Nom):
            raise TypeError("Restrict requires a Nom containing a graph")
        _require_graph(self.scope._body)


Graph: TypeAlias = Empty | Vertex[A] | Overlay[A] | Connect[A] | Restrict[A]


def _require_graph(node: object) -> None:
    # Catch a missing Vertex at construction, before a fold can invoke
    # any user callbacks on an earlier branch of an invalid graph.
    if not isinstance(node, (Empty, Vertex, Overlay, Connect, Restrict)):
        raise TypeError("expected a graph. Wrap each label in Vertex(label)")


def fold(graph: Graph[A], *, empty: B, vertex: Callable[[A], B],
         overlay: Callable[[B, B], B], connect: Callable[[B, B], B],
         restrict: Callable[[Nom[B]], B]) -> B:
    """Interpret a graph by giving one operation for each constructor.

    The last operation receives the folded result still under its binder.
    For example, count vertex occurrences, even those in private scopes.

    >>> from nominal_sets import Name
    >>> v = Name()
    >>> pair = Overlay(Vertex(v), Vertex(v))
    >>> from operator import add
    >>> fold(Restrict(Nom((v,), pair)), empty=0, vertex=lambda _: 1,
    ...      overlay=add, connect=add, restrict=lambda count: count.release())
    2
    """
    return _fold(graph, empty, vertex, overlay, connect,
                 lambda names, result: restrict(Nom(names, result)))


def _fold(graph: Graph[A], empty: B, vertex: Callable[[A], B],
          overlay: Callable[[B, B], B], connect: Callable[[B, B], B],
          restrict: Callable[[tuple[Name, ...], B], B],
          locals_: list[Name] | None = None) -> B:
    """Fold children before parents, collecting declarations in opening order."""
    def visit(node):
        match node:
            case Empty():
                return empty
            case Vertex():
                return vertex(node.value)
            case Overlay():
                combine = overlay
            case Connect():
                combine = connect
            case Restrict(scope=scope):
                names = scope._names
                if locals_ is not None:
                    locals_.extend(names)
                return restrict(names, (yield (scope._body,)))
        # Fold both operands from left to right before combining.
        return combine((yield (node.left,)), (yield (node.right,)))

    # Give every occurrence its own private names in one pass. Opening
    # each nested scope separately would copy every suffix of a long path.
    _require_graph(graph)
    return _run(visit, transform(graph, fresh_binders=True))


@_syntax
class Network(Generic[A]):
    """Vertices and directed edges listed once each, including isolated vertices."""

    vertices: tuple[A, ...]
    edges: tuple[tuple[A, A], ...]


def _interpret(graph: Graph[A], *, build_edges: bool):
    """Record the network once. Each branch returns only its exposed labels."""
    names: list[Name] = []
    vertices: dict[tuple, A] = {}
    edges: dict[tuple, tuple[A, A]] = {}
    uses: dict[Name, set[tuple]] = defaultdict(set)

    def vertex(value):
        # One traversal gives both the pattern and the actual free names.
        # Together they distinguish exactly the labels that alpha_key does.
        key = _describe(value)
        if build_edges:
            vertices.setdefault(key, value)
        for name in key[1]:  # Free names in first-use order.
            uses[name].add(key)
        return OrderedDict(((key, value),))

    def hide(hidden, visible):
        # Each fresh private name belongs to exactly one restriction.
        # Remove dependent labels from its interface but retain their edges.
        for name in hidden:
            for key in uses.pop(name, ()):
                visible.pop(key, None)
        return visible

    def union(left, right):
        # Move the smaller interface into the larger. Always appending
        # the right side would repeatedly copy a right-nested graph.
        # Prepend in reverse order so the first occurrence still wins.
        if len(left) < len(right):
            for key, value in reversed(left.items()):
                right[key] = value
                right.move_to_end(key, last=False)
            return right
        for key, value in right.items():
            left.setdefault(key, value)
        return left

    def connect(left, right):
        for i, source in left.items():
            for j, target in right.items():
                edges.setdefault((i, j), (source, target))
        return union(left, right)

    visible = _fold(graph, OrderedDict(), vertex, union,
                    connect if build_edges else union, hide, names if build_edges else None)
    if build_edges:
        return Nom(names, Network(tuple(vertices.values()), tuple(edges.values())))
    return tuple(visible.values())


def public_vertices(graph: Graph[A]) -> tuple[A, ...]:
    """List distinct exposed labels in first-use order without building edges."""
    return _interpret(graph, build_edges=False)


def to_network(graph: Graph[A]) -> Nom[Network[A]]:
    """Build a concrete graph. Open once to share locals across all its edges.

    Overlay preserves all internal edges. Connect also forms a directed
    product of the two exposed vertex sets. Equal labels can make a loop.
    """
    return _interpret(graph, build_edges=True)
