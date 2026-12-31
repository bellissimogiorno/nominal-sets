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

    def test_preloaded_installation_cannot_stand_in_for_this_checkout(self):
        # Simulate the effect of a startup hook without installing anything.
        script = (
            "import runpy, sys, types\n"
            "other = types.ModuleType('nominal_sets')\n"
            "other.__file__ = 'earlier/nominal_sets/__init__.py'\n"
            "sys.modules['nominal_sets'] = other\n"
            "entry = sys.argv.pop()\n"
            "runpy.run_path(entry, run_name='__main__')\n"
        )
        for entry in (HERE / "test_core.py", HERE.parent / "tools/run_suite.py"):
            with self.subTest(entry=entry):
                run = subprocess.run([sys.executable, "-I", "-B", "-S", "-c", script, entry],
                                     capture_output=True, encoding="utf-8", timeout=30)
                self.assertEqual(run.returncode, 2, run.stderr)
                self.assertIn("No tests ran", run.stderr)
                self.assertIn("another copy", run.stderr)
                self.assertNotIn("Traceback", run.stderr)

    def test_preloaded_test_package_cannot_supply_a_passing_test(self):
        # A real startup hook can preload tests without importing nominal_sets.
        script = (
            "import runpy, sys, types, unittest\n"
            "pkg = sys.modules['tests'] = types.ModuleType('tests')\n"
            "pkg.__file__ = 'other/tests/__init__.py'\n"
            "mod = sys.modules['tests.test_core'] = pkg.test_core = types.ModuleType('tests.test_core')\n"
            "mod.Check = type('Check', (unittest.TestCase,), {'test_pass': lambda self: None})\n"
            "runpy.run_path(sys.argv.pop(), run_name='__main__')\n"
        )
        run = subprocess.run([sys.executable, "-I", "-B", "-S", "-c", script, HERE / "test_core.py"],
                             capture_output=True, encoding="utf-8", timeout=30)
        self.assertEqual(run.returncode, 2, run.stderr)
        self.assertIn("another copy of tests", run.stderr)
        self.assertNotIn("OK", run.stdout)

    def test_incomplete_source_cannot_silently_select_another_installation(self):
        # Put a complete library later on the path. Without the local
        # __init__.py it wins Python's search even when src/ comes first.
        start = ("import runpy, sys\n"
                 "sys.path.insert(0, sys.argv.pop(1))\n"
                 "runpy.run_path(sys.argv.pop(1), run_name='__main__')\n")
        commands = (
            "tests/test_core.py", "tools/run_suite.py", "examples/route.py", "examples/__main__.py",
            "src/nominal_sets/properties/names.py", "src/nominal_sets/properties/__main__.py",
            "optional/onnx_loop/with_onnx.py",
        )
        with tempfile.TemporaryDirectory() as folder:
            for name in (*commands, "tests/_direct.py", "examples/__init__.py", "VERSION",
                         "src/nominal_sets/properties/__init__.py"):
                path = Path(folder) / name
                path.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(HERE.parent / name, path)
            for entry in commands:
                with self.subTest(entry=entry):
                    run = subprocess.run(
                        [sys.executable, "-I", "-B", "-S", "-c", start, HERE.parent / "src", entry],
                        cwd=folder, capture_output=True, encoding="utf-8", timeout=30,
                    )
                    self.assertNotEqual(run.returncode, 0)
                    self.assertIn("Incomplete source tree", run.stderr)
                    self.assertIn("__init__.py", run.stderr)
                    self.assertNotIn("Traceback", run.stderr)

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
            (package / "__init__.py").touch()
            shutil.copy(HERE.parent / "src/nominal_sets/__main__.py", package)
            run = self.launch(tests / "_direct.py")
            (tests / "test_broken.py").write_text(
                "import unittest\nclass Demo(unittest.TestCase):\n"
                "    def test_pass(self): pass\n"
                "    def test_missing(self): self.skipTest('missing fixture')\n", encoding="utf-8")
            mixed = self.launch(tests / "_direct.py")
            self.assertEqual(mixed.returncode, 1)
            self.assertIn("Unexpected skip", mixed.stdout)
        self.assertEqual(run.returncode, 1)
        self.assertIn("deliberate failure", run.stdout)
        self.assertIn("FAILED", run.stdout)
