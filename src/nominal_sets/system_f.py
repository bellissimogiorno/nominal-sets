"""Build, type check and normalise explicitly typed System F expressions.

A Python port of Murdoch J. Gabbay's Language.Nominal.Examples.SystemF.
https://github.com/bellissimogiorno/nominal/blob/master/src/Language/Nominal/Examples/SystemF.hs

The identity function returns its argument. It is polymorphic because it
works at any type. Read ∀X. X → X as "for any type X, take an X and return
an X". The outer Λ introduces a type variable and the inner λ introduces
a term variable of that type. TApp chooses the type to use, then App
supplies a value of the chosen type.

>>> identity = tlam("X", lambda a: lam("x", a, lambda x: x))
>>> pretty(type_of(identity))
'∀X. X → X'
>>> a = tvar("A")
>>> x = var("x", a)
>>> use = App(TApp(identity, a), x)
>>> [pretty(t) for t in reductions(use)]
['(ΛX. λx:X. x)[A] x', '(λx:A. x) x', 'x']
>>> normalise(use) == x
True

In (λx:A. x) x the x in the body is bound and the argument x is free. Abs
tracks the bound occurrences by name identity, so the free x stays free.

Use type_of for a typing judgement, is_normal for a syntactic test and
reductions to inspect the choices made by the normaliser. The private _step
implements just one choice. Run python examples/system_f.py from the
source directory to follow a reduction trace and add Church numerals.

For types and terms see Jean-Yves Girard, Proofs and Types, §11.1.
https://www.paultaylor.eu/stable/prot.pdf#page=89
Type application and its reduction continue on the next page.
https://www.paultaylor.eu/stable/prot.pdf#page=90

Follow a type check and a reduction in ../../docs/SYSTEM_F.md
https://github.com/bellissimogiorno/nominal-sets/blob/main/docs/SYSTEM_F.md
"""
from __future__ import annotations

from collections.abc import Callable, Generator, Iterator
from itertools import count
from typing import TypeAlias, TypeVar

from nominal_sets import Abs, Name, alpha_eq, substitute, support
from nominal_sets._core import _natural, _restore, _syntax
from nominal_sets._tree import _run

__all__ = [
    "Type", "TVar", "Arrow", "All", "Term", "Var", "Lam", "TLam", "App", "TApp",
    "tvar", "var", "tall", "lam", "tlam", "typ_recurse",
    "substitute_type", "substitute_term",
    "TypingError", "type_of", "try_type_of", "typeable", "check",
    "StepLimitExceeded", "normalise", "nf", "normalisable", "is_normal",
    "reductions", "pretty", "nat", "zero", "suc", "church", "decode_church",
]


# The two syntactic categories have distinct sorts of names. An annotation
# is part of the syntax, so substitution can reach it even inside a binder.
@_syntax
class TVar:
    """A type variable X. Its name belongs to the 'type' sort."""

    name: Name


@_syntax
class Arrow:
    """A function type A → B, from domain A to codomain B."""

    domain: Type
    codomain: Type


@_syntax
class All:
    """The type ∀X. A of a term that can be instantiated at any type X."""

    binding: Abs[Type]


Type: TypeAlias = TVar | Arrow | All


@_syntax
class Var:
    """A term variable x with its type recorded at each occurrence."""

    name: Name
    annotation: Type


@_syntax
class Lam:
    """A term abstraction λx:A. t. The parameter binds x only in t."""

    annotation: Type
    binding: Abs[Term]


@_syntax
class TLam:
    """A type abstraction ΛX. t. X scopes over t, including its annotations."""

    binding: Abs[Term]


@_syntax
class App:
    """Term application f u. The function must have an arrow type."""

    function: Term
    argument: Term


@_syntax
class TApp:
    """Type application f [A]. The function must have a universal type."""

    function: Term
    argument: Type


Term: TypeAlias = Var | Lam | TLam | App | TApp


def tvar(hint: str) -> TVar:
    """Make a fresh free type variable. Reuse the result to refer to it again."""
    return TVar(Name(hint, sort="type"))


def var(hint: str, annotation: Type) -> Var:
    """Make a fresh free term variable carrying its type, even for a reused hint."""
    return Var(Name(hint, sort="term"), annotation)


def tall(hint: str, body: Callable[[TVar], Type]) -> All:
    """Build ∀X. T by passing a fresh TVar to the function that constructs T."""
    a = tvar(hint)
    return All(Abs(a.name, body(a)))


