"""A fragment of the quantitative logical framework (LF) in Edward Kmett's No.

Upstream repository and the Rust syntax for variables, lambdas and products
https://github.com/ekmett/no
https://github.com/ekmett/no/blob/2a85f5034f6df69f534b0028106ecd1628b6190a/src/core/lf.rs#L135-L178

The type checker tracks how often an input can be used. In Pair(x, x)
both alternatives mention x, but a caller selects only one. Each possible
choice uses x once, so a single ticket can offer a seat or a refund.

An Abs is a lambda. A Pi wraps just its codomain in an Abs. The grade
on Pi determines how an application uses the resources of its argument.
An additive Pair offers two alternatives to a consumer who chooses one.

>>> a, x, y = Const("a"), Name("x"), Name("y")
>>> check(Abs(x, Pair(x, x)), arrow(a, With(a, a)))
>>> whnf(Proj("fst", App(Abs(x, Pair(x, x)), y))) is y
True

The supplied types are assumed well formed. Conversion reduces beta and
projection redexes. Type formation and general LF conversion are omitted.

Find the scope of the model and the Rust source map in ../../docs/NO_LF.md
https://github.com/bellissimogiorno/nominal-sets/blob/main/docs/NO_LF.md
"""
from __future__ import annotations

from collections.abc import Container, Mapping, Sequence
from typing import Literal, TypeAlias

from . import Abs, CaptureError, Name, alpha_eq, substitute_many, support
from ._core import _natural, _restore, _syntax
from ._tree import _outer_frames, _run
from .debruijn import Scope, _UnboundName, _encode, _stack
from .no_lf import TypingError

__all__ = ["Const", "App", "Pi", "With", "Pair", "Proj", "Grade", "arrow",
           "check", "whnf", "normalise", "abstract_pattern", "TypingError"]

Grade: TypeAlias = Literal[0, 1, "many"]


def _grade(q: Grade) -> None:
    if not (type(q) is int and q in (0, 1) or type(q) is str and q == "many"):
        raise ValueError("A quantity must be 0, 1 or 'many'")


# The same records can hold nominal or indexed syntax. In particular an
# indexed Pi has a Scope in the same position as the nominal Abs.
@_syntax
class Const:
    """A fixed global type or family symbol, identified here by a unique string."""

    name: str

    def __post_init__(self) -> None:
        if type(self.name) is not str or not self.name:
            raise ValueError("Expected a nonempty constant name")


@_syntax
class App:
    """An application in either a term or a type, such as ticket trip."""

    function: object
    argument: object


@_syntax
class Pi:
    """Dependent function type. The parameter is out of scope in its own domain."""

    grade: Grade
    domain: object
    codomain: Abs | Scope

    def __post_init__(self) -> None:
        _grade(self.grade)
        if not isinstance(self.codomain, (Abs, Scope)):
            raise TypeError("A Pi codomain needs a binder")


def arrow(domain: object, result: object, grade: Grade = 1) -> Pi:
    """Nondependent arrow. Its anonymous parameter still occupies one slot."""
    return Pi(grade, domain, Abs(Name(), result))


@_syntax
class With:
    """Additive conjunction. The client may choose one field."""

    left: object
    right: object


@_syntax
class Pair:
    """Both alternatives must leave the same linear inputs available."""

    left: object
    right: object


@_syntax
class Proj:
    """Request one alternative of a pair."""

    side: Literal["fst", "snd"]
    pair: object

    def __post_init__(self) -> None:
        if self.side not in ("fst", "snd"):
            raise ValueError("Choose 'fst' or 'snd'")


