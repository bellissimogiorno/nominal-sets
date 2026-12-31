"""Quantify over all names of a sort using finitely supported predicates.

A predicate is a function that answers a yes-or-no question. Here it asks
whether a name is available. Only the reserved identity can fail, so one
fresh name represents all the other possibilities. Compare 'every name',
'some name' and 'a fresh name' on that question.

>>> from nominal_sets import closure
>>> reserved = Name("guest")
>>> available = closure(lambda taken, x: x != taken, reserved)
>>> forall(available), exists(available), for_fresh(available)
(False, True, True)
>>> result = answers(available)
>>> result.cofinite, result.exceptions == {reserved}
(True, True)
>>> reserved in result, Name("guest") in result
(False, True)

Predicates must be total, pure and return bool. Their support must include
every name needed to determine the answer. See examples/logic.py for
nested quantifiers.

The finite or cofinite split is Corollary 9.4.4 of Gabbay's thesis.
The some/any property is Theorem 6.5 in his Foundations of nominal techniques.
https://gabbay.org.uk/papers/theida.pdf#page=41
https://doi.org/10.2178/bsl/1305810911

Read the argument and its limits in ../../docs/LOGIC.md
https://github.com/bellissimogiorno/nominal-sets/blob/main/docs/LOGIC.md
"""
from __future__ import annotations

from collections.abc import Callable, Iterator
from dataclasses import dataclass
from itertools import chain

from nominal_sets import Name, support
from nominal_sets._core import _require_sort

__all__ = ["Answers", "answers", "exists", "forall", "for_fresh"]


@dataclass(frozen=True, slots=True)
class Answers:
    """All satisfying names of one sort, described by a finite exception set.

    If cofinite is false, exceptions contains exactly the satisfying names.
    Otherwise it contains exactly the excluded names. Use membership to test
    individual names, including ones allocated after the query was evaluated.
    The unordered exception set lies outside nominal tree traversal.
    """

    sort: str
    cofinite: bool
    exceptions: frozenset[Name]

    def __post_init__(self) -> None:
        _require_sort(self.sort)
        if not isinstance(self.exceptions, frozenset) or type(self.cofinite) is not bool:
            raise TypeError("Answers expects a bool for cofinite and a frozenset of exceptions")
        for name in self.exceptions:
            if not isinstance(name, Name) or name.sort != self.sort:
                raise TypeError("each exception must be a Name of the query sort")

    def __contains__(self, value: object) -> bool:
        if not isinstance(value, Name) or value.sort != self.sort:
            return False
        return self.cofinite != (value in self.exceptions)

    def __bool__(self) -> bool:
        """A cofinite set always has a member in the infinite domain."""
        return self.cofinite or bool(self.exceptions)

    def witness(self) -> Name | None:
        """Give one solution, or None if empty. A finite choice is arbitrary."""
        return Name(sort=self.sort) if self.cofinite else next(iter(self.exceptions), None)


def _cases(predicate: Callable[[Name], bool], sort: str) -> Iterator[tuple[Name, bool]]:
    """Visit the one infinite orbit first, then the singleton orbits."""
    if not callable(predicate):
        raise TypeError("expected a predicate on names")
    # Swapping two names outside the support leaves the predicate fixed.
    # It therefore gives the same Boolean answer for both. A single fresh
    # probe accounts for all those names, including names yet to be made.
    for candidate in chain([Name(sort=sort)], support(predicate, sort=sort)):
        if type(value := predicate(candidate)) is not bool:
            raise TypeError("a name predicate must return a bool")
        yield candidate, value


def answers(predicate: Callable[[Name], bool], *, sort: str = "default") -> Answers:
    """Compute the entire solution set with one call per named case plus one.

    The set is finite or cofinite by Corollary 9.4.4 of M. J. Gabbay's
    Cambridge thesis, A Theory of Inductive Definitions with α-Equivalence.
    https://gabbay.org.uk/papers/theida.pdf#page=41
    """
    cases = _cases(predicate, sort)
    _, default = next(cases)
    return Answers(sort, default, frozenset(name for name, value in cases if value != default))


def exists(predicate: Callable[[Name], bool], *, sort: str = "default") -> bool:
    """Is there at least one satisfying name? Stop at the first witness."""
    return any(value for _, value in _cases(predicate, sort))


def forall(predicate: Callable[[Name], bool], *, sort: str = "default") -> bool:
    """Does every name satisfy the predicate? Stop at the first counterexample."""
    return all(value for _, value in _cases(predicate, sort))


def for_fresh(predicate: Callable[[Name], bool], *, sort: str = "default") -> bool:
    """Does the predicate hold for all but finitely many names?

    One fresh probe suffices by the some/any property of И. See M. J.
    Gabbay, Foundations of nominal techniques, Theorem 6.5.
    https://doi.org/10.2178/bsl/1305810911
    """
    return next(_cases(predicate, sort))[1]
