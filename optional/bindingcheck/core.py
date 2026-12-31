"""Contracts over small, resolved terms. No language-specific lookup lives here.

See ../../docs/ALIASES.md
https://github.com/bellissimogiorno/nominal-sets/blob/main/docs/ALIASES.md
"""
from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass


class Unsupported(ValueError):
    """A pair is outside the chosen contract, so a judgement would be unsafe."""


class BindingChange(AssertionError):
    """A corresponding use has changed target, or an expected link is missing."""


class ExpectationError(AssertionError):
    """The requested spelling or edit was not delivered."""


@dataclass(frozen=True, eq=False)
class Binder:
    role: str
    name: str


@dataclass(frozen=True)
class Use:
    # A string denotes a fixed external name. Bound references use identity.
    binder: Binder | str
    location: str = ""  # Diagnostic metadata only, excluded from comparison.


@dataclass(frozen=True)
class Scope:
    binder: Binder
    body: object


@dataclass(frozen=True)
class Inline:
    """Contract for one new temporary. Its value was resolved where assigned."""
    binder: Binder
    value: object
    body: object


def engine_name(engine="nominal"):
    if engine not in ("paths", "nominal"):
        raise ValueError(f"Unknown engine {engine!r}")
    return engine


def expected_names(expected):
    """A declaration contract is positional. A mapping or set would lose that meaning."""
    if expected is None:
        return None
    if isinstance(expected, (str, bytes, bytearray)) or not isinstance(expected, Sequence):
        raise TypeError("expected must be an ordered sequence of names, e.g. ('x',)")
    names = tuple(expected)
    if any(type(item) is not str for item in names):
        raise TypeError("every expected name must be a string")
    return names


def _validate(term):
    """Check the original scopes before any substitution can hide a bad link."""
    declared = set()
    inlined = False

    def walk(t, visible):
        nonlocal inlined
        if isinstance(t, Use):
            if type(t.location) is not str:
                raise Unsupported("expected a string location")
            if type(t.binder) is str:
                return  # external
            if not isinstance(t.binder, Binder) or t.binder not in visible:
                raise Unsupported("read outside its declaration's scope")
        elif isinstance(t, (Scope, Inline)):
            b = t.binder
            if (not isinstance(b, Binder) or type(b.name) is not str
                    or type(b.role) is not str):
                raise Unsupported("expected a Binder with string role and name")
            if b in declared:
                raise Unsupported("each declaration needs its own identity")
            declared.add(b)
            if isinstance(t, Inline):
                if inlined:
                    raise Unsupported("only one inline assignment per term is supported")
                inlined = True
                walk(t.value, visible)
            walk(t.body, visible | {b})
        elif type(t) is tuple:
            for item in t:
                walk(item, visible)
        elif type(t) is not str:
            raise Unsupported(f"unexpected term {type(t).__name__}")

    walk(term, set())


def as_nominal(term):
    """Expose the same resolved representation used for alpha-equivalence.

    This returns a term, without enforcing a requested spelling change.
    """
    import nominal_sets as ns
    _inspect(term)
    return _nominal(term, ns, {})


def _nominal(term, ns, env):
    """Compile a resolved term to Nominal Sets, before eliminating temporaries."""
    if isinstance(term, Use):
        if isinstance(term.binder, str):
            return ("external", term.binder)
        return env[term.binder]
    if isinstance(term, (Scope, Inline)):
        atom = ns.Name(term.binder.name)
        body = _nominal(term.body, ns, {**env, term.binder: atom})
        if isinstance(term, Inline):
            # Substitute a whole term for the temporary. Its occurrences are
            # raw atoms so the replacement appears at the expression root.
            value = _nominal(term.value, ns, env)
            return ns.Abs(atom, body).instantiate(value)
        return ("scope", term.binder.role, ns.Abs(atom, body))
    if isinstance(term, tuple):
        return ("tuple", tuple(_nominal(x, ns, env) for x in term))
    if isinstance(term, str):
        return ("text", term)
    raise TypeError(type(term))


def _expand(term, temporary, value):
    """An independent implementation using resolved identities, never spellings."""
    if isinstance(term, Use) and term.binder is temporary:
        return value, 1
    if isinstance(term, Scope):
        result, count = _expand(term.body, temporary, value)
        return Scope(term.binder, result), count
    if isinstance(term, tuple):
        parts = [_expand(x, temporary, value) for x in term]
        return tuple(x for x, _ in parts), sum(n for _, n in parts)
    return term, 0


def _inspect(term):
    """Record ordered declarations and each use's target, retaining repeated uses."""
    _validate(term)
    declarations, reads = [], []

    def visit(t, env, path):
        if isinstance(t, Inline):
            # In this prototype an extraction introduces exactly one read.
            body, n = _expand(t.body, t.binder, t.value)
            if not n:
                raise BindingChange(f"new temporary {t.binder.name!r} has no bound read")
            if n != 1:
                raise Unsupported(f"expected one use of {t.binder.name!r}, found {n}")
            return visit(body, env, path)
        if isinstance(t, Scope):
            index = len(declarations)
            declarations.append(t.binder)
            return ("scope", t.binder.role,
                    visit(t.body, {**env, t.binder: index}, path))
        if isinstance(t, Use):
            path = t.location or path
            if isinstance(t.binder, str):
                reads.append((path, ("external", t.binder), f"external {t.binder!r}"))
            else:
                i = env[t.binder]
                reads.append((path, ("local", i),
                              f"{t.binder.role} {t.binder.name!r} (declaration {i + 1})"))
            return ("read",)
        if isinstance(t, tuple):
            tag = t[0] if t and isinstance(t[0], str) else "items"
            return ("tuple", tuple(visit(x, env, f"{path}/{tag}[{i}]")
                                   for i, x in enumerate(t)))
        if isinstance(t, str):
            return ("text", t)
        raise TypeError(f"unexpected term {type(t).__name__}")

    shape = visit(term, {}, "root")
    return shape, tuple(b.name for b in declarations), reads


def declarations(term):
    """Spellings in binding order, useful for writing an explicit expectation."""
    return _inspect(term)[1]


def assert_terms(before, after, *, expected=None, engine="nominal"):
    """Check a rename, optionally requiring the full vector of new binder labels.

    The default requires Nominal Sets. In nominal mode a disagreement
    between alpha-equivalence and the diagnostic path comparison is an error.
    """
    mode = engine_name(engine)
    wanted = expected_names(expected)
    if mode == "nominal":
        import nominal_sets as ns
    old, _, left = _inspect(before)
    new, names, right = _inspect(after)
    if old != new:
        raise Unsupported("structure or fixed data changed outside the selected rewrite")
    changes = []
    for i, ((source, a, was), (target, b, now)) in enumerate(zip(left, right, strict=True), 1):
        if a != b:
            site = source if source == target else f"{source} -> {target}"
            changes.append(f"Read {i}  {site}\n  was {was}\n  now {now}")
    if mode == "nominal":
        equal = ns.alpha_eq(_nominal(before, ns, {}), _nominal(after, ns, {}))
        if equal != (not changes):
            raise RuntimeError("Nominal Sets and the reference paths disagree")
    if changes:
        raise BindingChange("\n".join(changes))
    if wanted is not None and names != wanted:
        raise ExpectationError(f"expected declarations {wanted!r}, got {names!r}")