def tlam(hint: str, body: Callable[[TVar], Term]) -> TLam:
    """Build ΛX. t by passing a fresh TVar to the function that constructs t."""
    a = tvar(hint)
    return TLam(Abs(a.name, body(a)))


def lam(hint: str, annotation: Type, body: Callable[[Var], Term]) -> Lam:
    """Build λx:A. t by giving the body function a fresh Var of type A.

    Use that Var wherever x should be bound. An independently constructed
    var("x", annotation) would be free, even with the same spelling.
    """
    x = var(hint, annotation)
    return Lam(annotation, Abs(x.name, body(x)))


# A substitution replaces a whole TVar or Var node. Replacing its name field
# with a type or term would leave a malformed variable. When substituting a
# type, traversal continues through Var so it can reach the annotation.
def _type_site(node: object) -> Name | None:
    return node.name if isinstance(node, TVar) else None


def _term_site(node: object) -> Name | None:
    return node.name if isinstance(node, Var) else None


class TypingError(TypeError):
    """A term or type violates the rules of System F."""


def _require_sort(name: Name, sort: str) -> None:
    if not isinstance(name, Name) or name.sort != sort:
        # A malformed field may itself be arbitrarily deep. Show its
        # class rather than trying to render an entire syntax tree.
        got = repr(name) if isinstance(name, Name) else type(name).__name__
        raise TypingError(f"expected a {sort} name, got {got}")


_Syntax = TypeVar("_Syntax", Type, Term)
_R = TypeVar("_R")


def substitute_type(value: _Syntax, name: Name, replacement: Type) -> _Syntax:
    """Substitute a type for the free TVar occurrences of name in value.

    This reaches parameter types, variable annotations and type arguments.
    Quantifiers and type abstractions protect their bound occurrences.
    The replacement must be a well-formed type, which may itself be open.
    """
    _require_sort(name, "type")
    _validate_type(replacement, set())
    return substitute(value, name, replacement, variable=_type_site)


def substitute_term(value: Term, name: Name, replacement: Term) -> Term:
    """Replace free occurrences of a term variable, without type checking.

    Both term and type binders may need fresh names. For instance, a free
    type in the replacement's annotation must stay free under an inner Λ.
    """
    _require_sort(name, "term")
    if not isinstance(replacement, Term):
        raise TypingError("expected a term as the replacement")
    return substitute(value, name, replacement, variable=_term_site)


def _binding(binding: Abs[_Syntax], sort: str | None = None) -> Abs[_Syntax]:
    """Shape inspection alone needs no sort. Typing and printing check both."""
    if not isinstance(binding, Abs):
        where = f"over a {sort} variable" if sort else "for the lambda body"
        raise TypingError(f"expected an abstraction {where}")
    if sort is not None:
        _require_sort(binding._name, sort)
    return binding


def typ_recurse(
    typ: Type,
    on_var: Callable[[Name], _R],
    on_arrow: Callable[[Type, Type], _R],
    on_all: Callable[[Name, Type], _R],
) -> _R:
    """Eliminate one layer of a type, opening ∀ at a fresh name.

    The variable handler receives a name. The arrow handler receives both
    subtypes, and the universal handler receives a fresh name and the body
    using that same name. Each handler decides whether to recurse.
    """
    if isinstance(typ, TVar):
        _require_sort(typ.name, "type")
        return on_var(typ.name)
    if isinstance(typ, Arrow):
        return on_arrow(typ.domain, typ.codomain)
    if isinstance(typ, All):
        _binding(typ.binding, "type")
        try:
            name, body = typ.binding.open()
        except (TypeError, ValueError) as exc:
            raise TypingError("invalid type abstraction body") from exc
        return on_all(name, body)
    raise TypingError(f"expected a System F type, got {type(typ).__name__}")


def _validate_type(typ: Type, seen: set[int]) -> None:
    """Shape and sorts are independent of scope. Check shared types once."""
    # Sibling variables often carry the same annotation.
    if id(typ) in seen:
        return
    pending = [typ]
    while pending:
        node = pending.pop()
        if (key := id(node)) in seen:
            continue
        seen.add(key)
        if isinstance(node, TVar):
            _require_sort(node.name, "type")
        elif isinstance(node, Arrow):
            pending.extend((node.codomain, node.domain))
        elif isinstance(node, All):
            pending.append(_binding(node.binding, "type")._body)
        else:
            raise TypingError(f"expected a System F type, got {type(node).__name__}")


