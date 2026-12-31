"""Check room availability, endpoint order and which bookings overlap.

See ../examples/intervals.py and ../docs/SLIGHTLY_INFINITE.md#intervals
"""

if __name__ == "__main__":
    from pathlib import Path
    from runpy import run_path
    helper = Path(__file__).resolve().with_name("_direct.py")
    if not helper.is_file():
        raise SystemExit(f"No tests ran. Incomplete source tree. Restore {helper}.")
    run = run_path(str(helper))["run"]
    raise SystemExit(run(__file__, __doc__))

from collections import UserList
from fractions import Fraction
from itertools import combinations, product
import unittest

from examples.intervals import conflicts, ranked, schedule_key
from nominal_sets import Name


class IntervalTests(unittest.TestCase):
    def test_return_original_row_numbers_even_when_rooms_and_times_interleave(self):
        a, b = Name(), Name()
        rows = [(a, 9, 11), (b, 7, 8), (a, 8, 12), (b, 5, 9), (a, 9, 10), (a, 11, 13)]
        self.assertEqual(conflicts(rows), ((0, 2), (0, 4), (1, 3), (2, 4), (2, 5)))

    def test_many_touching_bookings_in_reverse_time_order(self):
        room = Name()
        rows = [(room, i, i + 1) for i in reversed(range(10_000))]
        self.assertEqual(conflicts(rows), ())

    def test_partial_overlap_containment_touch_and_empty(self):
        hall, other = Name("hall"), Name("hall")
        rows = [(hall, 0, 2), (hall, 1, 3), (hall, 2, 5), (hall, 1, 2), (other, 0, 5)]
        self.assertEqual(conflicts(UserList(rows)), ((0, 1), (0, 3), (1, 2), (1, 3)))
        self.assertEqual(conflicts([]), ())
        self.assertEqual(ranked([]), ())
        self.assertEqual(schedule_key([]), schedule_key(()))

    def test_exact_times_and_joint_ranks(self):
        room = Name()
        tiny = Fraction(1, 10**50)
        rows = [(room, -1, 1), (room, Fraction(1), 1 + tiny)]
        self.assertEqual(conflicts(rows), ())
        self.assertEqual(ranked(rows), ((room, 0, 1), (room, 1, 2)))
        overlap = [(room, -1, 1 + tiny), (room, 1, 2)]
        self.assertEqual(conflicts(overlap), ((0, 1),))
        self.assertNotEqual(schedule_key(rows), schedule_key(overlap))

    def test_classification_by_all_pairwise_comparisons(self):
        # For two proper intervals, four ordered points suffice to realise
        # every possible pattern, including ties. Compare the key with a
        # direct description in terms of all six endpoint comparisons.
        a, b = Name("room"), Name("room")
        pairs = list(combinations(range(4), 2))
        by_shape, by_key = {}, {}
        for first, second, left, right in product(pairs, pairs, (a, b), (a, b)):
            rows = [(left, *first), (right, *second)]
            key = schedule_key(rows)
            shape = left == right, tuple((x > y) - (x < y)
                                         for x, y in combinations(first + second, 2))
            self.assertEqual(by_shape.setdefault(shape, key), key)
            self.assertEqual(by_key.setdefault(key, shape), shape)
        self.assertEqual(len(by_key), 26)

    def test_room_identity_and_row_numbers_are_part_of_the_key(self):
        a, b = Name("A"), Name("A")
        old = [(a, 1, 3), (a, 2, 4)]
        new = [(b, 10, 80), (b, 11, 99)]
        self.assertEqual(schedule_key(old), schedule_key(new))
        self.assertNotEqual(schedule_key(old), schedule_key(old[::-1]))
        self.assertNotEqual(schedule_key(old), schedule_key([old[0], (b, 2, 4)]))

    def test_fail_early_even_for_a_single_booking(self):
        room = Name()
        for operation in (conflicts, schedule_key, ranked):
            for bad in ("", {(room, 1, 2)}, [("hall", 1, 2)], [(room, 1)],
                        [(room, True, 2)], [(room, 1, 2.5)]):
                with self.assertRaises(TypeError):
                    operation(bad)
            for start, end in ((1, 1), (2, 1)):
                with self.assertRaisesRegex(ValueError, "before"):
                    operation([(room, start, end)])
            with self.assertRaisesRegex(ValueError, "sort"):
                operation([(room, 1, 2), (Name(sort="other"), 2, 3)])
