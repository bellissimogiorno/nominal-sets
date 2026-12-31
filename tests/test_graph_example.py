"""Check that private relay names stay independent when a path is reused."""

if __name__ == "__main__":
    from pathlib import Path
    from runpy import run_path
    helper = Path(__file__).resolve().with_name("_direct.py")
    if not helper.is_file():
        raise SystemExit(f"No tests ran. Incomplete source tree. Restore {helper}.")
    run = run_path(str(helper))["run"]
    raise SystemExit(run(__file__, __doc__))

import unittest

from examples.private_graph import parallel, relay
from nominal_sets import Name, Nom, alpha_eq, support, unify


class PrivateGraphTests(unittest.TestCase):
    def test_reusing_one_path_preserves_sharing_within_each_copy(self):
        start, end = Name("start"), Name("end")
        path = relay(start, end)
        network = parallel(path, path)
        locals_, edges = network.open()
        first, second = edges[0][1], edges[2][1]
        self.assertNotEqual(first, second)
        self.assertCountEqual(locals_, (first, second))
        self.assertEqual(edges, (
            (start, first), (first, end),
            (start, second), (second, end),
        ))
        self.assertEqual(support(network), frozenset((start, end)))
        self.assertTrue(alpha_eq(network, parallel(relay(start, end), relay(start, end))))

    def test_private_name_in_one_fragment_stays_free_in_another(self):
        start, node, end = Name("start"), Name("node"), Name("end")
        left = Nom((node,), ((start, node),))
        right = Nom((), ((node, end),))
        network = parallel(left, right)
        _, ((_, local), (public, _)) = network.open()
        self.assertEqual(public, node)
        self.assertNotEqual(local, public)
        self.assertIn(node, support(network))

    def test_one_shared_relay_is_distinct_from_two_private_relays(self):
        start, end, mid = Name("start"), Name("end"), Name("relay")
        path = relay(start, end)
        duplicated_edges = Nom((mid,), ((start, mid), (mid, end)) * 2)
        self.assertIsNone(unify(parallel(path, path), duplicated_edges))
