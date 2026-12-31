"""Untyped lambda calculus with capture-avoiding beta reduction.

Build a function as data with lam(x, body). Read Var(x) as a use of x
and App(f, arg) as a call to f with argument arg. A beta step supplies
that argument wherever the function body uses its parameter.

Here whnf evaluates the call. The identity function returns its argument,
so y remains free, still referring to the variable outside the function.

>>> x, y = Name("x"), Name("y")
>>> whnf(App(lam(x, Var(x)), Var(y))) == Var(y)
True

See examples/untyped_lambda.py for the two original Haskell expressions
and a reduction in which naive substitution would capture a free variable.

Compare the original Haskell code in Murdoch J. Gabbay's nom package.
https://github.com/bellissimogiorno/nominal/blob/master/src/Language/Nominal/Examples/UntypedLambda.hs

The Haskell whnf contracts an application whose head is already a lambda.
Python also looks down nested calls to find the function to apply.

See how substitution protects free names in ../../docs/PROGRAMS.md#untyped-lambda-calculus
https://github.com/bellissimogiorno/nominal-sets/blob/main/docs/PROGRAMS.md#untyped-lambda-calculus
"""

from __future__ import annotations

from dataclasses import dataclass
from itertools import count
from typing import TypeAlias

from nominal_sets import Abs, Name
from nominal_sets._core import _natural, _syntax
from nominal_sets._tree import _outer_frames

__all__ = ["Term", "Var", "App", "Lam", "lam", "variable", "whnf"]


@dataclass(frozen=True, slots=True)
class Var:
    """An occurrence of a variable."""

    name: Name

    def __post_init__(self) -> None:
        if not isinstance(self.name, Name):
            raise TypeError("Var requires a Name")


@_syntax
class App:
    """Apply one expression to another."""

    function: Term
    argument: Term

    def __post_init__(self) -> None:
        if not isinstance(self.function, Term) or not isinstance(self.argument, Term):
            raise TypeError("App requires two terms")


@_syntax
class Lam:
    """A lambda with one bound parameter."""

    binding: Abs[Term]

    def __post_init__(self) -> None:
        if not isinstance(self.binding, Abs) or not isinstance(self.binding._body, Term):
            raise TypeError("Lam requires an abstraction over a term")


Term: TypeAlias = Var | App | Lam


def lam(name: Name, body: Term) -> Lam:
    """Bind the free occurrences of name in body."""
    return Lam(Abs(name, body))


def variable(node: object) -> Name | None:
    """Tell instantiate to replace the entire Var node with a term."""
    return node.name if isinstance(node, Var) else None


def whnf(term: Term, *, max_steps: int = 100) -> Term:
    """Find weak head normal form, allowing at most max_steps beta steps.

    Follow the left side of applications. Leave arguments and bodies of
    unapplied lambdas alone. The System F normaliser also reduces inside
    such bodies and the arguments of a neutral head.

    A term such as (λx.x x) (λx.x x) never finishes, so raise RuntimeError
    if another beta step would exceed the budget. Both evaluators require
    a non-negative integer for a finite budget and reject Booleans.
    """
    _natural(max_steps, "max_steps")
    if not isinstance(term, App):
        if not isinstance(term, Term):
            raise TypeError("whnf requires an untyped lambda term")
        return term

    pending: list[App] = []
    # With no steps left, still check whether we have reached a normal head.
    for used in count():
        # For (f u) v, save the outer call and then the inner one.
        # A lambda consumes the innermost pending call first.
        head = term
        while isinstance(head, App):
            pending.append(head)
            head = head.function
        if not pending:
            return term
        if not isinstance(head, Lam):
            # The calls just inspected are already part of term.
            # Reapply only arguments left over from earlier reductions.
            if pending[0] is not term:
                for call in _outer_frames(pending, term, App):
                    term = App(term, call.argument)
            return term
        if used == max_steps:
            raise RuntimeError("beta reduction step limit reached")
        binding, argument = head.binding, pending.pop().argument
        if isinstance(body := binding._body, Var):
            # No intervening binder can capture anything. In particular,
            # a chain of identities need never scan its remaining argument.
            term = argument if body.name is binding._name else body
        else:
            term = binding.instantiate(argument, variable=variable)