def _check_declaration(ty: object, env: Container[Name], checked: set[int]) -> None:
    """Check shape and scope once per declaration as the context grows.

    Support alone would accept a raw Index or None (our inference marker)
    as a type. A previously checked type stays in scope after each extension.
    """
    if type(ty) is Const or id(ty) in checked:
        return
    pending = [(ty, True)]
    terms, types = set(), set()
    while pending:
        node, is_type = pending.pop()
        # A shared literal can be legal as an argument and illegal as a type.
        # Check each node once per role.
        seen = types if is_type else terms
        if (key := id(node)) in seen:
            continue
        seen.add(key)
        match node:
            case App():
                pending.extend(((node.argument, False), (node.function, False)))
            case With():
                pending.extend(((node.right, True), (node.left, True)))
            case Proj():
                pending.append((node.pair, False))
            case Pi():
                if not isinstance(node.codomain, Abs):
                    raise TypingError("A nominal Pi needs an Abs codomain. Decode indices first")
                pending.extend(((node.codomain._body, True), (node.domain, True)))
            case Const() | Name():
                continue
            case _ if is_type:
                raise TypingError("Expected a type of the LF fragment")
            # Only terms admit a pair, a lambda or a natural number.
            case Pair():
                pending.extend(((node.right, False), (node.left, False)))
            case Abs():
                pending.append((node._body, False))
            case _ if type(node) is not int or node < 0:
                raise TypingError("Expected nominal LF syntax in a declaration")

    for name in support(ty):
        if name not in env:
            raise TypingError(f"Undeclared name in type: {name!r}")
    checked.add(id(ty))


def check(term: object, expected: object,
          context: Mapping[Name, tuple[Grade, object]] | None = None, *,
          max_steps: int = 1000) -> None:
    """Check a nominal term against a type, raising TypingError on rejection.

    Context entries are (grade, type) pairs in declaration order. Types
    can refer to earlier names, even erased ones. Their syntax and scope
    are checked here. The caller supplies well-kinded families. Only
    linear declarations have a resource to spend. Lambda parameters
    obtain their types from the expected Pi, so a bare lambda cannot be
    the head of an inferred application. Each individual head reduction
    or normalisation during type conversion has a budget of max_steps.
    Exhaustion raises RuntimeError, leaving the judgment undecided.
    """
    _natural(max_steps, "max_steps")
    if context is not None and not isinstance(context, Mapping):
        raise TypeError("Use a mapping of names to (grade, type) pairs")
    env: dict[Name, tuple[Grade, object]] = {}
    available: set[Name] = set()
    checked: set[int] = set()
    for name, entry in (() if context is None else context.items()):
        if not isinstance(name, Name) or not isinstance(entry, tuple) or len(entry) != 2:
            raise TypeError("Expected a name and a (grade, type) pair")
        grade, ty = entry
        _grade(grade)
        _check_declaration(ty, env, checked)
        env[name] = entry
        if grade == 1:
            available.add(name)
    _check_declaration(expected, env, checked)
    # Every product in the checked declarations and goal has an Abs
    # codomain. Neither reduction nor substitution introduces indices.

    # An input token can be rebound inside its own scope. Resolve uses
    # directly, copying syntax only when a type needs an actual argument.
    aliases = {}

    def align(value, names):
        if not names or type(value) in (Const, int):
            return value
        if isinstance(value, Name):
            return names.get(value, value)
        refs = {n: names[n] for n in support(value) if n in names}
        return substitute_many(value, refs) if refs else value

    def visit(t, target, live, left):
        # A yield with no target asks for the inferred type of a subterm.
        # Expose its head with whnf before applying or projecting from it.
        match t:
            case Abs():
                # Align a whole lambda prefix with its products. Reopening
                # every suffix would copy a long telescope quadratically.
                names = []
                renaming = {}
                goal = target

                while isinstance(t, Abs):
                    goal = whnf(goal, max_steps=max_steps)
                    if not isinstance(goal, Pi):
                        raise TypingError("A lambda requires an expected Pi")
                    token = t._name
                    x = token.fresh() if token in env else token
                    y = goal.codomain._name
                    if x.sort != y.sort:
                        raise TypingError("Lambda and product parameter sorts differ")
                    env[x] = goal.grade, align(goal.domain, renaming)
                    if live and goal.grade == 1:
                        left.add(x)
                    names.append((token, x, aliases.get(token)))
                    if x is not token:
                        aliases[token] = x
                    renaming[y] = x
                    t, goal = t._body, goal.codomain._body
                yield t, align(goal, renaming), live, left
                for token, x, previous in reversed(names):
                    if x in left:
                        raise TypingError("Unused linear parameter")
                    del env[x]
                    _restore(aliases, token, previous)
                return target

            case Name():
                t = aliases.get(t, t)
                if (entry := env.get(t)) is None:
                    raise TypingError(f"Unknown input: {t!r}")
                q, actual = entry
                if live and q == 0:
                    raise TypingError("Erased variable used in a live term")
                if live and q == 1:
                    if t not in left:
                        raise TypingError("Linear input unavailable or already consumed")
                    left.remove(t)
            case App():
                fn = whnf((yield t.function, None, live, left), max_steps=max_steps)
                if not isinstance(fn, Pi):
                    raise TypingError("Application requires a function")
                # Erased arguments are checked without charging uses. A reusable
                # argument may spend its own local resources but no outer ones.
                resources = left if fn.grade == 1 else set()
                yield t.argument, fn.domain, live and fn.grade != 0, resources
                actual = fn.codomain.instantiate(align(t.argument, aliases))
            case Pair():
                target = whnf(target, max_steps=max_steps) if target is not None else None
                if target is not None and not isinstance(target, With):
                    raise TypingError("An additive pair needs a With type")
                # Start both alternatives with the same resources. If term and
                # goal are shared, both branches must have the same result.
                fst, snd = (None, None) if target is None else (target.left, target.right)
                other = None if t.left is t.right and fst is snd else left.copy()
                a = yield t.left, fst, live, left
                if other is None:
                    return With(a, a)
                b = yield t.right, snd, live, other
                if left != other:
                    raise TypingError("Alternatives consume different linear inputs")
                return With(a, b)
            case Proj():
                pair = whnf((yield t.pair, None, live, left), max_steps=max_steps)
                if not isinstance(pair, With):
                    raise TypingError("Projection requires a With type")
                actual = pair.left if t.side == "fst" else pair.right
            case _ if type(t) is int and t >= 0:
                actual = Const("nat")
            case _:
                raise TypingError("Expected a nominal term of the LF fragment")

        if target is not None and actual is not target and not alpha_eq(actual, target):
            if not alpha_eq(normalise(actual, max_steps=max_steps),
                            normalise(target, max_steps=max_steps)):
                raise TypingError(f"Expected {target!r}, inferred {actual!r}")
        return actual

    _run(visit, term, expected, True, available)
    if available:
        raise TypingError("Unused linear input")


