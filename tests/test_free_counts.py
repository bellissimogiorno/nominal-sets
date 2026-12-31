"""Count free uses of names in shared data and under binders."""

if __name__ == "__main__":
    from pathlib import Path
    from runpy import run_path
    helper = Path(__file__).resolve().with_name("_direct.py")
    if not helper.is_file():
        raise SystemExit(f"No tests ran. Incomplete source tree. Restore {helper}.")
    run = run_path(str(helper))["run"]
    raise SystemExit(run(__file__, __doc__))

from unittest import TestCase

from nominal_sets import Abs, Name, Nom, closure, equivariant, free_counts, support, supported


class FreeCounts(TestCase):
    def test_shadowing_and_shared_subtrees(self):
        x, y, z = Name("x"), Name("x"), Name("z")
        pair = {"fields": [x, y, z, x]}
        block = Abs(x, (Nom((x, y), pair), pair))
        tree = (block, pair, pair)
        self.assertEqual(free_counts(block), {z: 2, y: 1})
        self.assertEqual(free_counts(tree), {x: 4, y: 3, z: 4})
        self.assertEqual(free_counts(tree).keys(), support(tree))

    def test_repeated_fragment_across_a_wide_list_and_a_binder(self):
        x, y = Name(), Name()
        pair = [x, y]
        # The same pair occurs before, inside and after a scope. Distinct
        # intervening containers prevent relying on one group of neighbours.
        tree = [pair] * 50 + [[i] for i in range(100)] + [Abs(x, [pair] * 70)] + [pair] * 30
        self.assertEqual(free_counts(tree), {x: 80, y: 150})
        self.assertEqual(support(tree), {x, y})

    def test_only_exact_counts_multiply_paths_through_repeated_groups(self):
        x, y = Name("x"), Name("y")
        # Force distinct batches with many children between two uses.
        branch = [x, y, x]
        shared = [branch] * 13 + [Name() for _ in range(80)] + [branch] * 7
        tree = [Abs(y, shared)] * 9 + [Abs(x, shared)] * 4 + [shared] * 3
        counts = free_counts(tree)
        self.assertEqual((counts[x], counts[y]), (480, 140))
        self.assertTrue(all(counts[n] == 16 for n in shared[13:-7]))
        self.assertEqual(support(tree), counts.keys())

    def test_many_declarations_with_no_new_free_names(self):
        names = tuple(Name() for _ in range(128))
        self.assertFalse(support(Nom(names, 42)))
        # All of these keys already exist. A private occurrence must
        # restore the previous count even when no keys need removing.
        data = (names, Nom(names, names * 2))
        self.assertEqual(free_counts(data), dict.fromkeys(names, 1))

    def test_sort_selection_and_distinct_identities(self):
        x, y, a = Name("x"), Name("x"), Name("x", sort="type")
        term = (x, x, y, a, Abs(a, a))
        self.assertEqual(free_counts(term, sort="default"), {x: 2, y: 1})
        self.assertEqual(free_counts(term, sort="type"), {a: 1})
        self.assertEqual(free_counts(term, sort="unused"), {})
        with self.assertRaises(ValueError):
            free_counts((), sort="")
        with self.assertRaises(TypeError):
            free_counts((), sort=1)

    def test_functions_are_counted_by_their_representation(self):
        x, y = Name(), Name()
        fn = closure(lambda pair: pair[0], (x, x, Abs(x, x)))
        self.assertEqual(free_counts(fn), {x: 2})
        self.assertEqual(free_counts(Abs(x, fn).instantiate((y, y))), {y: 4})
        declared = supported(lambda: (x, x), x, x, y)
        self.assertEqual(free_counts(declared), {x: 1, y: 1})
        with self.assertRaisesRegex(TypeError, "opaque function"):
            free_counts(lambda: x)
        partial = equivariant(lambda: x, sort="type")
        self.assertEqual(free_counts(partial, sort="type"), {})
        with self.assertRaisesRegex(TypeError, "opaque function"):
            free_counts(partial)

    def test_deep_binders_and_cycles(self):
        x, y = Name(), Name()
        value = (x, y, x)
        for _ in range(2000):
            value = Abs(y, value)
        self.assertEqual(free_counts(value), {x: 2})
        cycle = []
        cycle.append(Abs(x, cycle))
        with self.assertRaisesRegex(ValueError, "cyclic"):
            free_counts(cycle)
