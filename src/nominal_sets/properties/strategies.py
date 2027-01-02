"""Small domains deliberately make aliasing and repeated occurrences common.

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

from collections.abc import Callable
from typing import TypeVar

from hypothesis import find, settings, strategies as st
from hypothesis.strategies import SearchStrategy

from .. import Labelled, Name

T = TypeVar("T")


def atom_pool(size: int = 4, *, sort: str = "default") -> tuple[Name, ...]:
    """Allocate distinct atoms. Draw indices to control sharing as tests shrink."""
    return tuple(Name("x", sort) for _ in range(size))


def _binder_inputs(pool):
    """Strategies shared by the abstraction and scope laws.

    Reuse the same pool for declarations and occurrences. This generates
    unused parameters, repeated occurrences, shadowing and names free in
    just one of two bodies. Distinct names share the same display hint.
    """
    atom = st.sampled_from(pool)
    atoms = st.lists(atom, max_size=8)
    locals_ = st.lists(atom, unique=True)
    # Haskell's Name Int carries an observable label independent of the atom.
    # Keep those labels in the data since Python's Name.hint is only for display.
    labelled = st.lists(st.builds(Labelled, atom, st.integers()), max_size=8)
    return atom, atoms, locals_, labelled


def witness(strategy: SearchStrategy[T], condition: Callable[[T], bool]) -> T:
    """Require a concrete witness for an expected counterexample.

    Exceptions propagate. An empty search or an unrelated test error must
    never pass a law that was marked expectFailure in QuickCheck.
    """
    return find(strategy, condition, settings=settings(
        max_examples=400, deadline=None, derandomize=True, database=None,
    ))