_ELIMINATIONS = (App, Proj)  # Both ask for the head of a subterm.


def whnf(term: object, *, max_steps: int = 100) -> object:
    """Reduce beta redexes and projections at the head, without running check.

    An unselected field need never be evaluated. A free head is neutral,
    so rebuild any pending applications and projections in their original
    order. A finite bound is needed because raw syntax can diverge.
    """
    _natural(max_steps, "max_steps")
    frames: list[App | Proj] = []
    while True:
        head = term
        while isinstance(head, _ELIMINATIONS):
            frames.append(head)
            head = head.function if isinstance(head, App) else head.pair
        if not frames:
            return term
        # An application needs a lambda. A projection needs a pair.
        call = isinstance(frames[-1], App)
        if not isinstance(head, Abs if call else Pair):
            # A neutral head leaves its arguments and projections pending.
            # If the whole chain is intact, return it without rebuilding.
            if frames[0] is term:
                return term
            for op in _outer_frames(frames, term, _ELIMINATIONS):
                term = App(term, op.argument) if isinstance(op, App) else Proj(op.side, term)
            return term
        if max_steps == 0:
            raise RuntimeError("LF head reduction step limit reached")
        frame = frames.pop()
        max_steps -= 1
        if call:
            # The identity returns its argument untouched. Looking through
            # it on every step would scan a long chain quadratically.
            term = frame.argument if head._body is head._name else head.instantiate(frame.argument)
        else:
            term = head.left if frame.side == "fst" else head.right


