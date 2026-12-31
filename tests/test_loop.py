"""Check which definition a loop condition uses before and after a prefix change.

See ../examples/loop.py and ../docs/LOOP.md
"""

if __name__ == "__main__":
    from pathlib import Path
    from runpy import run_path
    helper = Path(__file__).resolve().with_name("_direct.py")
    if not helper.is_file():
        raise SystemExit(f"No tests ran. Incomplete source tree. Restore {helper}.")
    run = run_path(str(helper))["run"]
    raise SystemExit(run(__file__, __doc__))

from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
import re
import unittest

from examples.loop import condition, main, new_limit, old_limit, run, spellings
from nominal_sets import Abs, Name, alpha_eq, support


class LoopTests(unittest.TestCase):
    def test_the_two_opening_functions_choose_the_limits_used_by_the_lesson(self):
        # Run the actual text, then check the miniature Python functions
        # against the independently built terms at each pass.
        guide = Path(__file__).resolve().parents[1] / "docs/LOOP.md"
        text = guide.read_text(encoding="utf-8")
        blocks = re.findall(r"```python\n(.*?)```", text.split("## ", 1)[0], re.S)
        self.assertEqual(len(blocks), 2)
        namespace = {}
        for block in blocks:
            exec(compile(block, str(guide), "exec"), namespace)
        old, new = namespace["old_limit"], namespace["new_limit"]
        self.assertEqual((old(2), new(2)), (2, 2))
        self.assertEqual((old(3), new(3)), (2, 3))
        with redirect_stdout(StringIO()):
            versions = main()
        for n in (0, 1, 2, 3, 7):
            self.assertEqual((old_limit(n), new_limit(n)), (old(n), new(n)))
            for version, choose in (("before", old), ("renamed", old), ("captured", new)):
                with self.subTest(version=version, n=n):
                    step = versions[version].instantiate(n).instantiate(2)
                    for i in range(choose(n) + 1):
                        self.assertEqual(step.instantiate(i), ("Less", i, choose(n)))
                    self.assertEqual(run(versions[version], n), 2 * 2 ** (choose(n) + 1))

    def test_lesson_compares_the_conditions_it_leaves_at_the_prompt(self):
        out = StringIO()
        with redirect_stdout(out):
            objects = main()
        before, renamed, captured = (objects[key] for key in ("before", "renamed", "captured"))
        self.assertFalse(support((before, renamed, captured)))
        self.assertTrue(alpha_eq(before, renamed))
        self.assertFalse(alpha_eq(before, captured))
        self.assertIn("old_limit(2), new_limit(2)  give (2, 2)", out.getvalue())
        self.assertIn("old_limit(3), new_limit(3)  give (2, 3)", out.getvalue())
        self.assertIn("alpha_eq(before, renamed)  gives True", out.getvalue())
        self.assertIn("alpha_eq(before, captured)  gives False", out.getvalue())
        rows = [line.split() for line in out.getvalue().splitlines() if line.startswith(" ")]
        self.assertEqual(rows, [
            ["N", "before", "renamed", "captured"],
            ["2", "16", "16", "16"],
            ["1", "16", "16", "8"],
            ["0", "16", "16", "4"],
            ["3", "16", "16", "32"],
        ])

    def test_loop_results_match_the_onnx_table_without_optional_imports(self):
        root = Path(__file__).resolve().parents[1]
        guide = (root / "optional/onnx_loop/README.md").read_text(encoding="utf-8")
        table = guide.split("| N | Original | Renamed | Captured |\n", 1)[1].split("\n\n", 1)[0]
        rows = [tuple(map(int, line.strip("|").split("|"))) for line in table.splitlines()[1:]]
        self.assertEqual(len(rows), 4)
        self.assertEqual({row[0] for row in rows}, {0, 1, 2, 3})
        with redirect_stdout(StringIO()):
            versions = main()
        for n, original, correct, faulty in rows:
            with self.subTest(n=n):
                self.assertEqual((original, correct, faulty), (16, 16, 2 ** (n + 2)))
                self.assertEqual(run(versions["before"], n), original)
                self.assertEqual(run(versions["renamed"], n), correct)
                self.assertEqual(run(versions["captured"], n), faulty)

    def test_a_correct_binding_alone_cannot_establish_a_prefix_change(self):
        # Even "renamed = before" passes alpha_eq and every numerical check.
        # Inspect the actual names independently of the helper in the lesson.
        with redirect_stdout(StringIO()):
            versions = main()
        original = ("N", "p_N", "p_N")
        prefixed = tuple("p_" + name for name in original)
        for label, expected in (("before", original), ("renamed", prefixed),
                                ("captured", ("p_N", "p_p_N", "p_N"))):
            with self.subTest(version=label):
                term = versions[label]
                parameter, inner = term.open()
                limit, body = inner.open()
                iteration, (_, left, right) = body.open()
                self.assertEqual(iteration.hint, "i")
                self.assertIs(left, iteration)
                self.assertIs(right, parameter if label == "captured" else limit)
                self.assertEqual((parameter.hint, limit.hint, right.hint), expected)
                self.assertEqual(spellings(term), expected)

    def test_one_use_selects_a_binder_even_when_both_values_match(self):
        original = condition("N", "p_N", "p_N")
        captured = condition("p_N", "p_p_N", "p_N")
        fixed = condition("p_N", "p_p_N", "p_p_N")
        self.assertTrue(alpha_eq(original, fixed))
        self.assertFalse(alpha_eq(fixed, captured))
        for n in (0, 2):
            with self.subTest(n=n):
                self.assertEqual(fixed.instantiate(n).instantiate(2).instantiate(0), ("Less", 0, 2))
                self.assertEqual(captured.instantiate(n).instantiate(2).instantiate(0), ("Less", 0, n))

    def test_exchanging_spellings_preserves_a_consistent_use(self):
        # Probe all three slots with distinct markers. Equal hints keep us
        # from identifying a producer by its printed label.
        parameter, limit, iteration = Name("x"), Name("x"), Name("x")
        for a, b in (("x", "y"), ("y", "x"), ("a", "b")):
            for operand, expected in ((a, parameter), (b, limit)):
                with self.subTest(input=a, constant=b, operand=operand):
                    term = condition(a, b, operand)
                    self.assertEqual(spellings(term), (a, b, operand))
                    step = term.instantiate(parameter).instantiate(limit)
                    self.assertEqual(step.instantiate(iteration), ("Less", iteration, expected))

    def test_doubling_precedes_the_first_test_even_for_a_nonpositive_limit(self):
        fixed = condition("x", "y", "y")
        varying = condition("x", "y", "x")
        for n in range(-2, 10):
            with self.subTest(n=n):
                self.assertEqual(run(fixed, n), 16)
                self.assertEqual(run(varying, n), 2 ** (2 + max(0, n)))

    def test_ambiguous_or_unknown_names_cannot_choose_a_definition(self):
        for names in (("x", "x", "x"), ("", "y", "y"), ("x", "", "x")):
            with self.subTest(names=names), self.assertRaisesRegex(ValueError, "distinct"):
                condition(*names)
        for names in (("i", "x", "i"), ("x", "i", "i")):
            with self.subTest(names=names), self.assertRaisesRegex(ValueError, "reserved"):
                condition(*names)
        with self.assertRaisesRegex(ValueError, "Unknown operand 'z'"):
            condition("x", "y", "z")
        with self.assertRaisesRegex(TypeError, "strings"):
            condition("x", "y", Name("x"))

    def test_run_rejects_invalid_inputs_and_limits_the_number_of_passes(self):
        term = condition("x", "y", "x")
        for n in (True, 2.0, float("inf"), float("nan"), "2"):
            with self.subTest(n=n), self.assertRaisesRegex(TypeError, "integer"):
                run(term, n)
        self.assertEqual(run(term, 999), 2 ** 1001)
        with self.assertRaisesRegex(ValueError, "1,000 passes"):
            run(term, 1000)
        self.assertEqual(run(condition("x", "y", "y"), 1000), 16)

    def test_bad_bindings_cannot_hide_behind_equal_values(self):
        # A numerical sanity check of the first operand would accept x = i = 0.
        x, y, i = Name("x"), Name("y"), Name("i")
        for left, right in ((x, x), (x, y), (y, x), (i, i), (i, 2), (0, y)):
            term = Abs(x, Abs(y, Abs(i, ("Less", left, right))))
            for n in (0, 2, 3):
                with self.subTest(left=left, right=right, n=n), self.assertRaisesRegex(ValueError, "Less test"):
                    run(term, n)

    def test_run_checks_the_comparison_supplied_by_the_term(self):
        x, y, i = Name("x"), Name("y"), Name("i")
        for test in (("Greater", i, y), ("Less", x, y), ("Less", i, float("inf"))):
            term = Abs(x, Abs(y, Abs(i, test)))
            with self.subTest(test=test), self.assertRaisesRegex(ValueError, "Less test"):
                run(term, 3)
