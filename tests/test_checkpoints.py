"""Check return trips and the translation between two sets of scanner IDs.

See ../examples/checkpoints.py and ../docs/SLIGHTLY_INFINITE.md#checkpoints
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

from examples.checkpoints import is_palindrome, return_map
from nominal_sets import Name, Permutation, swap


class CheckpointTests(unittest.TestCase):
    def test_empty_single_even_and_odd_trails(self):
        a, b = Name("gate"), Name("gate")
        for trail, basic, modified in (
            ([], True, False),
            ([a], True, True),
            ((a, a), True, False),
            ((a, b), False, False),
            ((a, b, a), True, False),
            ((a, b, b, a), True, False),
            ((a, b, a, b, a), True, True),
            ((a, b, a, a, a), False, False),
        ):
            with self.subTest(trail=trail):
                self.assertIs(is_palindrome(trail), basic)
                self.assertIs(is_palindrome(trail, middle_is_first=True), modified)

    def test_both_stack_tests_against_all_small_trails(self):
        ids = [Name(sort="checkpoint") for _ in range(3)]
        for length in range(8):
            for trail in product(ids, repeat=length):
                basic = trail == trail[::-1]
                modified = basic and length % 2 == 1 and trail[0] == trail[length // 2]
                self.assertEqual(is_palindrome(trail), basic)
                self.assertEqual(is_palindrome(trail, middle_is_first=True), modified)

    def test_long_trail_uses_no_python_recursion(self):
        a, b = Name(), Name()
        outward = (a, b) * 5000
        trail = outward + (a,) + outward[::-1]
        self.assertTrue(is_palindrome(trail, middle_is_first=True))
        self.assertFalse(is_palindrome(trail[:-1] + (b,)))

    def test_unequal_legs_still_validate_both_scanners(self):
        a = Name(sort="station")
        self.assertIsNone(return_map((a,) * 10_000, [a]))
        with self.assertRaisesRegex(ValueError, "sort"):
            return_map((a, a), [Name(sort="product")])
        with self.assertRaisesRegex(TypeError, "index 1"):
            return_map([], [a, "typo"])

    def test_translation_preserves_every_occurrence_and_is_reversible(self):
        a, b, x, y = (Name("gate", sort="stop") for _ in range(4))
        there = [a, b, b]
        back = (x, x, y)
        rename = return_map(there, back)
        self.assertIsInstance(rename, Permutation)
        self.assertEqual(rename.apply((a, b)), (y, x))
        self.assertEqual(rename.inverse().apply(back), tuple(reversed(there)))
        self.assertEqual(there, [a, b, b])
        # The scanners may also share some IDs. A change on one side
        # can be completed to a permutation of the whole set of names.
        shared = swap(back, x, a)
        self.assertEqual(return_map(there, shared).apply((a, b)), (y, a))
        self.assertIsNone(return_map(there, (x, y, x)))  # split one ID
        self.assertIsNone(return_map(there, (x, x, x)))  # merge two IDs
        self.assertIsNone(return_map(there, (x, x)))     # omitted scan
        self.assertIsNone(return_map([], [x]))
        self.assertEqual(return_map([], ()), Permutation())

    def test_all_short_scans_against_pairwise_equality(self):
        ids = [Name("same hint") for _ in range(3)]
        for scans in product(ids, repeat=6):
            outward, homeward = scans[:3], scans[3:]
            expected = all((outward[2 - i] == outward[2 - j]) == (homeward[i] == homeward[j])
                           for i, j in ((0, 1), (0, 2), (1, 2)))
            rename = return_map(outward, homeward)
            self.assertEqual(rename is not None, expected)
            if rename is not None:
                self.assertEqual(rename.apply(outward[::-1]), homeward)

    def test_each_input_requires_an_ordered_sequence_of_names_of_one_sort(self):
        a, b = Name(), Name(sort="other")
        for check in (is_palindrome, lambda xs: return_map(xs, []), lambda xs: return_map([], xs)):
            for bad in ("", b"", bytearray(), {a}, frozenset(), {}, None, iter([a]), [a, 0]):
                with self.assertRaisesRegex(TypeError, "Name"):
                    check(bad)
            with self.assertRaisesRegex(ValueError, "sort"):
                check((a, b))
        with self.assertRaisesRegex(ValueError, "sort"):
            return_map([a], [b])
        with self.assertRaisesRegex(TypeError, "middle_is_first"):
            is_palindrome([a], middle_is_first=1)
