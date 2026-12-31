"""Small domains deliberately make aliasing and repeated occurrences common.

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

from collections.abc import Callable
from typing import TypeVar

from hypothesis import find, settings
from hypothesis.strategies import SearchStrategy

from .. import Name

T = TypeVar("T")


def atom_pool(size: int = 4, *, sort: str = "default") -> tuple[Name, ...]:
    """Allocate distinct atoms. Draw indices to control sharing as tests shrink."""
    return tuple(Name("x", sort) for _ in range(size))


def witness(strategy: SearchStrategy[T], condition: Callable[[T], bool]) -> T:
    """Require a concrete witness for an expected counterexample.

    Exceptions propagate. An empty search or an unrelated test error must
    never pass a law that was marked expectFailure in QuickCheck.
    """
    return find(strategy, condition, settings=settings(
        max_examples=400, deadline=None, derandomize=True, database=None,
    ))