def _expect(actual: Type, expected: Type, where: str | Name) -> None:
    """Accept bound renamings while requiring free type names to agree."""
    if actual is not expected and not alpha_eq(actual, expected):
        # One spelling environment distinguishes different free names with
        # the same hint in the two types.
        names = {}
        label = f"variable {where.hint!r}" if isinstance(where, Name) else where
        raise TypingError(f"{label} expected {_render(expected, names)}, "
                          f"got {_render(actual, names)}")


def type_of(term: Term) -> Type:
    """Infer the type of an annotated term or raise TypingError.

    Open terms are allowed. The first occurrence of a free term name supplies
    its type, which every other occurrence must share. The checker visits
    even the arguments a subsequent reduction might discard.

    A type abstraction may generalise a type variable only if it is absent
    from the types of free term variables. Thus ΛA. λx:A. x is well typed,
    but ΛA. y with a free y of type A would let the caller choose y's type.
    """
    # Count only Λ binders. The root has depth 1. Free term variables
    # live at depth 0 so that every Λ comes after their declaration.
    variables: dict[Name, tuple[Type, int]] = {}
    local_types: dict[Name, int] = {}
    validated: set[int] = set()

    def infer(t: Term, depth: int, known: dict[int, Type]) -> Generator[tuple, Type, Type]:
        # A shared subexpression needs checking just once in this scope.
        # Crossing either kind of binder starts a new table. The same Var
        # can be free in one branch and bound in another.
        key = id(t)
        if key in known:
            return known[key]

        match t:
            case Var():
                _require_sort(t.name, "term")
                _validate_type(t.annotation, validated)
                result, declared = variables.setdefault(t.name, (t.annotation, 0))
                # In λx:A. ΛA. x:A the inner A cannot mean the outer A.
                # Only an intervening Λ can capture a name, and only if
                # the name is free in the annotation (outside its own ∀).
                if local_types and depth > declared and any(
                        local_types.get(a, 0) > declared for a in support(t.annotation)):
                    kind = "bound" if declared else "free"
                    raise TypingError(
                        f"the type of {kind} variable {t.name.hint!r} depends on "
                        "a locally abstracted type variable"
                    )
                _expect(t.annotation, result, t.name)

            case Lam():
                # If the body has type B assuming x:A, then λx:A. body has A → B.
                _validate_type(t.annotation, validated)
                binding = _binding(t.binding, "term")
                n = binding._name
                previous = variables.get(n)
                variables[n] = t.annotation, depth
                body_type = yield binding._body, depth, {}
                _restore(variables, n, previous)
                result = Arrow(t.annotation, body_type)

            case TLam():
                # Record precisely where X was introduced, including when the
                # same token shadows an earlier X. No copy of the body is needed.
                binding = _binding(t.binding, "type")
                a = binding._name
                previous_depth = local_types.get(a)
                local_types[a] = depth + 1
                body_type = yield binding._body, depth + 1, {}
                _restore(local_types, a, previous_depth)
                result = All(Abs(a, body_type))

            case App():
                # f u consumes one arrow. A polymorphic f first needs an explicit
                # type argument, even when its intended instantiation seems clear.
                fn = yield t.function, depth, known
                if not isinstance(fn, Arrow):
                    if isinstance(fn, All):
                        raise TypingError("polymorphic function needs a type argument first (TApp)")
                    raise TypingError(f"term application requires a function, got {_render(fn, {})}")
                _expect((yield t.argument, depth, known), fn.domain, "function argument")
                result = fn.codomain

            case TApp():
                # Given f : ∀X. B, the type of f [A] is B with A substituted for X.
                fn = yield t.function, depth, known
                if not isinstance(fn, All):
                    raise TypingError(f"type application requires a universal type, got {_render(fn, {})}")
                _validate_type(t.argument, validated)
                result = fn.binding.instantiate(t.argument, variable=_type_site)

            case _:
                raise TypingError(f"expected a System F term, got {type(t).__name__}")
        known[key] = result
        return result

    return _run(infer, term, 1, {})


def check(term: Term, expected: Type) -> None:
    """Check a judgement against an expected type, raising TypingError on mismatch."""
    _validate_type(expected, set())
    _expect(type_of(term), expected, "type check")


def try_type_of(term: Term) -> Type | None:
    """Return the type or None on a typing error."""
    try:
        return type_of(term)
    except TypingError:
        return None


def typeable(term: Term) -> bool:
    """Return whether the term passes type checking, including open terms."""
    return try_type_of(term) is not None


