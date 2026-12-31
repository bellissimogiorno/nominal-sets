"""Check whether two lists of parcel deliveries disagree on order.

See ../examples/parcels.py and ../docs/SLIGHTLY_INFINITE.md#parcels
https://github.com/bellissimogiorno/nominal-sets/blob/main/docs/SLIGHTLY_INFINITE.md#parcels
"""

if __name__ == "__main__":
    from pathlib import Path
    from runpy import run_path
    helper = Path(__file__).resolve().with_name("_direct.py")
    if not helper.is_file():
        raise SystemExit(f"No tests ran. Incomplete source tree. Restore {helper}.")
    run = run_path(str(helper))["run"]
    raise SystemExit(run(__file__, __doc__))

from itertools import combinations, permutations
import unittest
from weakref import WeakSet

from examples.parcels import reversed_pair, scan_pattern
from nominal_sets import Name, orbit_key, swap


class ParcelTests(unittest.TestCase):
    def test_ordered_dictionary_keys_and_an_unordered_empty_set(self):
        a, b = Name(), Name()
        for operation in (scan_pattern, reversed_pair):
            with self.assertRaisesRegex(TypeError, "loaded.*ordered"):
                operation(WeakSet(), ())
            with self.assertRaisesRegex(TypeError, "unloaded.*ordered"):
                operation((a, b), None)
        # A scanner can implement the sequence protocol without __iter__.
        class Scanner:
            def __getitem__(self, index):
                return (b, a)[index]

        self.assertEqual(reversed_pair(dict.fromkeys([a, b]).keys(), Scanner()), (a, b))

    def test_zero_one_and_unchanged_scans_have_no_reversal(self):
        for size in range(4):
            loaded = [Name() for _ in range(size)]
            self.assertIsNone(reversed_pair(iter(loaded), iter(loaded)))

    def test_first_reversed_neighbours_may_come_out_far_apart(self):
        a, b, c, d = (Name("box") for _ in range(4))
        self.assertEqual(reversed_pair([a, b, c, d], [c, d, a, b]), (b, c))
        self.assertEqual(reversed_pair([a, b, c, d], [d, c, b, a]), (a, b))

    def test_all_sharing_patterns_for_two_nonrepeating_triples(self):
        ids = tuple(Name("parcel") for _ in range(6))
        loaded = ids[:3]
        by_key, by_pattern = {}, {}
        for unloaded in permutations(ids, 3):
            key = orbit_key((loaded, unloaded))
            pattern = scan_pattern(iter(loaded), iter(unloaded))
            self.assertEqual(by_key.setdefault(key, pattern), pattern)
            self.assertEqual(by_pattern.setdefault(pattern, key), key)
        # 1 + 9 + 18 + 6 patterns with zero, one, two or three shared IDs.
        self.assertEqual(len(by_pattern), 34)
        self.assertEqual(scan_pattern(loaded, (ids[2], ids[0], ids[3])), (2, 0, None))
        self.assertEqual(scan_pattern([], []), ())

    def test_partial_matches_still_require_ordered_distinct_ids(self):
        a, b = Name(), Name()
        for before, after in (([a], []), ([a, a], [a, b]), ([a, b], [b, b]),
                              ([a], [Name(sort="another")])):
            with self.assertRaises(ValueError):
                scan_pattern(before, after)

    def test_small_permutations_against_all_possible_pairs(self):
        # Brute force the paper's two marked positions. It does not
        # require the pair to be neighbours in either scan.
        loaded = [Name("same hint") for _ in range(5)]
        for unloaded in permutations(loaded):
            witnesses = {(x, y) for x, y in combinations(loaded, 2)
                         if unloaded.index(x) > unloaded.index(y)}
            answer = reversed_pair(iter(loaded), iter(unloaded))
            if witnesses:
                self.assertIn(answer, witnesses)
            else:
                self.assertIsNone(answer)

    def test_duplicate_even_after_a_reversed_pair_is_an_error(self):
        a, b = Name(), Name()
        with self.assertRaisesRegex(ValueError, "loaded repeats"):
            reversed_pair([a, b, a], [b, a])
        with self.assertRaisesRegex(ValueError, "unloaded repeats"):
            reversed_pair([a, b], [b, a, b])

    def test_unmatched_ids_include_same_hint_and_same_count(self):
        a, b = Name("a"), Name("b")
        for scan, counts in (([b], "1 missing and 0 extra"),
                             ([b, a, Name()], "0 missing and 1 extra"),
                             ([b, Name("a")], "1 missing and 1 extra")):
            with self.assertRaisesRegex(ValueError, counts):
                reversed_pair([a, b], scan)

    def test_input_must_keep_order_and_use_names(self):
        a, b = Name("a"), Name("b")
        for scan in ("", bytearray(), {a, b}, frozenset({a, b}), [a, "b"], [a, []]):
            with self.assertRaisesRegex(TypeError, "Name"):
                reversed_pair([a, b], scan)

    def test_only_joint_renaming_preserves_the_correlation(self):
        a, b, x = Name(), Name(), Name()
        loaded, unloaded = [a, b], [b, a]
        self.assertEqual(orbit_key(loaded), orbit_key(unloaded))
        scans = loaded, unloaded
        self.assertNotEqual(orbit_key(scans), orbit_key((loaded, loaded)))
        renamed = swap(scans, a, x)
        self.assertEqual(orbit_key(renamed), orbit_key(scans))
        self.assertEqual(reversed_pair(*renamed), swap(reversed_pair(*scans), a, x))
        with self.assertRaisesRegex(ValueError, "same Name"):
            reversed_pair(loaded, renamed[1])
