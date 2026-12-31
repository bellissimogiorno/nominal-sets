"""Check graph connections, shared labels and private vertices."""

if __name__ == "__main__":
    from pathlib import Path
    from runpy import run_path
    helper = Path(__file__).resolve().with_name("_direct.py")
    if not helper.is_file():
        raise SystemExit(f"No tests ran. Incomplete source tree. Restore {helper}.")
    run = run_path(str(helper))["run"]
    raise SystemExit(run(__file__, __doc__))

from operator import add
import unittest

from nominal_sets import Abs, CaptureError, Name, Nom, graph as g, support


class GraphTests(unittest.TestCase):
    def test_empty_and_isolated_vertices(self):
        self.assertEqual(g.to_network(g.Empty()).release(), g.Network((), ()))
        tree = g.Connect(g.Empty(), g.Vertex("a"))
        self.assertEqual(g.to_network(tree).release(), g.Network(("a",), ()))

    def test_isolated_label_must_be_nominal_data(self):
        with self.assertRaises(TypeError):
            g.Vertex(set())
        with self.assertRaisesRegex(ValueError, "NaN"):
            g.Vertex(float("nan"))

    def test_connect_is_directed_and_includes_self_loops(self):
        a, b, c = map(g.Vertex, "abc")
        graph = g.Connect(g.Overlay(a, b), g.Overlay(b, c))
        expected = g.Network(("a", "b", "c"),
                             (("a", "b"), ("a", "c"), ("b", "b"), ("b", "c")))
        self.assertEqual(g.to_network(g.Overlay(graph, graph)).release(), expected)
        self.assertEqual(g.public_vertices(graph), expected.vertices)

    def test_reused_private_subgraph_shares_only_public_vertices(self):
        x, y = Name("x"), Name("y")
        fragment = g.Restrict(Nom((y,), g.Connect(g.Vertex(x), g.Vertex(y))))
        diagram = g.Overlay(fragment, fragment)
        self.assertEqual(g.public_vertices(diagram), (x,))
        scoped = g.to_network(diagram)
        self.assertEqual(support(scoped), {x})
        with self.assertRaises(CaptureError):
            scoped.release()
        (first, second), net = scoped.open()
        self.assertNotEqual(first, second)
        self.assertEqual(net.vertices, (x, first, second))
        self.assertEqual(net.edges, ((x, first), (x, second)))

    def test_prepend_preserves_first_use_and_both_edge_orders(self):
        # Two distinct labels represent the same abstraction. The first
        # supplies the display hint even if we merge into the larger side.
        x, y = Name("first"), Name("second")
        a, b = g.Vertex(Abs(x, x)), g.Vertex(Abs(y, y))
        left = g.Overlay(g.Vertex("a"), a)
        right = g.Overlay(g.Vertex("b"), g.Overlay(b, g.Vertex("c")))
        labels = g.Overlay(left, right)
        visible = g.public_vertices(labels)
        self.assertEqual(visible, ("a", a.value, "b", "c"))
        self.assertEqual(visible[1].open()[0].hint, "first")
        graph = g.Connect(labels, g.Overlay(g.Vertex(1), g.Vertex(2)))
        edges = g.to_network(graph).release().edges
        self.assertEqual(edges, tuple((v, n) for v in visible for n in (1, 2)))

    def test_deep_restrictions_keep_each_occurrence_private(self):
        x = Name("relay")
        graph = g.Empty()
        for _ in range(1200):
            graph = g.Restrict(Nom((x,), g.Overlay(g.Vertex(x), graph)))
        # Each restriction receives one fresh instance of the same token.
        count = g.fold(graph, empty=0, vertex=lambda _: 1, overlay=add,
                       connect=add, restrict=lambda total: total.release())
        self.assertEqual(count, 1200)
        self.assertEqual(g.public_vertices(graph), ())
        names, network = g.to_network(graph).open()
        self.assertEqual(len(names), 1200)
        self.assertEqual(network.vertices, names)
        self.assertEqual(network.edges, ())

    def test_restrict_on_either_side_protects_vertices_from_outer_edges(self):
        x, y, z = Name(), Name(), Name()
        # The same source name z describes two independent private vertices.
        left = g.Restrict(Nom((z,), g.Connect(g.Vertex(x), g.Vertex(z))))
        right = g.Restrict(Nom((z,), g.Connect(g.Vertex(z), g.Vertex(y))))
        graph = g.Connect(left, right)
        (first, second), net = g.to_network(graph).open()
        self.assertEqual(net.edges, ((x, first), (second, y), (x, y)))
        self.assertEqual(g.public_vertices(graph), (x, y))
        hidden = g.Restrict(Nom((x, y), graph))
        self.assertEqual(g.public_vertices(hidden), ())
        self.assertEqual(support(g.to_network(hidden)), set())

    def test_labels_use_nominal_equality_and_support(self):
        x, y = Name(), Name()
        first = g.Vertex([Abs(x, x)])
        second = g.Vertex([Abs(y, y)])
        private = g.Vertex([x])
        graph = g.Restrict(Nom((x,), g.Overlay(private, g.Overlay(first, second))))
        self.assertEqual(g.public_vertices(graph), (first.value,))
        (fresh,), net = g.to_network(graph).open()
        self.assertEqual(net.vertices, ([fresh], first.value))
        # Python equality conflates these, but nominal structural keys preserve types.
        mixed = g.Overlay(g.Vertex(True), g.Vertex(1))
        self.assertEqual(tuple(map(type, g.public_vertices(mixed))), (bool, int))

    def test_public_name_order_matters_even_when_label_patterns_match(self):
        x, y = Name("same"), Name("same")
        a = {"pair": (x, y)}
        b = {"pair": (y, x)}
        graph = g.Connect(g.Vertex(a), g.Vertex(b))
        self.assertEqual(g.public_vertices(graph), (a, b))
        self.assertEqual(g.to_network(graph).release().edges, ((a, b),))
        self.assertEqual(g.public_vertices(g.Restrict(Nom((x,), graph))), ())

    def test_fold_restrict_receives_a_scoped_result(self):
        x = Name()
        hidden = g.Restrict(Nom((x,), g.Vertex(x)))
        with self.assertRaises(CaptureError):
            g.fold(hidden, empty=(), vertex=lambda v: (v,), overlay=add, connect=add,
                   restrict=lambda labels: labels.release())
        with self.assertRaisesRegex(TypeError, "Nom"):
            g.Restrict(g.Vertex(x))
        with self.assertRaisesRegex(TypeError, "graph"):
            g.public_vertices(x)

    def test_fold_visits_siblings_left_to_right_and_restricts_before_connecting(self):
        tree = g.Connect(g.Restrict(Nom.pure(g.Vertex("a"))),
                         g.Overlay(g.Vertex("b"), g.Vertex("c")))
        events = []

        def observe(label):
            events.append(label)
            return label

        result = g.fold(tree, empty="", vertex=observe,
                        restrict=lambda part: observe(f"[{part.release()}]"),
                        overlay=lambda left, right: observe(left + "+" + right),
                        connect=lambda left, right: observe(left + "→" + right))
        self.assertEqual(result, "[a]→b+c")
        self.assertEqual(events, ["a", "[a]", "b", "c", "b+c", result])
