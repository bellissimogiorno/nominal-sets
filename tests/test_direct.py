"""Check direct test runs, missing dependencies and diagnostics for failures."""

if __name__ == "__main__":
    from pathlib import Path
    from runpy import run_path
    helper = Path(__file__).resolve().with_name("_direct.py")
    if not helper.is_file():
        raise SystemExit(f"No tests ran. Incomplete source tree. Restore {helper}.")
    run = run_path(str(helper))["run"]
    raise SystemExit(run(__file__, __doc__))

import ast
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

from tests._checks import CommandCase, ROOT

HERE = ROOT / "tests"


class DirectTests(CommandCase):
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
        self.assert_contains(run.stdout, "private relay", "Local tests only")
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
        self.assert_contains(run.stdout, "Ran 1 test in", first.split(".")[-1])
        bad = self.launch(script, "-k", "not_a_real_test_name")
        self.assertNotEqual(bad.returncode, 0)
        self.assertIn("No tests selected", bad.stdout)

    def test_preloaded_installation_cannot_stand_in_for_this_checkout(self):
        for entry in (HERE / "test_core.py", ROOT / "tools/run_suite.py"):
            self.assert_foreign_install_blocked(entry)

    def test_preloaded_test_package_cannot_supply_a_passing_test(self):
        # A real startup hook can preload tests without importing nominal_sets.
        setup = (
            "pkg = sys.modules['tests'] = types.ModuleType('tests')\n"
            "pkg.__file__ = 'other/tests/__init__.py'\n"
            "mod = sys.modules['tests.test_core'] = pkg.test_core = types.ModuleType('tests.test_core')\n"
            "mod.Check = type('Check', (unittest.TestCase,), {'test_pass': lambda self: None})\n"
        )
        self.assert_blocked(HERE / "test_core.py", "another copy of tests", setup=setup)

    def test_preloaded_sql_checker_cannot_supply_a_passing_test(self):
        # A previously imported checker need not have imported nominal_sets.
        with tempfile.TemporaryDirectory() as folder:
            shutil.copytree(ROOT / "optional", Path(folder) / "optional",
                            ignore=shutil.ignore_patterns("__pycache__"))
            for entry in (HERE / "test_aliases.py", ROOT / "tools/run_suite.py"):
                self.assert_blocked(entry, "No tests ran", "another copy of optional",
                                    path=folder, cwd=folder, args=("-k", "test_aliases"),
                                    setup="import optional.bindingcheck\nsys.path.pop(0)\n")

    def test_missing_runner_cannot_delegate_to_another_checkout(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder).resolve()
            for path in ("tests/test_aliases.py", "tests/test_core.py", "tools/run_suite.py"):
                (root / path).parent.mkdir(exist_ok=True, parents=True)
                shutil.copyfile(ROOT / path, root / path)
                self.assert_blocked(root / path, "No tests ran", str(root / "tests/_direct.py"),
                                    path=HERE, cwd=root, setup="import _direct\n", args=("--list",), status=None)

    def test_partial_sql_checkout_cannot_borrow_a_second_copy(self):
        # A missing __init__.py allows a later regular package to take
        # precedence, even when no foreign module has been imported yet.
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            for path in ("tests/_direct.py", "tests/_checks.py", "tests/test_aliases.py", "tests/__init__.py",
                         "tools/run_suite.py", "examples/__init__.py", "examples/aliases.py",
                         "optional/__init__.py", "optional/bindingcheck/__init__.py",
                         "optional/bindingcheck/core.py", "optional/bindingcheck/sql.py"):
                (root / path).parent.mkdir(exist_ok=True, parents=True)
                shutil.copyfile(ROOT / path, root / path)
            shutil.copytree(ROOT / "src/nominal_sets", root / "src/nominal_sets",
                            ignore=shutil.ignore_patterns("__pycache__"))
            for marker in ("optional/__init__.py", "examples/__init__.py", "tests/_checks.py"):
                (root / marker).unlink()
                for entry in ("tests/test_aliases.py", "tools/run_suite.py"):
                    self.assert_blocked(root / entry, "No tests ran", str((root / marker).resolve()),
                                        cwd=root, path=ROOT, args=("-k", "test_aliases"))
                shutil.copyfile(ROOT / marker, root / marker)

    def test_incomplete_source_cannot_silently_select_another_installation(self):
        # Put a complete library later on the path. Without the local
        # __init__.py it wins Python's search even when src/ comes first.
        commands = (
            "tests/test_core.py", "tools/run_suite.py", "examples/route.py", "examples/__main__.py",
            "examples/aliases.py", "src/nominal_sets/properties/names.py", "src/nominal_sets/properties/__main__.py",
            "optional/onnx_loop/with_onnx.py",
        )
        with tempfile.TemporaryDirectory() as folder:
            # An unpacked sdist can put matching .egg-info beside the code.
            # Direct scripts deliberately accept a matching installation.
            # Exercise the fallback case with code alone in every build.
            fallback = Path(folder) / "other-source"
            shutil.copytree(ROOT / "src/nominal_sets", fallback / "nominal_sets",
                            ignore=shutil.ignore_patterns("__pycache__"))
            for name in (*commands, "tests/_direct.py", "examples/__init__.py", "VERSION",
                         "src/nominal_sets/properties/__init__.py"):
                path = Path(folder) / name
                path.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(ROOT / name, path)
            for entry in commands:
                self.assert_blocked(entry, "Incomplete source tree", "__init__.py",
                                    path=fallback, cwd=folder, status=None)

    def test_optional_files_explain_missing_hypothesis(self):
        for script in ("test_book_properties.py", "test_counter_properties.py", "test_properties.py"):
            with self.subTest(script=script):
                run = self.launch(script)
                self.assertNotEqual(run.returncode, 0)
                self.assert_contains(run.stdout, "No tests ran", '-m pip install "hypothesis')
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
            shutil.copy(ROOT / "src/nominal_sets/__main__.py", package)
            run = self.launch(tests / "_direct.py")
            (tests / "test_broken.py").write_text(
                "import unittest\nclass Demo(unittest.TestCase):\n"
                "    def test_pass(self): pass\n"
                "    def test_missing(self): self.skipTest('missing fixture')\n", encoding="utf-8")
            mixed = self.launch(tests / "_direct.py")
            self.assertEqual(mixed.returncode, 1)
            self.assertIn("Unexpected skip", mixed.stdout)
        self.assertEqual(run.returncode, 1)
        self.assert_contains(run.stdout, "deliberate failure", "FAILED")