def abstract_pattern(rhs: object, parameters: Sequence[Name], *,
                     ambient: Sequence[Name] = ()) -> object:
    """Solve one rigid pattern ?F x ... y = rhs by ordered abstraction.

    The unknown was created with 'ambient' in scope (nearest first).
    Its arguments, in application order, must be distinct newer locals.
    A solution may mention no other free name.
    The right side is assumed rigid, with no unsolved metavariables.
    """
    newest_first = _stack(parameters)
    stack = _stack(ambient)
    if not set(stack).isdisjoint(newest_first):
        raise ValueError("Pattern arguments must be younger than the unknown")
    # Use the same snapshots for checking and binding. The last argument
    # becomes the innermost binder, on top of the stack.
    stack.extend(reversed(newest_first))
    try:
        # Check the representation too. An indexed occurrence would be
        # invisible to a test of free nominal support alone.
        _encode(rhs, stack)
    except _UnboundName as error:
        # A cycle or an invalid literal is also a ValueError, but adding
        # a parameter would never repair either of those.
        raise CaptureError(f"A local name would escape the scope of the unknown. {error}") from error
    for name in newest_first:
        rhs = Abs(name, rhs)
    return rhs


def normalise(term: object, *, max_steps: int = 1000) -> object:
    """Normalise under binders using delayed arguments and fresh neutral names.

    A closure is a subterm with its lexical environment. Each environment
    entry holds a name, a closure and the previous environment. Quoting a
    binder extends the environment with a fresh name in place of No's rigid
    level. Only exporting the result to indices needs to count binders.
    """
    _natural(max_steps, "max_steps")
    memo = {}

    def spend(steps=1):
        nonlocal max_steps
        max_steps -= steps
        if max_steps < 0:
            raise RuntimeError("LF normalisation step limit reached")

    def head(t, env):
        """Reduce the head and collect any applications or projections it cannot consume."""
        # Keep the original call so readback can reuse it. Its argument
        # needs the environment at this call site. A projection needs none.
        spine = []
        while True:
            if isinstance(t, App):
                spine.append((t, env))
                t = t.function
            elif isinstance(t, Proj):
                spine.append(t)
                t = t.pair
            elif isinstance(t, Name):
                entry = env
                while entry is not None and entry[0] is not t:
                    entry = entry[2]
                if entry is None:
                    break
                t, env = entry[1]
            elif spine and isinstance(t, Abs) and type(spine[-1]) is tuple:
                call, caller = spine.pop()
                spend()
                if t._body is t._name:
                    # An identity continues in the caller's environment directly.
                    t, env = call.argument, caller
                else:
                    env = (t._name, (call.argument, caller), env)
                    t = t._body
            elif spine and isinstance(t, Pair) and isinstance(spine[-1], Proj):
                t = t.left if spine.pop().side == "fst" else t.right
                spend()
            else:
                break
        # A suspended pair or binder should not retain an empty list.
        return t, env, spine or None

    def quote(t, env):
        # Literals and symbols never depend on the lexical environment.
        if type(t) is Const or type(t) is int and t >= 0:
            return t
        # A shared subterm may have a different meaning under a binder.
        # Retain the environment so its identity cannot be recycled.
        key = id(t), id(env)
        if key in memo:
            _, result, cost = memo[key]
            spend(cost)  # Count each occurrence against the same budget.
            return result
        original_env, before = env, max_steps
        t, env, spine = head(t, env)

        if isinstance(t, Abs):
            fresh = t._name.fresh()
            body = yield t._body, (t._name, (fresh, None), env)
            t = Abs(fresh, body)
        elif isinstance(t, Pi):
            # Each yield requests a normal form. Python evaluates arguments
            # left to right, so the domain is complete before the codomain starts.
            t = Pi(t.grade, (yield t.domain, env), (yield t.codomain, env))
        elif isinstance(t, (Pair, With)):
            left = yield t.left, env
            right = yield t.right, env
            if left is not t.left or right is not t.right:
                t = type(t)(left, right)
        elif not (isinstance(t, (Name, Const)) or type(t) is int and t >= 0):
            raise TypingError("Expected nominal LF syntax")

        # Work from the head outwards. Pop each call before descending
        # into its argument so suspended visits keep only pending work.
        while spine:
            if type(spine[-1]) is tuple:
                call, caller = spine.pop()
                argument = yield call.argument, caller
                t = call if t is call.function and argument is call.argument else App(t, argument)
            else:
                proj = spine.pop()
                t = proj if proj.pair is t else Proj(proj.side, t)
        memo[key] = original_env, t, before - max_steps
        return t

    return _run(quote, term, None)
