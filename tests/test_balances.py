"""Check that crate transfers preserve the total stock and keep depots distinct.

See ../examples/balances.py and ../docs/SLIGHTLY_INFINITE.md#balances
https://github.com/bellissimogiorno/nominal-sets/blob/main/docs/SLIGHTLY_INFINITE.md#balances
"""

if __name__ == "__main__":
    from pathlib import Path
    from runpy import run_path
    helper = Path(__file__).resolve().with_name("_direct.py")
    if not helper.is_file():
        raise SystemExit(f"No tests ran. Incomplete source tree. Restore {helper}.")
    run = run_path(str(helper))["run"]
    raise SystemExit(run(__file__, __doc__))

from itertools import product
import unittest

from examples.balances import net_changes, plan_transfers
from nominal_sets import Name, support, swap


class BalanceTests(unittest.TestCase):
    def test_partly_filled_request_carries_across_many_senders(self):
        hub, end = Name(), Name()
        senders = [Name() for _ in range(100)]
        changes = [(hub, 99), (end, 101)] + [(depot, -2) for depot in senders]
        moves = plan_transfers(iter(changes))
        self.assertEqual(moves[:49], tuple((depot, hub, 2) for depot in senders[:49]))
        self.assertEqual(moves[49:51], ((senders[49], hub, 1), (senders[49], end, 1)))
        self.assertEqual(moves[51:], tuple((depot, end, 2) for depot in senders[50:]))

    def test_empty_zero_cancelled_and_self_transfers(self):
        a, b = Name(), Name()
        self.assertEqual(plan_transfers([]), ())
        self.assertEqual(net_changes(()), ())
        self.assertEqual(plan_transfers([(a, 2), (b, 0), (a, -2)]), ())
        self.assertEqual(net_changes([(a, a, 3), (a, b, 2), (b, a, 2)]), ())

    def test_first_occurrence_breaks_ties_even_after_combining_repeats(self):
        a, b, c, d = (Name("depot", sort="stock") for _ in range(4))
        changes = [(d, 0), (c, 3), (b, -2), (a, -3), (c, -1), (d, 3)]
        plan = plan_transfers(iter(changes))
        self.assertEqual(plan, ((b, d, 2), (a, d, 1), (a, c, 2)))
        self.assertEqual(net_changes(iter(plan)), ((b, -2), (d, 3), (a, -3), (c, 2)))
        for x, y in ((a, b), (a, c), (d, Name("other", sort="stock"))):
            renamed = swap(plan, x, y)
            self.assertEqual(plan_transfers(swap(changes, x, y)), renamed)
            self.assertEqual(net_changes(renamed), swap(net_changes(plan), x, y))

    def test_only_the_relay_cancels(self):
        a, b, relay = Name(), Name(), Name()
        moves = ((a, relay, 5), (relay, b, 5))
        self.assertEqual(support(moves), {a, b, relay})
        self.assertEqual(support(net_changes(moves)), {a, b})
        self.assertEqual(net_changes(moves), net_changes(((a, b, 5),)))

    def test_all_small_requests_independently_of_the_net_changes_function(self):
        depots = [Name("same") for _ in range(4)]
        for quantities in product(range(-2, 3), repeat=4):
            request = list(zip(depots, quantities))
            if sum(quantities):
                with self.assertRaisesRegex(ValueError, "zero"):
                    plan_transfers(request)
                continue
            plan = plan_transfers(request)
            self.assertLessEqual(len(plan), max(0, sum(q != 0 for q in quantities) - 1))
            for sender, receiver, count in plan:
                self.assertLess(quantities[depots.index(sender)], 0)
                self.assertGreater(quantities[depots.index(receiver)], 0)
                self.assertGreater(count, 0)
            for depot, expected in request:
                arrivals = sum(n for _, dest, n in plan if dest == depot)
                departures = sum(n for src, _, n in plan if src == depot)
                self.assertEqual(arrivals - departures, expected)

    def test_whole_crates_even_beyond_machine_precision(self):
        a, b, c = Name(), Name(), Name()
        count = 10 ** 100 + 1
        moves = plan_transfers(((a, -count), (b, count - 1), (c, 1)))
        self.assertEqual(moves, ((a, b, count - 1), (a, c, 1)))

    def test_reject_invalid_amounts_ids_and_shapes(self):
        a, b = Name(), Name()
        for bad in (False, True, 0.0, 1.0, None, "1"):
            with self.assertRaisesRegex(TypeError, "integer"):
                plan_transfers([(a, bad)])
            with self.assertRaisesRegex(TypeError, "integer"):
                net_changes([(a, b, bad)])
        for bad in (0, -1):
            with self.assertRaisesRegex(ValueError, "positive"):
                net_changes([(a, b, bad)])
        for function in (net_changes, plan_transfers):
            for bad in (set(), frozenset(), {}, "", [()], [a], None):
                with self.assertRaises(TypeError):
                    function(bad)
        with self.assertRaisesRegex(TypeError, "Name"):
            plan_transfers([("a", -2), (b, 2)])
        with self.assertRaisesRegex(TypeError, "Name"):
            net_changes([(a, "b", 2)])
        other = Name(sort="other")
        with self.assertRaisesRegex(ValueError, "sort"):
            plan_transfers([(a, -1), (other, 1)])
        with self.assertRaisesRegex(ValueError, "sort"):
            net_changes([(a, b, 1), (other, other, 1)])
