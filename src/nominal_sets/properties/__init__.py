"""Optional Hypothesis suite. Run with python -m nominal_sets.properties.

Importing this package is safe without the test extra. Each group loads
its strategies only when requested.

Find test commands and coverage in ../../../PROPERTIES.md
https://github.com/bellissimogiorno/nominal-sets/blob/main/PROPERTIES.md
"""
from __future__ import annotations

if __name__ == "__main__":
    from pathlib import Path
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    from nominal_sets.properties.__main__ import run_file
    raise SystemExit(run_file(__file__, __doc__))

from collections.abc import Iterator
from importlib import import_module
import unittest

GROUPS = (
    "names", "scopes", "binders", "system_f", "eutxo", "operations", "matching",
    "programs", "functions", "automata", "pi", "pi_fm", "logic", "no_lf", "debruijn", "no_core",
)


def _cases(suite: unittest.TestSuite) -> Iterator[unittest.TestCase]:
    pending = [iter(suite)]
    while pending:
        test = next(pending[-1], None)
        if test is None:
            pending.pop()
        elif isinstance(test, unittest.TestSuite):
            pending.append(iter(test))
        else:
            yield test


def cases(group: str) -> Iterator[unittest.TestCase]:
    """Yield all tests in a group, including deliberate counterexample searches."""
    if group not in GROUPS:
        raise ValueError(f"unknown property group {group!r}")
    module = import_module(f".{group}", __name__)
    yield from _cases(unittest.defaultTestLoader.loadTestsFromModule(module))


def property_name(case: unittest.TestCase) -> str:
    """Get the upstream identifier, or an empty string for a Python addition."""
    description = case.shortDescription() or ""
    return description.split()[0] if description.startswith("prop_") else ""
