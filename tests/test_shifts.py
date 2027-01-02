"""Check shift schedules and the shortest changes between valid teams.

See ../examples/shifts.py and ../docs/SLIGHTLY_INFINITE.md#shifts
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

from examples.shifts import adjacent_checker, rota_checker, shortest_rota, valid_rota
from nominal_sets import Name


def minimum_length(start, end):
    """Solve independently by enumerating concrete schedules of up to six shifts."""
    if start == end:
        return 2
    if start[0] == start[1] or end[0] == end[1]:
        return None
    # First try a one-position overlap. Otherwise use zero, one or two
    # intervening workers. Two unused workers always suffice for distinct
    # endpoints, even if both original workers need to return in reverse.
    if start[1] == end[0] and start[0] != end[1]:
        return 3
    pool = (*start, *end, Name(), Name())
    for gap in range(3):
        for helpers in product(pool, repeat=gap):
            rota = start + helpers + end
            if all(x != y and y != z and x != z for x, y, z in zip(rota, rota[1:], rota[2:])):
                return len(rota)
    raise AssertionError("Two new helpers always allow a solution")


class ShiftTests(unittest.TestCase):
    def test_short_rotas_need_no_complete_triple(self):
        a, b = Name(), Name()
        for plan in [(), (a,), (a, a), (a, b)]:
            self.assertTrue(valid_rota(plan))
        self.assertEqual(shortest_rota([a, a], (a, a)), (a, a))
        self.assertIsNone(shortest_rota((a, a), (a, b)))
        self.assertIsNone(shortest_rota((a, b), (b, b)))

    def test_adjacent_and_triple_rules_disagree_in_both_directions(self):
        a, b = Name(), Name()
        adjacent, triples = adjacent_checker(), rota_checker()
        for word, expected in (((), (True, True)), ((a, a), (False, True)),
                               ((a, b, a), (True, False))):
            self.assertEqual((adjacent.accepts(word), triples.accepts(word)), expected)
        witness = adjacent.distinguish(triples)
        self.assertEqual(len(witness), 2)
        self.assertEqual(witness[0], witness[1])

    def test_check_all_windows_including_the_last(self):
        a, b, c = Name(), Name(), Name()
        self.assertTrue(valid_rota([a, b, c, a, b]))
        self.assertFalse(valid_rota([a, b, c, a, c]))
        self.assertFalse(valid_rota([a, b, a]))

    def test_all_equality_patterns_of_four_endpoint_slots(self):
        workers = [Name("worker", sort="staff") for _ in range(4)]
        for values in product(workers, repeat=4):
            start, end = values[:2], values[2:]
            expected = minimum_length(start, end)
            plan = shortest_rota(start, end)
            if expected is None:
                self.assertIsNone(plan)
            else:
                self.assertEqual(len(plan), expected)
                self.assertEqual((plan[:2], plan[-2:]), (start, end))
                self.assertTrue(all(p.sort == "staff" for p in plan))
                self.assertTrue(valid_rota(plan))

    def test_four_rules_accept_all_and_only_valid_short_streams(self):
        staff = [Name("same", sort="staff") for _ in range(3)]
        checker = rota_checker(sort="staff")
        for length in range(5):
            for shifts in product(staff, repeat=length):
                self.assertEqual(checker.accepts(iter(shifts)), valid_rota(shifts))
        self.assertRaisesRegex(ValueError, "sort", checker.accepts, [Name()])

    def test_rejected_log_does_not_affect_a_later_run(self):
        staff = [Name("id") for _ in range(6)]
        reported = [staff[i] for i in (0, 3, 5, 5, 1, 4, 3, 1, 1, 1)]
        long_word = (staff * 17)[:100]
        triples, adjacent = rota_checker(), adjacent_checker()
        for word, expected in ((reported, False), (long_word, True),
                               (long_word[:-1] + [long_word[-2]], False), ([], True)):
            self.assertEqual(valid_rota(word), expected)
            self.assertEqual(triples.accepts(iter(word)), expected)
            self.assertEqual(adjacent.accepts(iter(word)), expected)

    def test_input_errors_identify_the_problem(self):
        a, b = Name(), Name(sort="other")
        for bad in (None, "aa", {a}, (a, 0), (a, "a")):
            self.assertRaisesRegex(TypeError, "Name", shortest_rota, (a, a), bad)
        self.assertRaisesRegex(ValueError, "two", shortest_rota, [], (a, a))
        self.assertRaisesRegex(ValueError, "sort", shortest_rota, (a, a), (b, b))
        self.assertRaisesRegex(ValueError, "sort", valid_rota, [a, b])
