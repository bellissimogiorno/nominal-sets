"""Check direct test runs, missing dependencies and diagnostics for failures."""

if __name__ == "__main__":
    from pathlib import Path
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from _direct import run
    raise SystemExit(run(__file__, __doc__))

import ast
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parent


class DirectTests(unittest.TestCase):
    def launch(self, script, *args):
        # Run from outside the checkout, with no installed packages or
        # environment-provided import path, as on a clean machine.
        with tempfile.TemporaryDirectory() as folder:
            return subprocess.run(
                [sys.executable, "-I", "-S", "-B", HERE / script, *args], cwd=folder,
                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, encoding="utf-8",
            )

    def test_all_scripts_have_an_introduction_and_an_entry_point(self):
        for script in HERE.glob("test_*.py"):
            with self.subTest(script=script.name):
                tree = ast.parse(script.read_text("utf-8"))
                self.assertTrue(ast.get_docstring(tree))
                self.assertTrue(any(isinstance(node, ast.If) and "__main__" in ast.unparse(node.test)
                                    for node in tree.body))

    def test_direct_run_uses_local_examples_and_reports_results(self):
        run = self.launch("test_graph_example.py")
        self.assertEqual(run.returncode, 0, run.stdout)
        self.assertIn("private relay", run.stdout)
        self.assertIn("Local tests only", run.stdout)
        self.assertRegex(run.stdout, r"Ran [1-9]\d* tests?")
        self.assertTrue(run.stdout.strip().endswith("OK"), run.stdout)

    def test_list_then_run_one_and_reject_an_empty_selection(self):
        script = "test_core.py"
        listing = self.launch(script, "--list")
        self.assertEqual(listing.returncode, 0, listing.stdout)
        self.assertIn("No tests ran", listing.stdout)
        first = next(line for line in listing.stdout.splitlines() if line.startswith("tests.test_core."))
        run = self.launch(script, "-k", first, "-v")
        self.assertEqual(run.returncode, 0, run.stdout)
        self.assertIn("Ran 1 test in", run.stdout)
        self.assertIn(first.split(".")[-1], run.stdout)
        bad = self.launch(script, "-k", "not_a_real_test_name")
        self.assertNotEqual(bad.returncode, 0)
        self.assertIn("No tests selected", bad.stdout)

    def test_optional_files_explain_missing_hypothesis(self):
        for script in ("test_book_properties.py", "test_counter_properties.py", "test_properties.py"):
            with self.subTest(script=script):
                run = self.launch(script)
                self.assertNotEqual(run.returncode, 0)
                self.assertIn("No tests ran", run.stdout)
                self.assertIn('-m pip install "hypothesis', run.stdout)
                self.assertNotIn("Traceback", run.stdout)
                help_text = self.launch(script, "--help")
                self.assertEqual(help_text.returncode, 0, help_text.stdout)
                self.assertIn("--list", help_text.stdout)
                self.assertNotIn("Ran ", help_text.stdout)

        only_skips = self.launch("_direct.py", "-k", "tests.test_properties")
        self.assertNotEqual(only_skips.returncode, 0)
        self.assertIn("No checks ran", only_skips.stdout)

    def test_failing_assertion_produces_a_nonzero_exit_and_a_report(self):
        with tempfile.TemporaryDirectory() as root:
            tests = Path(root) / "tests"
            tests.mkdir()
            (tests / "__init__.py").touch()
            (tests / "test_broken.py").write_text(
                "import unittest\n"
                "class Demo(unittest.TestCase):\n"
                "    def test_failure(self): self.fail('deliberate failure')\n",
                encoding="utf-8",
            )
            shutil.copy(HERE / "_direct.py", tests)
            # The helper uses the package's cross-platform command formatter
            # to show how to install Hypothesis on this clean interpreter.
            package = Path(root) / "src" / "nominal_sets"
            package.mkdir(parents=True)
            shutil.copy(HERE.parent / "src/nominal_sets/__main__.py", package)
            run = self.launch(tests / "_direct.py")
        self.assertEqual(run.returncode, 1)
        self.assertIn("deliberate failure", run.stdout)
        self.assertIn("FAILED", run.stdout)
