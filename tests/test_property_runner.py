"""Check how to list, select and diagnose the optional Hypothesis tests."""

if __name__ == "__main__":
    from pathlib import Path
    from runpy import run_path
    helper = Path(__file__).resolve().with_name("_direct.py")
    if not helper.is_file():
        raise SystemExit(f"No tests ran. Incomplete source tree. Restore {helper}.")
    run = run_path(str(helper))["run"]
    raise SystemExit(run(__file__, __doc__))

import contextlib
from collections import Counter
from importlib.util import find_spec
from io import StringIO
import os
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from nominal_sets.properties import GROUPS
from nominal_sets.properties.__main__ import main

_HAS_EXTRA = find_spec("hypothesis") is not None


class DirectPropertyFiles(unittest.TestCase):
    """A file should work from another folder, even before installing this checkout."""

    def launch(self, name, *args, with_extra=False):
        folder = Path(__file__).resolve().parents[1] / "src/nominal_sets/properties"
        env = os.environ.copy()
        env.pop("HYPOTHESIS_STORAGE_DIRECTORY", None)
        with TemporaryDirectory() as cwd:
            result = subprocess.run(
                [sys.executable, "-B" if with_extra else "-ISB", "-X", "utf8",
                 folder / name, *args], cwd=cwd, env=env, capture_output=True, encoding="utf-8",
            )
            self.assertFalse((Path(cwd) / ".hypothesis").exists())
            return result

    def test_help_for_every_group_without_an_installation(self):
        for group in (*GROUPS, "__main__"):
            with self.subTest(group=group):
                result = self.launch(group + ".py", "--help")
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertIn(group + ".py", result.stdout)
                self.assertIn("Local tests only", result.stdout)
                self.assertIn("--list", result.stdout)
                self.assertNotIn("Ran ", result.stdout)

    def test_preloaded_installation_cannot_supply_a_source_property(self):
        # The guard must run before even importing the runner by package
        # name. Simulate an old release which itself has no such guard.
        start = (
            "import runpy, sys, types\n"
            "other = types.ModuleType('nominal_sets')\n"
            "other.__file__ = 'elsewhere/nominal_sets/__init__.py'\n"
            "sys.modules['nominal_sets'] = other\n"
            "runpy.run_path(sys.argv.pop(), run_name='__main__')\n"
        )
        root = Path(__file__).resolve().parents[1] / "src/nominal_sets/properties"
        for entry in (*GROUPS, "__main__"):
            with self.subTest(entry=entry):
                run = subprocess.run([sys.executable, "-I", "-S", "-B", "-c", start, root / (entry + ".py")],
                                     capture_output=True, encoding="utf-8", timeout=30)
                self.assertNotEqual(run.returncode, 0)
                self.assertIn("another copy", run.stderr)
                self.assertNotIn("Traceback", run.stderr)
                self.assertNotIn("OK", run.stdout)

    def test_missing_extra_never_looks_like_a_pass(self):
        result = self.launch("names.py")
        self.assertEqual(result.returncode, 2)
        self.assertIn("swapping names", result.stdout)
        self.assertIn("No tests ran", result.stderr)
        self.assertIn("pip install", result.stderr)
        self.assertNotIn("Traceback", result.stderr)

    if _HAS_EXTRA:
        def test_direct_run_reports_a_real_test_with_its_package_id(self):
            result = self.launch("names.py", "-v", "-k", "test_swap_twice", with_extra=True)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertIn("nominal_sets.properties.names.NameLaws", result.stdout)
            self.assertIn("Ran 1 test", result.stdout)
            self.assertTrue(result.stdout.rstrip().endswith("OK"))


