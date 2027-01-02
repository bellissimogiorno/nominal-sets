"""Check how to list, select and diagnose the optional Hypothesis tests."""

if __name__ == "__main__":
    from pathlib import Path
    from runpy import run_path
    helper = Path(__file__).resolve().with_name("_direct.py")
    if not helper.is_file():
        raise SystemExit(f"No tests ran. Incomplete source tree. Restore {helper}.")
    run = run_path(str(helper))["run"]
    raise SystemExit(run(__file__, __doc__))

from collections import Counter
from importlib.util import find_spec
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
from tests._checks import CommandCase, ROOT, capture

_HAS_EXTRA = find_spec("hypothesis") is not None
PROPERTIES = ROOT / "src/nominal_sets/properties"


class DirectPropertyFiles(CommandCase):
    """A file should work from another folder, even before installing this checkout."""

    def launch(self, name, *args, with_extra=False):
        env = os.environ.copy()
        env.pop("HYPOTHESIS_STORAGE_DIRECTORY", None)
        with TemporaryDirectory() as cwd:
            result = subprocess.run(
                [sys.executable, "-B" if with_extra else "-ISB", "-X", "utf8",
                 PROPERTIES / name, *args], cwd=cwd, env=env, capture_output=True, encoding="utf-8",
            )
            self.assertFalse((Path(cwd) / ".hypothesis").exists())
            return result

    def test_help_for_every_group_without_an_installation(self):
        for group in (*GROUPS, "__main__"):
            with self.subTest(group=group):
                result = self.launch(group + ".py", "--help")
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assert_contains(result.stdout, group + ".py", "Local tests only", "--list")
                self.assertNotIn("Ran ", result.stdout)

    def test_preloaded_installation_cannot_supply_a_source_property(self):
        # The guard must run before even importing the runner by package
        # name. Simulate an old release which itself has no such guard.
        for entry in (*GROUPS, "__main__"):
            self.assert_foreign_install_blocked(PROPERTIES / (entry + ".py"), status=None)

    def test_missing_extra_never_looks_like_a_pass(self):
        result = self.launch("names.py")
        self.assertEqual(result.returncode, 2)
        self.assertIn("swapping names", result.stdout)
        self.assert_contains(result.stderr, "No tests ran", "pip install")
        self.assertNotIn("Traceback", result.stderr)

    if _HAS_EXTRA:
        def test_direct_run_reports_a_real_test_with_its_package_id(self):
            result = self.launch("names.py", "-v", "-k", "test_swap_twice", with_extra=True)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assert_contains(result.stdout, "nominal_sets.properties.names.NameLaws", "Ran 1 test")
            self.assertTrue(result.stdout.rstrip().endswith("OK"))


class PropertyRunner(CommandCase):
    def test_missing_group_cannot_leave_a_partial_listing(self):
        case = unittest.FunctionTestCase(lambda: None)
        with patch("nominal_sets.properties.cases", side_effect=[[case], []]):
            self.assert_usage_error(main, ["--list"], "No tests discovered", GROUPS[1])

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
                with patch("nominal_sets.properties.import_module", return_value=module):
                    self.assert_usage_error(main, ["names", "--list", "-k", "test_0"], error)

    def test_skipped_property_is_an_incomplete_run(self):
        def skip():
            raise unittest.SkipTest("no input")

        for additional in ([], [unittest.FunctionTestCase(lambda: None)]):
            tests = [unittest.FunctionTestCase(skip), *additional]
            with patch("nominal_sets.properties.cases", return_value=tests):
                status, report = capture(main, ["names"])
            self.assertEqual(status, 1)
            self.assertIn("Property checks incomplete", report)

    def test_unknown_group_is_an_error(self):
        for group in ("typo", ""):
            with self.subTest(group=group):
                self.assert_usage_error(main, ["--list", group], "unknown group")

    def test_module_and_script_require_the_same_interpreter_settings(self):
        with patch("sys.flags", optimize=1):
            self.assert_usage_error(main, ["--list"], "without -O")

    def test_stripped_docstrings_cannot_produce_a_misleading_list(self):
        with patch("nominal_sets.properties.__main__.__doc__", None):
            for args in (["--list"], ["prop_chunkrefl"], ["--python-only"]):
                self.assert_usage_error(main, args, "without -OO")

    def test_reports_missing_extra(self):
        # Simulate the missing module even if it is already installed.
        missing = ModuleNotFoundError(name="hypothesis")
        with patch("nominal_sets.properties.import_module", side_effect=missing):
            self.assert_usage_error(main, [], "pip install")

    def test_unrelated_import_errors_propagate(self):
        missing = ModuleNotFoundError(name="other")
        with patch("nominal_sets.properties.import_module", side_effect=missing):
            self.assertRaises(ModuleNotFoundError, main, [])


if _HAS_EXTRA:
    from hypothesis import find
    from hypothesis import strategies as st
    from hypothesis.errors import NoSuchExample

    from nominal_sets import eutxo as e
    from nominal_sets.properties import eutxo as generators
    from nominal_sets.properties.strategies import witness

    class PropertyInventory(CommandCase):
        guide = (ROOT / "docs/PROPERTIES.md").read_text(encoding="utf-8")

        def listing(self, *args):
            status, text = capture(main, ["--list", *args])
            self.assertEqual(status, 0)
            return [row.split("\t") for row in text.splitlines()]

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
                self.assert_usage_error(main, args)

        def test_class_selection_is_exact_and_combines_with_origin(self):
            short = "pi_fm.TransitionLaws"
            full = "nominal_sets.properties." + short
            listed = self.listing("pi_fm")
            expected = [row for row in listed if row[2].startswith(full + ".")]
            self.assertEqual(len(expected), 4)
            self.assertEqual(self.listing(short), expected)
            self.assertEqual(self.listing(full, "--python-only"), expected)
            self.assert_usage_error(main, ["--list", "pi_fm.Transition"])

        def test_selection_handles_primes_and_both_validators(self):
            self.assertEqual(len(self.listing("prop_chunkrefl")), 2)
            self.assertEqual(len(self.listing("scopes")), 24)
            self.assertEqual(len(self.listing("prop_sub_perm_typevar''")), 1)
            self.assert_usage_error(main, ["prop_nonexistent"])

        def test_negative_properties_cannot_pass_by_accident(self):
            self.assertRaises(NoSuchExample, witness, st.booleans(), lambda _: False)

            def broken(_):
                raise RuntimeError("broken")

            self.assertRaisesRegex(RuntimeError, "broken", witness, st.just(0), broken)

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