class StepLimitExceeded(RuntimeError):
    """The supplied budget ran out before the normal form was reached."""


def is_normal(term: Term) -> bool:
    """Is there no beta reduction left anywhere in this term?

    A redex is an application ready to reduce. System F has two forms,
    (λx:A. t) u and (ΛX. t)[B]. A term is in full beta normal form when
    neither occurs, including inside function bodies and arguments.

    This is a syntactic question. For example, applying a type abstraction
    directly to a term matches neither rule and fails the type checker.
    The search inspects node shapes in one pass and stops at the first
    redex. It can run with a zero step budget because it never substitutes.
    An unknown term node or a missing binding encountered during the search
    raises TypingError. Use type_of to check names, annotations and types.

    >>> identity = tlam("X", lambda a: lam("x", a, lambda x: x))
    >>> bad = App(identity, identity)
    >>> is_normal(bad), typeable(bad)
    (True, False)
    >>> a = tvar("A")
    >>> is_normal(TApp(identity, a))
    False
    """
    return _redex(term) is None


_LAMBDAS = (Lam, TLam)


def _redex(term: Term) -> list[Term] | None:
    """Return the path from the root to the first redex without substitution.

    Both is_normal and _step use this search. A repeated subtree is already
    known to be normal, even in a different scope. Reduction depends on shape.
    """
    path: list[Term] = []
    normal: set[int] = set()
    while True:
        while not isinstance(term, Var) and (key := id(term)) not in normal:
            path.append(term)
            if isinstance(term, App):
                binder = Lam
            elif isinstance(term, TApp):
                binder = TLam
            elif isinstance(term, _LAMBDAS):
                # Even λx:A. (λy:A. y) x contains a redex. Inspect the body
                # in its existing scope without allocating a fresh parameter.
                normal.add(key)
                term = _binding(term.binding)._body
                continue
            else:
                raise TypingError("expected a System F term")

            # (λx:A. t) u and (ΛX. t)[A] are the two redexes.
            term = term.function
            if isinstance(term, binder):
                _binding(term.binding)
                return path
            normal.add(key)

        # Backtrack to the nearest unchecked argument. If both children
        # are the same object we have already checked that argument too.
        while path:
            parent = path[-1]
            if isinstance(parent, App) and parent.argument is not term:
                term = parent.argument
                break
            term = path.pop()
        else:
            return None


def _step(t: Term, *, checked: bool = False) -> Term | None:
    """Reduce the leftmost outermost redex of a checked term, if one exists.

    Try the whole application before either child, then the function before
    the argument. Only the path enclosing the chosen redex is rebuilt.
    A caller can therefore observe every individual contraction. None
    means this entire subtree is already normal.

    >>> a = tvar("A")
    >>> x = var("x", a)
    >>> identity = tlam("X", lambda b: lam("x", b, lambda y: y))
    >>> t = App(TApp(identity, a), x)
    >>> first = _step(t)
    >>> pretty(first)
    '(λx:A. x) x'
    >>> _step(first) == x
    True
    >>> _step(x) is None
    True
    """
    if (path := _redex(t)) is None:
        return None
    # Start at the redex, then replace this child in each successive parent.
    child = path.pop()
    binding = child.function.binding
    body = binding._body
    if checked and isinstance(child, App) and isinstance(body, Var):
        # An identity returns its argument untouched. A constant discards
        # it. Only reductions has already validated every subterm.
        reduced = child.argument if body.name is binding._name else body
    else:
        # (λx:A. body) u replaces Var nodes. (ΛX. body)[A] replaces
        # TVar nodes, including those inside term annotations.
        site = _term_site if isinstance(child, App) else _type_site
        reduced = binding.instantiate(child.argument, variable=site)

    # A shared redex in both children belongs to the function first.
    for parent in reversed(path):
        if isinstance(parent, App):
            fn, arg = parent.function, parent.argument
            reduced = App(reduced, arg) if fn is child else App(fn, reduced)
        elif isinstance(parent, TApp):
            reduced = TApp(reduced, parent.argument)
        else:
            # The redex and argument already belong to this scope.
            # instantiate protected the argument from inner binders.
            binding = Abs(parent.binding._name, reduced)
            reduced = Lam(parent.annotation, binding) if isinstance(parent, Lam) else TLam(binding)
        child = parent
    return reduced