class PropertyRunner(unittest.TestCase):
    def test_missing_group_cannot_leave_a_partial_listing(self):
        case = unittest.FunctionTestCase(lambda: None)
        out, err = StringIO(), StringIO()
        with patch("nominal_sets.properties.cases", side_effect=[[case], []]), \
                contextlib.redirect_stdout(out), contextlib.redirect_stderr(err), self.assertRaises(SystemExit):
            main(["--list"])
        self.assertIn("No tests discovered", err.getvalue())
        self.assertIn(GROUPS[1], err.getvalue())
        self.assertEqual(out.getvalue(), "")

    def test_broken_discovery_and_duplicate_ids_cannot_pass_a_filter(self):
        # Use unittest's public load_tests hook to exercise the real loader
        # without importing any Hypothesis strategies.
        from types import ModuleType
        module = ModuleType("nominal_sets.properties.names")

        def broken(loader, tests, pattern):
            raise RuntimeError("missing fixture")

        def altered(ids):
            def load(loader, tests, pattern):
                group = unittest.TestSuite()
                for index in ids:
                    case = unittest.FunctionTestCase(lambda: None)
                    case.id = lambda i=index: f"{module.__name__}.Checks.test_{i}"
                    group.addTest(case)
                return group
            return load

        for load, error in ((broken, "missing fixture"), (altered(range(13)), "13 entries"),
                            (altered([*range(13), 0]), "13 distinct IDs")):
            with self.subTest(error=error):
                module.load_tests = load
                out, err = StringIO(), StringIO()
                with patch("nominal_sets.properties.import_module", return_value=module), \
                        contextlib.redirect_stdout(out), contextlib.redirect_stderr(err), self.assertRaises(SystemExit):
                    main(["names", "--list", "-k", "test_0"])
                self.assertIn(error, err.getvalue())
                self.assertEqual(out.getvalue(), "")

    def test_skipped_property_is_an_incomplete_run(self):
        def skip():
            raise unittest.SkipTest("no input")

        for additional in ([], [unittest.FunctionTestCase(lambda: None)]):
            tests = [unittest.FunctionTestCase(skip), *additional]
            out = StringIO()
            with patch("nominal_sets.properties.cases", return_value=tests), contextlib.redirect_stdout(out):
                self.assertEqual(main(["names"]), 1)
            self.assertIn("Property checks incomplete", out.getvalue())

    def test_unknown_group_is_an_error(self):
        for group in ("typo", ""):
            with self.subTest(group=group):
                error = StringIO()
                with contextlib.redirect_stderr(error), self.assertRaises(SystemExit) as raised:
                    main(["--list", group])
                self.assertEqual(raised.exception.code, 2)
                self.assertIn("unknown group", error.getvalue())

    def test_module_and_script_require_the_same_interpreter_settings(self):
        with patch("sys.flags", optimize=1), contextlib.redirect_stderr(StringIO()) as error:
            with self.assertRaises(SystemExit) as raised:
                main(["--list"])
        self.assertEqual(raised.exception.code, 2)
        self.assertIn("without -O", error.getvalue())

    def test_stripped_docstrings_cannot_produce_a_misleading_list(self):
        with patch("nominal_sets.properties.__main__.__doc__", None):
            for args in (["--list"], ["prop_chunkrefl"], ["--python-only"]):
                error = StringIO()
                with contextlib.redirect_stderr(error), self.assertRaises(SystemExit):
                    main(args)
                self.assertIn("without -OO", error.getvalue())

    def test_reports_missing_extra(self):
        # Simulate the missing module even if it is already installed.
        error = StringIO()
        missing = ModuleNotFoundError(name="hypothesis")
        with patch("nominal_sets.properties.import_module", side_effect=missing):
            with contextlib.redirect_stderr(error), self.assertRaises(SystemExit) as raised:
                main([])
        self.assertEqual(raised.exception.code, 2)
        self.assertIn("pip install", error.getvalue())

    def test_unrelated_import_errors_propagate(self):
        missing = ModuleNotFoundError(name="other")
        with patch("nominal_sets.properties.import_module", side_effect=missing):
            with self.assertRaises(ModuleNotFoundError):
                main([])


