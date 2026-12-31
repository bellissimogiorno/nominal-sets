"""Check circular recordings with repeated colours and different starting points.

See ../examples/rotation.py and ../docs/SLIGHTLY_INFINITE.md#rotation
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

from examples.rotation import accepts, cycle
from nominal_sets import Name, support, swap


class RotationTests(unittest.TestCase):
    def test_three_starts_share_one_state_but_reflection_changes_it(self):
        a, b, c = Name(), Name(), Name()
        first, reflected = (a, b, c), (a, c, b)
        state = cycle(first)
        self.assertEqual(state, {(a, b, c), (b, c, a), (c, a, b)})
        for start in state:
            self.assertEqual(cycle(start), state)
            self.assertTrue(accepts(start + first))
        self.assertEqual(support(first), support(reflected))
        self.assertTrue(state.isdisjoint(cycle(reflected)))
        self.assertFalse(accepts(first + reflected))
        self.assertTrue(accepts(swap(first + first, b, c)))

    def test_repeated_colours_are_allowed_and_spelling_does_not_identify_them(self):
        a, b = Name("red"), Name("red")
        self.assertEqual(cycle([a, a, a]), {(a, a, a)})
        self.assertTrue(accepts([a] * 6))
        self.assertFalse(accepts([a] * 5 + [b]))
        self.assertTrue(accepts([b, b, a, a, b, b]))
        self.assertFalse(accepts([b, b, a, a, a, b]))

    def test_states_are_exactly_the_possible_sets_of_endings(self):
        # In a palette of three colours there are 27 possible beginnings.
        # Three constant signals stand alone. Group the other 24 into
        # threes, one per starting point, giving 3 + 24 / 3 = 11 states.
        palette = (Name(), Name(), Name())
        triples = list(product(palette, repeat=3))
        self.assertEqual(len({cycle(t) for t in triples}), 11)
        for first in triples:
            # Read three successive items anywhere in two copies of the
            # signal. This oracle never calls the rotation constructor.
            doubled = first + first
            expected = {doubled[i:i + 3] for i in range(3)}
            endings = {t for t in triples if accepts(first + t)}
            self.assertEqual(endings, expected)
            self.assertEqual(cycle(first), expected)
            strict = {t for t in triples if accepts(first + t, distinct=True)}
            self.assertEqual(strict, expected if len(set(first)) == 3 else set())

    def test_requires_two_complete_recordings_of_names(self):
        a = Name()
        with self.assertRaisesRegex(TypeError, "distinct"):
            accepts((a,) * 6, distinct=1)
        for size in (0, 1, 2, 3, 4, 5, 7, 9):
            self.assertFalse(accepts([a] * size))
        for size in (0, 2, 4):
            with self.assertRaisesRegex(ValueError, "three names"):
                cycle([a] * size)
        for index in range(6):
            word = [a] * 6
            word[index] = "red"
            with self.assertRaisesRegex(TypeError, f"index {index}.*Name"):
                accepts(word)

    def test_both_entry_points_reject_unordered_or_text_recordings(self):
        for check, size in ((cycle, 3), (accepts, 6)):
            names = tuple(Name() for _ in range(size))
            for bad in (set(names), frozenset(names), dict.fromkeys(names), iter(names),
                        "a" * size, b"a" * size, bytearray(size), "", set()):
                with self.subTest(check=check.__name__, value=bad):
                    with self.assertRaisesRegex(TypeError, "in order"):
                        check(bad)
            with self.assertRaisesRegex(TypeError, "Name"):
                check(["red"] * size)
            with self.assertRaisesRegex(ValueError, f"one sort.*'default'.*index {size-1}.*'number'"):
                check((*names[:-1], Name(sort="number")))
