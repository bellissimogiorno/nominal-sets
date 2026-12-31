"""Join routes while keeping their intermediate stops private.

Run python -m examples private_graph --shell beside pyproject.toml.
Start at main(). The helpers below combine routes made of pairs of stops.

Compare the original Haskell code in Murdoch J. Gabbay's nom package.
https://github.com/bellissimogiorno/nominal/blob/master/src/Language/Nominal/Examples/Graph.hs

Try the exercises in README.md#private_graph
https://github.com/bellissimogiorno/nominal-sets/blob/main/examples/README.md#private_graph

Trace two paths with private relays in ../docs/PROGRAMS.md#graphs-with-private-vertices
https://github.com/bellissimogiorno/nominal-sets/blob/main/docs/PROGRAMS.md#graphs-with-private-vertices
"""

# Direct launches by path or module can fall back to the adjacent source.
if __name__ == "__main__":
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from examples.__main__ import prepare_script
    _run = prepare_script(__file__)

from nominal_sets import Name, Nom, support
from nominal_sets.graph import Connect, Restrict, Vertex, public_vertices, to_network

Edges = tuple[tuple[Name, Name], ...]


def relay(source: Name, destination: Name) -> Nom[Edges]:
    """Connect two public ports through one private node."""
    mid = Name("relay")
    edges = ((source, mid), (mid, destination))
    return Nom((mid,), edges)


def parallel(left: Nom[Edges], right: Nom[Edges]) -> Nom[Edges]:
    """Share public ports, but give each path its own local scope."""
    # map keeps the right-hand relay private. bind merges that scope with
    # the left one, so even parallel(path, path) allocates two relays.
    return left.bind(lambda xs: right.map(lambda ys: xs + ys))


WALKTHROUGH = "docs/PROGRAMS.md"
SECTION = "Graphs with private vertices"

TRY = (
    'edges[0][1] == edges[2][1]',
    'False',
    'Compare edges[0][0] and edges[2][0] next. Both paths start at the same public node.',
)


def main() -> dict[str, object]:
    print('Two routes share a start and an end. Each needs its own intermediate')
    print('stop, called a relay. Can we reuse one route without sharing its relay?')
    print('A directed graph records which places you can reach in one step.')
    print('We write a → b for a one-way link, called an edge, from a to b.')

    start, mid, end = Name("start"), Name("relay"), Name("end")
    link = Connect(Vertex(start), Vertex(mid))
    print('\n1. Build a single link.')
    print('from nominal_sets import Name, Nom, support')
    print('from nominal_sets.graph import Connect, Restrict, Vertex, public_vertices, to_network')
    print('start, mid, end = Name("start"), Name("relay"), Name("end")')
    print('link = Connect(Vertex(start), Vertex(mid))')
    print('Each Name identifies a place. Vertex makes a graph with just that place.')
    print('Connect adds an edge from each visible place on its left to each on its right.')
    print('public_vertices(link) == (start, mid)  gives', public_vertices(link) == (start, mid))

    # Hiding a vertex preserves its existing edges. Connect sees only
    # the public vertices when it decides which new edges to add.
    hidden = Restrict(Nom((mid,), link))
    graph = Connect(hidden, Vertex(end))
    print('\n2. Hide the relay. Will connecting to end extend the trip through it?')
    print('hidden = Restrict(Nom((mid,), link))')
    print('Nom makes the names in its first tuple local to the value it holds.')
    print('Restrict makes those places unavailable for new connections.')
    print('graph = Connect(hidden, Vertex(end))')
    print('The public vertices are', ' and '.join(v.hint for v in public_vertices(graph)))
    _, concrete = to_network(graph).open()
    print('_, concrete = to_network(graph).open()')
    print('to_network builds the edges. open() gives each private place a new')
    print('identity so we can inspect the edges together. Read concrete.edges.')
    for a, b in concrete.edges:
        print(f'  {a.hint} → {b.hint}')
    print('The original edge survives. Only start can reach end in one step.')

    path = relay(start, end)
    network = parallel(path, path)
    print('\n3. Build both edges before hiding the relay. Then reuse the path.')
    print('path = relay(start, end)')
    print('network = parallel(path, path)')
    print('Each call to relay makes a new mid. It stores the two edges')
    print('((start, mid), (mid, end)) with that mid private.')
    print('parallel joins two such tuples, keeping each copy’s private names separate.')
    print('support gives the names still visible outside the combined paths.')
    print('support(network) == {start, end}  gives', support(network) == {start, end})

    # Open once. Edges in the same opening can refer to the same relay.
    # Labels are only for display. Compare the actual names below.
    relays, edges = network.open()
    labels = {v: f"relay{i}" for i, v in enumerate(relays, start=1)}
    print('\n4. Did the two copies accidentally share a relay?')
    print('relays, edges = network.open()')
    print('Each edge is a pair (source, destination). Number the relays for display.')
    for a, b in edges:
        print(f'  {labels.get(a, a.hint)} → {labels.get(b, b.hint)}')
    print('Within one path the first edge ends where the second begins.')
    print('edges[0][1] == edges[1][0]  gives', edges[0][1] == edges[1][0])
    print('Between paths, the relay names differ. Only the endpoints are shared.')
    print('relays[0] == relays[1]  gives', relays[0] == relays[1])
    return {"start": start, "end": end, "mid": mid, "link": link, "hidden": hidden,
            "graph": graph, "concrete": concrete, "path": path, "network": network,
            "relays": relays, "edges": edges}


if __name__ == "__main__":
    _run(globals())