if _HAS_EXTRA:
    from hypothesis import find
    from hypothesis import strategies as st
    from hypothesis.errors import NoSuchExample

    from nominal_sets import eutxo as e
    from nominal_sets.properties import eutxo as generators
    from nominal_sets.properties.strategies import witness

    class PropertyInventory(unittest.TestCase):
        guide = (Path(__file__).resolve().parents[1] / "docs/PROPERTIES.md").read_text(encoding="utf-8")

        def listing(self, *args):
            output = StringIO()
            with contextlib.redirect_stdout(output):
                self.assertEqual(main(["--list", *args]), 0)
            return [row.split("\t") for row in output.getvalue().splitlines()]

        def test_all_laws_have_exactly_the_documented_cases(self):
            table = re.findall(
                r"^\| `(prop_[^`]+)` \| `([^`]+)` \| (Law|Witness) \|$",
                self.guide, re.MULTILINE,
            )
            self.assertEqual(len({name for name, _, _ in table}), 105)
            self.assertEqual(sum(kind == "Witness" for _, _, kind in table), 18)
            listed = self.listing()
            self.assertEqual(len({row[2] for row in listed}), len(listed))
            self.assertCountEqual(
                [(name, target) for name, target, _ in table],
                [(name, group + "." + ".".join(test.split(".")[-2:]))
                 for group, name, test in listed if name != "(Python)"],
            )

        def test_group_sizes_match_the_guide(self):
            documented = re.findall(
                r"^\| `(\w+)` \| [^|]+ \| \d+ \| (\d+) \| \d+ \|$",
                self.guide, re.MULTILINE,
            )
            counts = Counter(group for group, _, _ in self.listing())
            self.assertCountEqual(documented, [(group, str(n)) for group, n in counts.items()])

        def test_python_only_inventory(self):
            documented = re.findall(
                r"^\| `(\w+\.\w+)` \| (\d+) \|", self.guide, re.MULTILINE,
            )
            extra = self.listing("--python-only")
            self.assertEqual(extra, [row for row in self.listing() if row[1] == "(Python)"])
            counts = Counter(".".join(test.split(".")[-3:-1]) for _, _, test in extra)
            self.assertCountEqual(documented, [(cls, str(n)) for cls, n in counts.items()])
            self.assertEqual(self.listing("eutxo", "--python-only"),
                             [row for row in extra if row[0] == "eutxo"])

        def test_select_one_case_by_full_or_short_id(self):
            for row in (self.listing("--python-only")[0], self.listing("prop_chunkrefl")[0]):
                self.assertEqual(self.listing(row[2]), [row])
                self.assertEqual(self.listing(".".join(row[2].split(".")[-3:])), [row])
            for args in (["--python-only", "names"], ["matching.Typo.test_missing"]):
                with contextlib.redirect_stderr(StringIO()), self.assertRaises(SystemExit):
                    main(args)

        def test_class_selection_is_exact_and_combines_with_origin(self):
            short = "pi_fm.TransitionLaws"
            full = "nominal_sets.properties." + short
            listed = self.listing("pi_fm")
            expected = [row for row in listed if row[2].startswith(full + ".")]
            self.assertEqual(len(expected), 4)
            self.assertEqual(self.listing(short), expected)
            self.assertEqual(self.listing(full, "--python-only"), expected)
            with contextlib.redirect_stderr(StringIO()), self.assertRaises(SystemExit):
                main(["--list", "pi_fm.Transition"])

        def test_selection_handles_primes_and_both_validators(self):
            self.assertEqual(len(self.listing("prop_chunkrefl")), 2)
            self.assertEqual(len(self.listing("scopes")), 24)
            self.assertEqual(len(self.listing("prop_sub_perm_typevar''")), 1)
            with contextlib.redirect_stderr(StringIO()), self.assertRaises(SystemExit):
                main(["prop_nonexistent"])

        def test_negative_properties_cannot_pass_by_accident(self):
            with self.assertRaises(NoSuchExample):
                witness(st.booleans(), lambda _: False)

            def broken(_):
                raise RuntimeError("broken")

            with self.assertRaisesRegex(RuntimeError, "broken"):
                witness(st.just(0), broken)

        def test_generator_configuration_is_checked_even_for_empty_draws(self):
            for strategy, error in (
                (generators.valid_transactions(validator=e.Val), ValueError),
                (generators.chunks(max_size=0, validator=e.Val), ValueError),
                (generators.chunks(min_size=-2, max_size=-1), ValueError),
                (generators.chunks(min_size=1, max_size=0), ValueError),
                (generators.chunks(max_size=False), TypeError),
                (generators.blockchains(min_size=-1), ValueError),
            ):
                with self.subTest(strategy=strategy), self.assertRaises(error):
                    find(strategy, lambda _: True)
