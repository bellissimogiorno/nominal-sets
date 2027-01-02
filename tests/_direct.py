"""Run a checkout's tests without affecting discovery against installed packages."""
import argparse
from importlib.util import find_spec
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

ROOT = Path(__file__).resolve().parents[1]
OPTIONAL = {"test_book_properties", "test_counter_properties", "test_properties"}
SAFETY = "Local tests only. No network requests, pushes or uploads."


def run(filename=None, doc=None):
    """Run one file or, for tools/run_suite.py, discover the entire source suite."""
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    name = Path(filename).resolve().stem if filename else None
    purpose = doc.splitlines()[0] if doc else "Check the library, examples, guides and release tools."
    parser = argparse.ArgumentParser(description=f"{purpose} {SAFETY}", allow_abbrev=False)
    parser.add_argument("--list", action="store_true", help="show test names without running them")
    parser.add_argument("-v", "--verbose", action="store_true", help="show each test and its result")
    parser.add_argument("-k", metavar="TEXT", help="run tests whose names contain TEXT")
    args = parser.parse_args()
    if sys.flags.optimize:
        parser.error("Run Python without -O or -OO so all checks and docstrings are available.")

    # A startup hook can import another release before we see sys.path.
    # Never report results from that copy as evidence about this checkout.
    packages = {"nominal_sets": ROOT / "src/nominal_sets", "tests": ROOT / "tests",
                "examples": ROOT / "examples", "optional": ROOT / "optional"}
    required = ["src/nominal_sets/__init__.py", "tests/__init__.py"]
    full = name is None and (ROOT / "tools/run_suite.py").is_file()
    # Without the package markers, a second checkout later on sys.path
    # can silently supply an entire lesson or checker during discovery.
    if full or name == "test_aliases":
        required.extend(("examples/__init__.py", "examples/aliases.py", "optional/__init__.py",
                         "optional/bindingcheck/__init__.py", "optional/bindingcheck/core.py",
                         "optional/bindingcheck/sql.py", "tests/test_aliases.py"))
    if full or name in {"test_aliases", "test_direct", "test_documentation", "test_examples",
                        "test_installed_help", "test_loop", "test_property_runner"}:
        required.append("tests/_checks.py")
    for relative in required:
        if not (ROOT / relative).is_file():
            parser.error(f"No tests ran. Incomplete source tree. Restore {ROOT / relative}.")
    # In particular, unittest resolves a direct file as tests.<module>.
    # An unrelated package named tests can supply a passing test instead.
    for key, module in tuple(sys.modules.items()):
        package = key.partition(".")[0]
        if package in packages:
            loaded = getattr(module, "__file__", None)
            if not loaded or not Path(loaded).resolve().is_relative_to(packages[package]):
                parser.error(f"No tests ran. Python already loaded another copy of {package}. "
                             "Use a clean environment without that startup import. "
                             "For the base suite, run python -I -S tools/run_suite.py beside pyproject.toml.")

    # Discovery by tools/run_suite.py in an installed build bypasses this
    # entry point. Only a direct source run puts this checkout first.
    sys.path[:0] = [str(ROOT / "src"), str(ROOT)]
    print(f"{Path(sys.argv[0]).name}  {purpose}\n{SAFETY}", flush=True)
    if (name in OPTIONAL or name in (None, "test_property_runner")) and find_spec("hypothesis") is None:
        from nominal_sets.__main__ import python_command
        install = f'{python_command()} -m pip install "hypothesis>=6.100,<7"'
        if name in OPTIONAL:
            parser.error(f"No tests ran. This file requires Hypothesis. Install it and retry.\n  {install}")
        print(f"Optional Hypothesis tests omitted. To include them, install Hypothesis and rerun.\n  {install}",
              flush=True)

    # Leave no generated examples in the folder the reader started from.
    with TemporaryDirectory() as cache:
        os.environ.setdefault("HYPOTHESIS_STORAGE_DIRECTORY", cache)
        return _execute(name, parser, args)


def _execute(name, parser, args):
    loader = unittest.TestLoader()
    suite = (loader.loadTestsFromName(f"tests.{name}") if name else
             loader.discover(str(ROOT / "tests"), top_level_dir=str(ROOT)))
    # Use the same traversal as the property runner, including nested
    # suites supplied by load_tests, such as examples from the guides.
    if args.list or args.k:
        if loader.errors:
            parser.error("\n".join(loader.errors))
        from nominal_sets.properties import _cases
        if args.k:
            suite = unittest.TestSuite(test for test in _cases(suite) if args.k in test.id())
    count = suite.countTestCases()
    if not count:
        parser.error("No tests selected. Use --list without -k to see available tests.")
    total = f"{count} test{'s' if count != 1 else ''}"
    if args.list:
        for test in _cases(suite):
            print(test.id())
        print(f"Listed {total}. No tests ran.")
        return 0

    print(f"Running {total}. Use -v for names or --help for options.", flush=True)
    result = unittest.TextTestRunner(stream=sys.stdout, verbosity=2 if args.verbose else 1).run(suite)
    if result.wasSuccessful() and result.testsRun == len(result.skipped):
        print("No checks ran. All selected tests were skipped.")
        return 1
    for test, reason in result.skipped:
        if (reason == "Install the test extra to run the nominal properties"
                and find_spec("hypothesis") is None and test.id().endswith("tests.test_properties")):
            continue
        if (sys.implementation.name != "cpython" and reason == "Requires reference counting"
                and test.id() == "tests.test_depth.TraversalState.test_completed_walks_release_user_data_before_cyclic_collection"):
            continue
        print(f"Checks incomplete. Unexpected skip in {test.id()}. Run with -v to see why.")
        return 1
    return 0 if result.wasSuccessful() else 1


if __name__ == "__main__":
    raise SystemExit(run())