def reductions(term: Term, *, max_steps: int | None = None) -> Iterator[Term]:
    """Yield the checked term and then the result of each beta contraction.

    Checking happens on the first request for a value. The initial term
    costs no steps. Each subsequent value costs one term or type contraction.
    Supply a non-negative integer for a finite budget. Booleans are rejected.
    Requesting another value at the limit raises StepLimitExceeded if a
    redex remains. A term that finishes exactly at the limit succeeds.

    >>> list(reductions(zero, max_steps=0)) == [zero]
    True
    """
    if max_steps is not None:
        _natural(max_steps, "max_steps")
    type_of(term)
    yield term
    budget = count() if max_steps is None else range(max_steps)
    for _ in budget:
        if (term := _step(term, checked=True)) is None:
            return
        yield term
    # The budget ran out. Check for a redex without contracting it.
    if not is_normal(term):
        raise StepLimitExceeded(f"normalisation needs more than {max_steps} beta steps")


def normalise(term: Term, *, max_steps: int | None = None) -> Term:
    """Check once and return the last term of the full beta reduction trace.

    Raises TypingError for an ill-typed term and StepLimitExceeded if the
    contraction budget is insufficient. The default budget is unlimited.
    """
    # Even a normal input yields one term. Retain only the latest value.
    for term in reductions(term, max_steps=max_steps):
        pass
    return term


def nf(term: Term, *, max_steps: int | None = None) -> Term | None:
    """Return the normal form or None on a typing error. Step limits still raise."""
    try:
        return normalise(term, max_steps=max_steps)
    except TypingError:
        return None


def normalisable(term: Term) -> bool:
    """Attempt full normalisation. Use typeable for the cheaper typing test."""
    return nf(term) is not None


def _render(node: Type | Term, diagnostic: dict[Name, str] | None = None) -> str:
    """Name each live variable consistently within one rendering.

    Reserve free spellings for the whole expression. A bound spelling can
    be reused after leaving its scope. A diagnostic shares a spelling table
    between types so distinct free names with the same hint stay distinct.
    """
    spellings = {} if diagnostic is None else diagnostic
    # Each live spelling is also a possible hint. Its value is the first
    # suffix worth trying. An absent spelling can be used as it stands.
    suffixes = dict.fromkeys(spellings.values(), 1) if spellings else {}
    skipped: dict[str, dict[str, int]] = {}

    def reserve(n: Name) -> tuple[str, str, int]:
        """Return the spelling and actual suffix, so siblings skip occupied gaps."""
        base = n.hint if n.hint.isidentifier() else ("X" if n.sort == "type" else "x")
        # Many variables may share one hint. Resume the suffix search
        # instead of trying x, x1, x2, ... again from the beginning.
        index = suffixes.get(base, 0)
        choice = base if not index else f"{base}{index}"
        while choice in suffixes:
            # Skip x1 once, even if thousands of variables want x.
            # Should x1 leave scope, x can try that suffix again.
            skipped.setdefault(choice, {})[base] = index
            index += 1
            choice = f"{base}{index}"
        if index:
            suffixes[base] = index + 1
        suffixes[choice] = 1
        spellings[n] = choice
        return choice, base, index

    def release(local: str, base: str, suffix: int) -> None:
        """Make a bound spelling available to every hint it blocked."""
        del suffixes[local]
        if suffix:
            suffixes[base] = suffix
        # The same x11 can be suffix 11 of x and suffix 1 of x1.
        if local in skipped:
            for hint, index in skipped.pop(local).items():
                if hint in suffixes:
                    suffixes[hint] = min(suffixes[hint], index)

    # Emit pieces left to right so each surrounding binder adds only
    # its own text. _run suspends the parent while visiting each child.
    pieces: list[str] = []

    def variable(t: TVar | Var) -> None:
        name = t.name
        _require_sort(name, "type" if isinstance(t, TVar) else "term")
        pieces.append(spellings.get(name) or reserve(name)[0])

    def visit(t: Type | Term, context: int = 0) -> Generator[tuple, None, None]:
        # A shared arrow type can have exponentially many printed
        # occurrences. Do not expand them all to explain a mismatch.
        if diagnostic is not None and len(pieces) >= 256:
            return
        if isinstance(t, (TVar, Var)):
            variable(t)
            return

        # context is the minimum precedence allowed without parentheses.
        # Binders extend to the right (0). Arrows and applications (1)
        # associate oppositely. Type application binds more tightly (2).
        precedence = 2 if isinstance(t, TApp) else 1 if isinstance(t, (Arrow, App)) else 0
        if precedence < context:
            pieces.append("(")
        if isinstance(t, Arrow):
            yield t.domain, 2
            pieces.append(" → ")
            yield t.codomain, 1
        elif isinstance(t, (All, TLam, Lam)):
            name = _binding(t.binding, "term" if isinstance(t, Lam) else "type")._name
            # Shadow even a declaration using the same token. Restore
            # both its spelling and available suffixes for the next sibling.
            previous = spellings.get(name)
            local, base, suffix = reserve(name)
            if isinstance(t, Lam):
                pieces.append(f"λ{local}:")
                yield t.annotation, 1
            else:
                pieces.append(("∀" if isinstance(t, All) else "Λ") + local)
            pieces.append(". ")
            yield (t.binding._body,)
            release(local, base, suffix)
            _restore(spellings, name, previous)
        elif isinstance(t, App):
            # In f x y z the entire left spine has the same precedence.
            # Only the head and arguments need their own visitor frames.
            applications = [t]
            t = t.function
            while type(t) is App:
                applications.append(t)
                t = t.function
            yield t, 1
            for application in reversed(applications):
                pieces.append(" ")
                argument = application.argument
                # Variables need no parentheses or suspended visitor.
                # Keep diagnostic rendering subject to its piece limit.
                if type(argument) is Var and diagnostic is None:
                    variable(argument)
                else:
                    yield argument, 3
        elif isinstance(t, TApp):
            # Group the applied term in (k x)[A], but keep g[A][B] compact.
            yield t.function, 2
            pieces.append("[")
            yield (t.argument,)
            pieces.append("]")
        else:
            raise TypingError("pretty expects a System F term or type")
        if precedence < context:
            pieces.append(")")

    _run(visit, node)
    text = "".join(pieces)
    return text[:256] + "…" if diagnostic is not None and len(text) >= 256 else text


