"""Use Hypothesis to check the six book lessons against independent answers.

Run from a checkout with the test extra. See ../docs/SLIGHTLY_INFINITE.md#testing
https://github.com/bellissimogiorno/nominal-sets/blob/main/docs/SLIGHTLY_INFINITE.md#testing
"""

if __name__ == "__main__":
    from pathlib import Path
    from runpy import run_path
    helper = Path(__file__).resolve().with_name("_direct.py")
    if not helper.is_file():
        raise SystemExit(f"No tests ran. Incomplete source tree. Restore {helper}.")
    run = run_path(str(helper))["run"]
    raise SystemExit(run(__file__, __doc__))

from fractions import Fraction
from importlib.util import find_spec
from itertools import combinations
import unittest

from examples.balances import net_changes, plan_transfers
from examples.checkpoints import is_palindrome, return_map
from examples.intervals import conflicts, schedule_key
from examples.parcels import reversed_pair, scan_pattern
from examples.rotation import accepts, cycle
from examples.shifts import adjacent_checker, rota_checker, shortest_rota, valid_rota
from nominal_sets import Name, orbit_key, swap


def identities(count):
    """Different IDs can have identical display text."""
    return tuple(Name("id") for _ in range(count))


if find_spec("hypothesis") is not None:
    from hypothesis import example, given, strategies as st

    # Shrink small integers rather than generated Name identities. A repeated
    # integer becomes the same object every time it occurs in this example.
    letter = st.integers(0, 5)
    triple = st.tuples(letter, letter, letter)

    class BookProperties(unittest.TestCase):
        # The transition tables can be reused. Each run has its own state.
        # Build them once and check that each word starts from the initial state.
        triples = rota_checker()
        adjacent = adjacent_checker()

        @example(log=[0, 3, 5, 5, 1, 4, 3, 1, 1, 1])
        @given(st.lists(letter, max_size=100))
        def test_rule_agrees_with_every_triple_in_the_original_log(self, log):
            ids = identities(6)
            expected = all(x != y and y != z and z != x
                           for x, y, z in zip(log, log[1:], log[2:]))
            rota = [ids[i] for i in log]
            self.assertEqual(valid_rota(rota), expected)
            self.assertEqual(self.triples.accepts(iter(rota)), expected)
            self.assertEqual(self.adjacent.accepts(iter(rota)),
                             all(x != y for x, y in zip(log, log[1:])))

        @given(st.tuples(letter, letter, letter, letter), letter, letter)
        def test_a_renamed_problem_has_the_same_solution_pattern(self, slots, i, j):
            ids = identities(6)
            a, b, c, d = (ids[k] for k in slots)
            problem = ((a, b), (c, d))
            renamed = swap(problem, ids[i], ids[j])
            plan = shortest_rota(*problem)
            other = shortest_rota(*renamed)
            # Independent calls may allocate different helpers. Compare the
            # solution together with the original request to pin its endpoints.
            self.assertEqual(orbit_key((problem, plan)), orbit_key((renamed, other)))

        @given(triple, triple, letter, letter)
        def test_rotation_matches_a_window_in_the_repeated_signal(self, left, right, i, j):
            ids = identities(6)
            word = tuple(ids[k] for k in left + right)
            expected = any((left * 2)[p:p + 3] == right for p in range(3))
            self.assertEqual(accepts(word), expected)
            self.assertEqual(accepts(word, distinct=True), expected and len(set(left)) == 3)
            self.assertEqual(cycle(word[:3]) == cycle(word[3:]), expected)
            self.assertEqual(accepts(swap(word, ids[i], ids[j])), expected)

        @given(triple, st.integers(0, 2))
        def test_changing_a_shared_colour_in_only_one_camera_breaks_a_match(self, left, offset):
            ids = identities(6)
            first = tuple(ids[k] for k in left)
            other = first[offset:] + first[:offset]
            self.assertTrue(accepts(first + other))
            self.assertFalse(accepts(first + swap(other, first[0], Name("id"))))

        @given(st.permutations(tuple(range(8))))
        def test_parcel_witness_and_renaming(self, order):
            loaded = identities(len(order))
            unloaded = tuple(loaded[i] for i in order)
            answer = reversed_pair(loaded, unloaded)
            self.assertEqual(scan_pattern(loaded, unloaded), tuple(order))
            partial = tuple(Name() if i % 2 else loaded[i] for i in order)
            self.assertEqual(scan_pattern(loaded, partial),
                             tuple(None if i % 2 else i for i in order))
            inversions = {(loaded[x], loaded[y]) for x, y in combinations(range(len(order)), 2)
                          if order.index(x) > order.index(y)}
            if inversions:
                self.assertIn(answer, inversions)
            else:
                self.assertIsNone(answer)
            old, replacement = loaded[0], Name("id")
            renamed = swap((loaded, unloaded), old, replacement)
            self.assertEqual(reversed_pair(*renamed), swap(answer, old, replacement))

        @given(st.permutations(tuple(range(6))), letter)
        def test_witness_cannot_hide_a_missing_or_duplicate_parcel(self, order, j):
            loaded = identities(len(order))
            unloaded = [loaded[i] for i in order]
            self.assertRaises(ValueError, reversed_pair, loaded, unloaded + [unloaded[j]])
            del unloaded[j]
            self.assertRaises(ValueError, reversed_pair, loaded, unloaded)

        @given(st.lists(letter, max_size=60))
        def test_stack_and_middle_agree_with_reversing_the_trail(self, log):
            ids = identities(6)
            trail = [ids[i] for i in log]
            palindrome = log == log[::-1]
            centred = len(log) % 2 == 1 and log[len(log) // 2] == log[0]
            self.assertEqual(is_palindrome(trail), palindrome)
            self.assertEqual(is_palindrome(trail, middle_is_first=True), palindrome and centred)

        @given(st.lists(st.tuples(letter, letter), max_size=15))
        def test_scanner_translation_preserves_and_reflects_every_equality(self, rows):
            ids = identities(6)
            outward = [ids[x] for x, _ in reversed(rows)]
            homeward = tuple(ids[y] for _, y in rows)
            match = return_map(outward, homeward)
            possible = all((x == u) == (y == v) for (x, y), (u, v) in combinations(rows, 2))
            self.assertEqual(match is not None, possible)
            if match is not None:
                self.assertEqual(match.apply(tuple(reversed(outward))), homeward)

        @given(st.lists(st.tuples(letter, st.integers(-1000, 1000)), max_size=24), letter)
        def test_balanced_requests_are_realised_and_rename_as_a_whole(self, rows, i):
            ids = identities(6)
            changes = [(ids[j], n) for j, n in rows]
            changes.append((ids[i], -sum(n for _, n in rows)))
            wanted = {d: sum(n for name, n in changes if name == d) for d in ids}
            plan = plan_transfers(changes)
            self.assertEqual(dict(net_changes(plan)), {d: n for d, n in wanted.items() if n})
            self.assertTrue(all(wanted[a] < 0 < wanted[b] and n > 0 for a, b, n in plan))
            fresh = Name("id")
            self.assertEqual(plan_transfers(swap(changes, ids[i], fresh)), swap(plan, ids[i], fresh))

        @given(st.lists(st.tuples(letter, letter, st.integers(1, 10000)), max_size=24))
        def test_every_transfer_conserves_stock_and_a_shortage_is_rejected(self, rows):
            ids = identities(6)
            moves = [(ids[i], ids[j], n) for i, j, n in rows]
            net = net_changes(moves)
            self.assertEqual(sum(n for _, n in net), 0)
            self.assertRaises(ValueError, plan_transfers, net + ((ids[0], -1),))

        @given(st.lists(st.tuples(letter, st.integers(-20, 20), st.integers(1, 20)), max_size=12))
        def test_overlaps_survive_room_renaming_and_nonlinear_retiming(self, rows):
            ids = identities(6)
            bookings = [(ids[i], start, start + size) for i, start, size in rows]
            # Cubing preserves the order of these finitely many instants.
            # On all rationals it need not be onto (Example 38).
            renamed = [(ids[5-i], Fraction(start**3, 7), Fraction((start + size)**3, 7))
                       for i, start, size in rows]
            self.assertEqual(schedule_key(bookings), schedule_key(renamed))
            self.assertEqual(conflicts(bookings), conflicts(renamed))

        @given(st.lists(st.tuples(letter, letter, st.integers(1, 6)), max_size=16))
        def test_integer_endpoints_against_halfway_probes(self, rows):
            ids = identities(6)
            bookings = [(ids[i], start, start + size) for i, start, size in rows]
            # Each nonempty intersection with integer endpoints contains
            # at least one half-integer. Index the unit spans by their left ends.
            occupied = [{(i, t) for t in range(start, start + size)} for i, start, size in rows]
            expected = tuple((i, j) for i, j in combinations(range(len(rows)), 2)
                             if occupied[i] & occupied[j])
            self.assertEqual(conflicts(bookings), expected)
