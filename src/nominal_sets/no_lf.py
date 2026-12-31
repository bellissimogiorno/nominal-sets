"""A linear lambda calculus inspired by Edward Kmett's No.

Compare the typing and evaluation rules and the call on zero in linear-stlc.no.
https://github.com/ekmett/no/blob/2a85f5034f6df69f534b0028106ecd1628b6190a/examples/linear-stlc.no#L12-L26

Here linear means that a function must use its argument exactly once.
type_of checks that rule as well as the types. The identity below uses
its argument once by returning it.

There are two ways to write the same term. Inside the calculus a variable
is a Name and a lambda holds an Abs. At the boundary Index(0) denotes the
nearest parameter. The external context uses the same nearest-first order.

>>> x = Name("x")
>>> identity = Lam(BASE, Abs(x, x))
>>> to_indices(identity) == ILam(BASE, Index(0))
True
>>> list(reductions(App(identity, Lit(7))))[-1]
Lit(value=7)

See examples/no_lf.py for the preservation experiment. The no_preservation
module transports evidence for this object language. The no_core module
models a fragment of No’s LF kernel.

Compare names with indices in ../../docs/NO_LF.md
https://github.com/bellissimogiorno/nominal-sets/blob/main/docs/NO_LF.md
"""
from __future__ import annotations

from collections.abc import Iterator, Mapping, Sequence
from typing import TypeAlias

from nominal_sets import Abs, Name
from nominal_sets._core import _natural, _require_sort, _restore, _syntax
from nominal_sets.debruijn import Index, _stack

__all__ = [
    "BASE", "Base", "Arrow", "Type", "Lit", "Lam", "App", "Term",
    "Index", "ILam", "IApp", "Indexed", "from_indices", "to_indices",
    "TypingError", "type_of", "reductions",
]


@_syntax
class Base:
    """The type of natural number literals."""


BASE = Base()


@_syntax
class Arrow:
    """A linear function. The body must consume its parameter exactly once."""

    domain: Type
    codomain: Type

    def __post_init__(self) -> None:
        if not isinstance(self.domain, Type) or not isinstance(self.codomain, Type):
            raise TypeError("Arrow requires two types")


Type: TypeAlias = Base | Arrow


@_syntax
class Lit:
    """A constant has the same representation on both sides of the translation."""

    value: int

    def __post_init__(self) -> None:
        _natural(self.value, "literal")


@_syntax
class Lam:
    """A lambda with a parameter type and a body abstracted over one Name."""

    domain: Type
    binding: Abs[Term]

    def __post_init__(self) -> None:
        if not (isinstance(self.domain, Type) and isinstance(self.binding, Abs)
                and isinstance(self.binding._body, Term)):
            raise TypeError("Lam requires a parameter type and an Abs with a nominal body")


@_syntax
class App:
    """Apply a nominal term to another term."""

    function: Term
    argument: Term

    def __post_init__(self) -> None:
        if not isinstance(self.function, Term) or not isinstance(self.argument, Term):
            raise TypeError("App requires two nominal terms")


Term: TypeAlias = Name | Lit | Lam | App


@_syntax
class ILam:
    """An indexed lambda. Keep the sort, since even a vacuous Abs has a sort."""

    domain: Type
    body: Indexed
    sort: str = "default"

    def __post_init__(self) -> None:
        if not isinstance(self.domain, Type) or not isinstance(self.body, Indexed):
            raise TypeError("ILam requires a type and an indexed body")
        _require_sort(self.sort)


@_syntax
class IApp:
    """Apply one indexed expression to another."""

    function: Indexed
    argument: Indexed

    def __post_init__(self) -> None:
        if not isinstance(self.function, Indexed) or not isinstance(self.argument, Indexed):
            raise TypeError("IApp requires two indexed terms")


Indexed: TypeAlias = Index | Lit | ILam | IApp


def from_indices(tree: Indexed, context: Sequence[Name] = ()) -> Term:
    """Resolve every index, allocating a fresh name at each lambda.

    The first external name is index 0 at the root, 1 under a lambda,
    and so on. A dangling index is an error. Translation is independent
    of typing, so it also accepts terms that discard or copy a variable.
    """
    return _translate(tree, _stack(context), encode=False)


def to_indices(term: Term, context: Sequence[Name] = ()) -> Indexed:
    """Number bound occurrences and resolve free ones against the given context.

    Recording a declaration's level once avoids searching the entire stack
    at each variable. A name missing from both scopes is an error.
    """
    return _translate(term, _stack(context), encode=True)


def _translate(node, names, *, encode):
    """Descend to a leaf, then rebuild until another argument needs a visit.

    Constructors check their children, so validating the root determines
    which application and lambda nodes can occur on the way down.
    """
    source_app, target_app, binder = (App, IApp, Lam) if encode else (IApp, App, ILam)
    if not isinstance(node, Term if encode else Indexed):
        raise TypeError("Expected a nominal term" if encode else "Expected an indexed term")
    levels = {name: i for i, name in enumerate(names)} if encode and names else {}
    parents = []
    while True:
        # Enter the whole lambda prefix before testing for an application.
        while isinstance(node, binder):
            if encode:
                name = node.binding._name
                parents.append((node, levels.get(name)))
                levels[name] = len(names)
                node = node.binding._body
            else:
                parents.append((node, None))
                # An index records a sort but has no spelling to preserve.
                name, node = Name("", node.sort), node.body
            names.append(name)
        if isinstance(node, source_app):
            parents.append((node, None))
            node = node.function
            continue
        if isinstance(node, Name):
            if (level := levels.get(node)) is None:
                raise ValueError(f"Free name absent from the context: {node!r}")
            node = Index(len(names) - 1 - level)
        elif isinstance(node, Index):
            if node.index >= len(names):
                raise ValueError(f"Unbound index {node.index} at depth {len(names)}")
            node = names[-1 - node.index]

        # A lambda restores its scope. An application saves its translated
        # function while visiting the argument.
        while parents:
            parent, saved = parents.pop()
            if isinstance(parent, source_app):
                if saved is None and parent.function is not parent.argument:
                    parents.append((parent, node))
                    node = parent.argument
                    break
                # With no saved function this is self-application. Reuse the child.
                node = target_app(node if saved is None else saved, node)
            elif encode:
                name = names.pop()
                _restore(levels, name, saved)
                node = ILam(parent.domain, node, name.sort)
            else:
                node = Lam(parent.domain, Abs(names.pop(), node))
        else:
            return node