def pretty(value: Type | Term) -> str:
    """Render types and terms using λ, Λ and ∀, adding parentheses as needed.

    Applications associate to the left and arrows to the right. Parentheses
    distinguish instantiating an application, (k x)[A], from instantiating
    just its argument, k (x[A]). Spelling hints influence the output, so use
    alpha_eq to compare syntax independently of the rendered strings.
    Ill-typed applications can still be printed. Malformed names and binders
    encountered during rendering raise TypingError.
    """
    return _render(value)


# A Church numeral is an iterator at any type X. It takes a step function
# s : X → X and a seed z : X. Zero returns z without using s.
nat = tall("X", lambda a: Arrow(Arrow(a, a), Arrow(a, a)))
zero = tlam("X", lambda a: lam("s", Arrow(a, a), lambda _: lam("z", a, lambda z: z)))


def _successor(n: Var) -> Term:
    """Construct ΛX. λs:X→X. λz:X. s (n [X] s z) for a numeral n."""
    def at_type(a: TVar) -> Term:
        def with_step(s: Var) -> Term:
            # n [X] s applies s exactly n times. One outer s adds a step.
            iterate = App(TApp(n, a), s)
            return lam("z", a, lambda z: App(s, App(iterate, z)))
        return lam("s", Arrow(a, a), with_step)
    return tlam("X", at_type)


suc = lam("n", nat, _successor)


def church(n: int) -> Term:
    """Encode a non-negative integer as n unreduced applications of successor.

    Use normalise to see the iterator or decode_church to observe its value.
    """
    _natural(n, "a Church numeral")
    result: Term = zero
    for _ in range(n):
        result = App(suc, result)
    return result


def decode_church(term: Term, *, max_steps: int | None = None) -> int:
    """Apply a numeral to fresh variables and count the resulting steps.

    A fresh step function cannot reduce. A numeral therefore leaves a chain
    of calls ending in the fresh seed. The numeral 2 gives step (step seed).
    An open term of type nat might produce no such chain and raise ValueError.
    The step budget includes the applications used to observe the numeral.

    >>> decode_church(church(2))
    2
    """
    a = tvar("A")
    step, seed = var("step", Arrow(a, a)), var("seed", a)
    observed = App(App(TApp(term, a), step), seed)
    result = normalise(observed, max_steps=max_steps)
    count = 0
    while isinstance(result, App) and result.function == step:
        result = result.argument
        count += 1
    # A variable of type nat could leave an unknown expression at the
    # bottom. Only the exact seed establishes that we counted a numeral.
    if result != seed:
        raise ValueError("the term does not represent a Church numeral")
    return count
