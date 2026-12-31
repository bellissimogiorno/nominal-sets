"""Carry a proof of a program's type through each evaluation step of no_lf.

Preservation means that evaluating a well-typed program keeps its type.
derive builds the first proof. Each pair from preservation contains the
current expression and its proof. Use verify to check them together.

In Edward Kmett's No, linear-stlc.no defines preservation by cases.
The presApp rule relates complete evaluations. Python displays each step.
Compare the two substitutions in its third premise.
https://github.com/ekmett/no/blob/2a85f5034f6df69f534b0028106ecd1628b6190a/examples/linear-stlc.no#L28-L45

The premise of ofLam binds an erased object x and a linear hypothesis h
for its type. The proof of the identity uses h directly. In a beta step
the argument v replaces x in the subject and its proof dv replaces h in
the evidence.

>>> x, h = Name("x"), Name("h", sort="proof")
>>> identity = Lam(BASE, Abs(x, x))
>>> derive(identity) == OfLam(Abs(x, Abs(h, h)))
True
>>> list(preservation(App(identity, Lit(7))))[-1]
(Lit(value=7), OfLit(value=7))

Replay the proof in ../../docs/NO_LF.md
https://github.com/bellissimogiorno/nominal-sets/blob/main/docs/NO_LF.md
"""
from __future__ import annotations

from collections.abc import Iterator, Mapping
from typing import TypeAlias

from nominal_sets import Abs, Name, alpha_eq
from nominal_sets._core import _natural, _syntax
from nominal_sets._tree import _run
from nominal_sets import no_core as lf
from nominal_sets.no_lf import BASE, App, Lam, Lit, Term, Type, TypingError, _infer, _step

__all__ = ["OfLit", "OfApp", "OfLam", "Proof", "Context", "derive", "verify", "preservation",
           "proof_syntax"]


@_syntax
class OfLit:
    """Evidence that the given literal has base type."""

    value: int

    def __post_init__(self) -> None:
        _natural(self.value, "literal")


@_syntax
class OfApp:
    """The two premises consume disjoint sets of typing hypotheses."""

    function: Proof
    argument: Proof

    def __post_init__(self) -> None:
        if not isinstance(self.function, Proof) or not isinstance(self.argument, Proof):
            raise TypeError("OfApp requires two proofs")


@_syntax
class OfLam:
    """A proof under an object binder followed by its typing hypothesis."""

    binding: Abs[Abs[Proof]]

    def __post_init__(self) -> None:
        if not (isinstance(self.binding, Abs) and isinstance(self.binding._body, Abs)
                and self.binding._body._name.sort == "proof"
                and isinstance(self.binding._body._body, Proof)):
            raise TypeError("OfLam requires Abs(x, Abs(h, proof)) with h of sort 'proof'")


Proof: TypeAlias = Name | OfLit | OfApp | OfLam
Context: TypeAlias = Mapping[Name, tuple[Type, Name]]


# Supply proof constructors to the same inference pass used by no_lf.type_of.
_RULES = OfLit, OfLam, OfApp


def derive(term: Term, context: Context | None = None) -> Proof:
    """Construct linear evidence. Map each free x to (its type, its proof name)."""
    return _infer(term, context, _RULES)[1]


def verify(term: Term, proof: Proof, context: Context | None = None) -> Type:
    """Return the proved type or raise TypingError for mismatched evidence.

    Each constructor of this annotated calculus determines one typing rule.
    This makes it enough to compare with the canonical derivation up to
    bound renaming. The identities of free hypotheses must agree exactly.
    """
    typ, expected = _infer(term, context, _RULES)
    if not isinstance(proof, Proof) or not alpha_eq(expected, proof):
        raise TypingError("Evidence does not prove the supplied term in this context")
    return typ


def preservation(term: Term, proof: Proof | None = None) -> Iterator[tuple[Term, Proof]]:
    """Yield the initial closed judgment and each call-by-value successor.

    Derive or check the input once. Later steps transform existing evidence
    by substitution. Call verify on a yielded pair to check it independently.
    """
    if proof is None:
        proof = derive(term)
    else:
        verify(term, proof)
    yield term, proof
    while isinstance(term, App):
        # In No's db v dv, the first binder is erased. A verified
        # derivation never refers to it. Skip that slot and apply the
        # proof directly to dv, following the same path as the subject.
        term = _step(term, App, lambda fn: fn.binding)
        proof = _step(proof, OfApp, lambda rule: rule.binding._body)
        yield term, proof


# The same three LF symbols head every proof, regardless of its size.
_OF_LIT = lf.Const("ofLit")
_OF_APP = lf.Const("ofApp")
_OF_LAM = lf.Const("ofLam")


def proof_syntax(proof: Proof) -> object:
    """Represent evidence as LF applications and two bare Abs per ofLam.

    This exposes binder order to debruijn.encode. The annotated subject
    determines the implicit typing arguments omitted by this fragment.
    """
    def visit(d):
        match d:
            case Name():
                return d
            case OfLit():
                return lf.App(_OF_LIT, d.value)
            case OfApp():
                fn = lf.App(_OF_APP, (yield (d.function,)))
                return lf.App(fn, (yield (d.argument,)))
            case OfLam():
                hypothesis = d.binding._body
                body = yield (hypothesis._body,)
                binding = Abs(d.binding._name, Abs(hypothesis._name, body))
                return lf.App(_OF_LAM, binding)
            case _:
                raise TypeError("Expected a typing derivation")

    return _run(visit, proof)