class TypingError(ValueError):
    """An unbound variable, a type mismatch or a violation of linear use."""


def type_of(term: Term, context: Mapping[Name, Type] | None = None) -> Type:
    """Infer a type. Every declaration, including each free input, is linear.

    A use consumes its entry. The argument of an application sees only
    the inputs left by the function. Each lambda restores any shadowed
    entry on exit. This checks all binders in one pass through the term.
    """
    return _infer(term, context)[0]


def _proof_declarations(remaining):
    """Read the type of each free variable and check its evidence is linear."""
    hypotheses = set()
    for name, entry in remaining.items():
        if not isinstance(entry, tuple) or len(entry) != 2:
            raise TypeError("Expected a (type, hypothesis) pair")
        typ, h = entry
        if not isinstance(h, Name) or h.sort != "proof":
            raise TypeError("Each hypothesis must be a name of sort 'proof'")
        if h in hypotheses:
            raise TypingError("Each input needs its own linear hypothesis")
        hypotheses.add(h)
        yield name, typ


def _infer(term, context, rules=None):
    """Consume the context once, building the proof only when requested.

    Keep the caller's declaration format, either plain types or pairs
    of types and hypotheses. Passing the three proof constructors from
    no_preservation keeps this module independent of the proof classes.
    """
    if context is not None and not isinstance(context, Mapping):
        target = "(type, hypothesis) pairs" if rules else "types"
        raise TypeError(f"Use a mapping from names to {target}")
    remaining = {} if context is None else dict(context)
    if rules:
        of_lit, of_lam, of_app = rules
    for name, typ in (_proof_declarations(remaining) if rules and remaining else remaining.items()):
        if not isinstance(name, Name) or not isinstance(typ, Type):
            raise TypeError("The typing context must map names to types")

    pending = []
    while True:
        while isinstance(term, Lam):
            name = term.binding._name
            h = Name("h", "proof") if rules else None
            pending.append((term, remaining.get(name), h))
            remaining[name] = (term.domain, h) if rules else term.domain
            term = term.binding._body
        if isinstance(term, App):
            pending.append((term, None, None))
            term = term.function
            continue
        if isinstance(term, Lit):
            typ, proof = BASE, of_lit(term.value) if rules else None
        elif isinstance(term, Name):
            if (entry := remaining.pop(term, None)) is None:
                raise TypingError(f"Undeclared or already consumed variable: {term!r}")
            typ, proof = entry if rules else (entry, None)
        else:
            raise TypeError("Expected a nominal term")

        # A lambda stores its shadowed declaration and new hypothesis.
        # An application stores its function's type and proof while the
        # argument is checked against the remaining linear resources.
        while pending:
            parent, saved, witness = pending.pop()
            if isinstance(parent, Lam):
                name = parent.binding._name
                if name in remaining:
                    raise TypingError(f"Unused parameter: {name!r}")
                _restore(remaining, name, saved)
                typ = Arrow(parent.domain, typ)
                # Freshen the erased parameter to protect free hypotheses.
                proof = of_lam(Abs(name.fresh(), Abs(witness, proof))) if rules else None
            elif saved is None:
                if not isinstance(typ, Arrow):
                    raise TypingError("Expected a function in application")
                pending.append((parent, typ, proof))
                term = parent.argument
                break
            elif typ is not saved.domain and typ != saved.domain:
                raise TypingError(f"Expected {saved.domain!r}, received {typ!r}")
            else:
                typ = saved.codomain
                proof = of_app(witness, proof) if rules else None
        else:
            if remaining:
                raise TypingError(f"Unused input: {next(iter(remaining))!r}")
            return typ, proof


def _step(tree, application, binding):
    """Contract the next call in a checked program or its typing proof.

    App and OfApp have identical evaluation contexts. Only the constructor
    and the binder to instantiate differ. A checked, closed call whose
    children are values always has a lambda on the left.
    """
    frames = []
    # Evaluate the function before the argument. Never descend into
    # a lambda until the application has supplied a value.
    while ((left := isinstance(tree.function, application))
           or isinstance(tree.argument, application)):
        frames.append(tree)
        tree = tree.function if left else tree.argument
    body = binding(tree.function)
    arg = tree.argument
    result = arg if body._body is body._name else body.instantiate(arg)
    if not frames:
        return result
    # The child we just left tells us which side of each call to rebuild.
    for parent in reversed(frames):
        result = (application(result, parent.argument) if tree is parent.function
                  else application(parent.function, result))
        tree = parent
    return result


def reductions(term: Term) -> Iterator[Term]:
    """Yield a closed linear term and every left-to-right call-by-value step.

    Type-check before the first yield. A value is a literal or a lambda.
    Each beta step removes an application and a lambda and replaces the
    sole use of the variable. The term shrinks, so no fuel is required.
    """
    type_of(term)
    yield term
    while isinstance(term, App):
        term = _step(term, App, lambda fn: fn.binding)
        yield term
