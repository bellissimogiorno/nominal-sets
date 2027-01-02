"""Optional Hypothesis suite. Run with python -m nominal_sets.properties.

Importing this package is safe without the test extra. Each group loads
its strategies only when requested.

Find test commands and coverage in ../../../docs/PROPERTIES.md
https://github.com/bellissimogiorno/nominal-sets/blob/main/docs/PROPERTIES.md
"""
from __future__ import annotations

if __name__ == "__main__":
    from pathlib import Path
    from runpy import run_module, run_path

    runner = (run_module(f"{__package__}.__main__") if __package__
              else run_path(str(Path(__file__).resolve().with_name("__main__.py"))))
    raise SystemExit(runner["run_file"](__file__, __doc__))

from collections.abc import Iterator
from importlib import import_module
import unittest

# A wheel has no copy of docs/PROPERTIES.md. Keep the expected sizes
# beside the group names so even one accidentally lost test is visible.
_GROUP_SIZES = {
    "names": 14, "scopes": 24, "binders": 19, "system_f": 30, "eutxo": 40,
    "operations": 22, "matching": 10, "programs": 10, "functions": 40,
    "automata": 6, "pi": 6, "pi_fm": 11, "logic": 4, "no_lf": 9,
    "debruijn": 7, "no_core": 8,
}
GROUPS = tuple(_GROUP_SIZES)


class _DiscoveryError(RuntimeError):
    """A group could not supply its advertised checks."""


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
    # unittest can turn a load_tests exception into a single placeholder.
    # A filter could discard that placeholder and report a successful run.
    loader = unittest.TestLoader()
    tests = list(_cases(loader.loadTestsFromModule(module)))
    if loader.errors:
        raise _DiscoveryError(f"Cannot load property group {group!r}. {loader.errors[0].strip()}")
    ids = {case.id() for case in tests}
    expected = _GROUP_SIZES[group]
    if len(ids) != len(tests) or len(ids) != expected:
        raise _DiscoveryError(f"Expected {expected} distinct tests in property group {group!r}, "
                              f"found {len(tests)} entries with {len(ids)} distinct IDs. "
                              "Check the installation or update the group size with the guide.")
    if any(not name.startswith(module.__name__ + ".") for name in ids):
        raise _DiscoveryError(f"A test in property group {group!r} came from another module.")
    yield from tests


def property_name(case: unittest.TestCase) -> str:
    """Get the upstream identifier, or an empty string for a Python addition."""
    description = case.shortDescription() or ""
    return description.split()[0] if description.startswith("prop_") else ""
