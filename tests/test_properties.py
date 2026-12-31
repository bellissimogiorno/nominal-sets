"""Run the Hypothesis property groups and the examples in docs/PROPERTIES.md."""

if __name__ == "__main__":
    from pathlib import Path
    from runpy import run_path
    helper = Path(__file__).resolve().with_name("_direct.py")
    if not helper.is_file():
        raise SystemExit(f"No tests ran. Incomplete source tree. Restore {helper}.")
    run = run_path(str(helper))["run"]
    raise SystemExit(run(__file__, __doc__))

import doctest
from pathlib import Path
import unittest

from nominal_sets.properties import GROUPS, cases

try:
    import hypothesis
except ModuleNotFoundError as exc:
    if exc.name != "hypothesis":
        raise
    raise unittest.SkipTest("Install the test extra to run the nominal properties") from exc


def load_tests(loader, tests, pattern):
    guide = Path(__file__).resolve().parents[1] / "docs/PROPERTIES.md"
    tests.addTests(doctest.DocFileSuite(str(guide), module_relative=False, encoding="utf-8"))
    for group in GROUPS:
        tests.addTests(cases(group))
    return tests
