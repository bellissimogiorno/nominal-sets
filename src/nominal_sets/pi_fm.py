"""Labelled transitions and strong bisimulation for the finite π-calculus.

What can a listener learn? A transition pairs an action, such as sending
a channel, with the process that remains. Two processes are bisimilar if
each can match every step of the other and continue matching afterwards.

In The π-Calculus in FM (2003), §3.2, Murdoch J. Gabbay binds one name
across the action and its continuation. See Definitions 26–27 and Figure 1.
https://doi.org/10.1007/978-94-017-0253-9_10

A private name sent on a public channel becomes available to the observer
and stays the same name in subsequent actions.

>>> from nominal_sets.pi import new
>>> a = Name("a")
>>> shared = new(lambda r: Send(a, r, Send(a, r)))
>>> first, = transitions(shared)
>>> r, (action, after) = first.open()
>>> action == Output(a, r) and after == Send(a, r)
True
>>> separate = new(lambda r: Send(a, r, new(lambda s: Send(a, s))))
>>> bisimilar(shared, separate)
False

Use pi.steps for internal execution alone. See examples/pi_fm.py for
the observer.

Follow the rules and input quantifiers in ../../docs/PI_FM.md
https://github.com/bellissimogiorno/nominal-sets/blob/main/docs/PI_FM.md
"""
from __future__ import annotations

from collections.abc import Iterator, Sequence
from dataclasses import dataclass
from typing import Literal, TypeAlias

from nominal_sets import Abs, Name, Nom, support, swap
from nominal_sets._core import _require_name, _syntax_equal
from nominal_sets._tree import _describe, _run, transform
from nominal_sets.pi import New, Parallel, Process, Receive, Send, Stop, Tau

__all__ = [
    "Action", "Input", "Output", "Silent", "Residual",
    "transitions", "early_transitions", "bisimilar",
]


@dataclass(frozen=True, slots=True)
class Silent:
    """An internal action τ, caused by a Tau prefix or a rendezvous."""


@dataclass(frozen=True, slots=True)
class _Message:
    channel: Name
    message: Name

    def __post_init__(self) -> None:
        _require_name(self.channel)
        _require_name(self.message)


@dataclass(frozen=True, slots=True)
class Input(_Message):
    """An input on channel. In a late transition, message is the parameter."""


@dataclass(frozen=True, slots=True)
class Output(_Message):
    """An output on channel. A bound message exports a private name."""


Action: TypeAlias = Silent | Input | Output
Residual: TypeAlias = Abs[tuple[Action, Process]]
# During a derivation keep the binder open. Every parameter is allocated
# fresh for the source, its parallel neighbours and any external message.
_Opened: TypeAlias = tuple[Name, Action, Process]
_Mode: TypeAlias = Literal["early", "late"]
_SILENT = (Silent,)


def _listeners(moves: Sequence[_Opened]) -> dict[tuple[Name, str], list[Abs[Process]]]:
    """Group all input continuations by channel and message sort in derivation order."""
    listeners: dict[tuple[Name, str], list[Abs[Process]]] = {}
    for x, inp, q in moves:
        if isinstance(inp, Input):
            listeners.setdefault((inp.channel, x.sort), []).append(Abs(x, q))
    return listeners


def _communicate(senders: Sequence[_Opened], receivers: Sequence[_Opened],
                 *, reverse: bool) -> Iterator[_Opened]:
    """Com and Close, retaining the original left-to-right process order."""
    listeners = None
    for z, out, p in senders:
        if not isinstance(out, Output):
            continue
        # Build the index on the first send. An empty one ends this search.
        listeners = listeners or _listeners(receivers)
        if not listeners:
            return
        for listener in listeners.get((out.channel, out.message.sort), ()):
            received = listener.instantiate(out.message)
            target: Process = Parallel(received, p) if reverse else Parallel(p, received)
            # Close. The observer sees only τ, so an exported name becomes
            # private again, this time around *both* continuations.
            yield Name(), Silent(), (New(Nom((z,), target)) if out.message == z else target)


def _idle(p: Process) -> bool:
    """An inherited action takes precedence over Stop, as in pi._expose."""
    if type(p) is Stop:
        return True
    return isinstance(p, Stop) and not isinstance(p, (Tau, Send, Receive, Parallel, New))


def _moves(process: Process) -> Sequence[_Opened]:
    """Derive the late rules of Figure 1. Keep the syntax of each target."""
    if not isinstance(process, Process):
        raise TypeError("expected a π-calculus process")
    used = set()

    def derive(p: Process, restricted: bool):
        if isinstance(p, Parallel):
            left = yield p.left, restricted
            right = yield p.right, restricted
            # Par. A visible offer remains possible even if a partner is ready.
            moves = [(z, a, Parallel(t, p.right)) for z, a, t in left]
            moves.extend((z, a, Parallel(p.left, t)) for z, a, t in right)
            moves.extend(_communicate(left, right, reverse=False))
            moves.extend(_communicate(right, left, reverse=True))
            return moves
        if isinstance(p, New):
            # Open each outer restriction independently, including repeated
            # uses in parallel. Freshen nested binders in the same pass.
            # Each private name now belongs to just one scope, so all
            # restrictions can share the set of uses.
            scope = p.scope if restricted else transform(p.scope, fresh_binders=True)
            moves = yield scope._body, True
            # An unused declaration must not leave a spurious restriction
            # around the target of an Open step.
            # Keep declaration order and support fast membership tests.
            private = {x: None for x in scope._names if x in used}
            results = []
            for z, action, target in moves:
                if not isinstance(action, Silent) and action.channel in private:
                    continue  # An observer cannot use a private subject.
                remaining = private
                if isinstance(action, Output) and action.message in private:
                    # Open. Move only the exported name to the residual.
                    z = action.message
                    remaining = private.copy()
                    del remaining[z]
                # Res also lets a private communication cross its restriction.
                results.append((z, action, New(Nom(remaining, target)) if remaining else target))
            return results
        if _idle(p):
            return ()
        if restricted:
            used.update(support(p))
        if isinstance(p, Tau):
            return ((Name(), Silent(), p.then),)
        if isinstance(p, Send):
            return ((Name(), Output(p.channel, p.message), p.then),)
        # Outside a restriction only active inputs need a fresh parameter.
        # A send or τ can keep its entire continuation untouched.
        x, body = (p.binding._name, p.binding._body) if restricted else p.binding.open()
        return ((x, Input(p.channel, x), body),)

    return _run(derive, process, False)


def transitions(process: Process) -> tuple[Residual, ...]:
    """Enumerate all late transitions, one residual per derivation.

    Open each Abs once. Its parameter is the input variable or the private
    name revealed by a bound output. Silent actions and public outputs
    have an unused parameter. The result is finite even for an input.
    """
    return tuple(Abs(z, (action, target)) for z, action, target in _moves(process))


def early_transitions(process: Process, message: Name) -> tuple[Residual, ...]:
    """All non-input moves plus the early inputs of one concrete message.

    Late inputs stand for an infinite family. Instantiate the label and
    its target together, retaining an unused binder for the early action.
    The supplied message never restricts internal communication.
    """
    _require_name(message)
    results = []
    for z, action, target in _moves(process):
        if isinstance(action, Input):
            if z.sort != message.sort:
                continue
            target = Abs(z, target).instantiate(message)
            z, action = Name(), Input(action.channel, message)
        results.append(Abs(z, (action, target)))
    return tuple(results)


def _without_idle(p: Process) -> Process:
    """Strip idle neighbours, even in a deeply nested row."""
    while isinstance(p, Parallel):
        if _idle(p.left):
            p = p.right
        elif _idle(p.right):
            p = p.left
        else:
            break
    return p


def _trace(p: Process) -> list[tuple] | None:
    """Read one sequential interaction, or defer to the parallel rules.

    An input or first export records the sort of the name it introduces.
    Later mentions use that event's number, even for a channel. Free names
    keep their identities. A private name has no number until it is sent.
    Rebinding a token shadows its previous meaning for the rest of the
    walk, since there are no branches to re-enter.
    """
    symbols: dict[Name, int | None] = {}
    events = []
    while True:
        match p:
            case Receive():
                # Resolve the channel before introducing the input parameter.
                if (channel := symbols.get(p.channel, p.channel)) is None:
                    return events  # A private subject needs an internal partner.
                x, p = p.binding._name, p.binding._body
                symbols[x] = len(events)
                events.append((Input, channel, x.sort))
            case Send():
                if (channel := symbols.get(p.channel, p.channel)) is None:
                    return events
                x, p = p.message, p.then
                if (message := symbols.get(x, x)) is None:
                    symbols[x] = len(events)
                    events.append((Output, channel, x.sort))  # First public export.
                else:
                    events.append((Output, channel, message))
            case New():
                for x in p.scope._names:
                    symbols[x] = None
                p = p.scope._body
            case Parallel():
                p = _without_idle(p)
                if isinstance(p, Parallel):
                    return None  # Both sides may act. Use the full rules.
            case Tau():
                while isinstance(p, Tau):
                    events.append(_SILENT)
                    p = p.then
            case Stop():
                return events
            case _:
                raise TypeError("expected a π-calculus process")


def _simple(p: Process) -> bool:
    """These exact constructors have disjoint sets of initial actions."""
    kind = type(p)
    return kind is Stop or kind is Tau or kind is Send or kind is Receive


def bisimilar(left: Process, right: Process, *, mode: _Mode = "late") -> bool:
    """Decide strong late or early bisimilarity for finite processes.

    Each move must be matched in both directions, including τ. For a late
    input one matching continuation must work for every message. Early
    bisimulation may select a different match for each message. See
    Gabbay, §3.2, equation (19) and the paragraph after it for the two
    tests over the same late transition relation.
    """
    if not isinstance(left, Process) or not isinstance(right, Process):
        raise TypeError("expected two π-calculus processes")
    if mode not in ("early", "late"):
        raise ValueError("mode must be 'early' or 'late'")

    memo: dict[tuple, bool] = {}

    def compare(p: Process, q: Process):
        # The inactive process cannot move or communicate. Remove it before
        # comparing, so a shared continuation remains identical on both sides.
        if isinstance(p, Parallel):
            p = _without_idle(p)
        if isinstance(q, Parallel):
            q = _without_idle(q)
        # A τ or output prefix offers exactly one step. Consume matching
        # runs without traversing or memoising every suffix.
        while p is not q and (kind := type(p)) is type(q) and (kind is Tau or kind is Send):
            if kind is Send and (p.channel is not q.channel or p.message is not q.message):
                return False
            p, q = p.then, q.then
        if p is q:
            return True
        # A subclass still offers its parent's action. Let the trace or
        # transition rules compare it, just as they do inside Parallel.
        if type(p) is not type(q) and _simple(p) and _simple(q):
            return False
        # Without concurrency a listener can give every input a fresh
        # name. Other choices can only identify names in that same trace.
        # Comparing once avoids memoising the whole chain of suffixes.
        if (first := _trace(p)) is not None and (second := _trace(q)) is not None:
            return first == second
        # A subclass's own equality may ignore an observable message.
        if _syntax_equal(p, q, strict=True):
            return True
        # The joint orbit remembers which public channels are shared.
        # The same traversal collects the free names to try as inputs.
        # Every child comparison consumes a prefix on each side. Suspend
        # the enclosing search until the child has returned its verdict.
        key, names = _describe((p, q))
        if key not in memo:
            a, b = _moves(p), _moves(q)
            memo[key] = (yield from simulates(a, b, names)) and (yield from simulates(b, a, names))
        return memo[key]

    def simulates(moves: Sequence[_Opened], replies: Sequence[_Opened],
                  names: tuple[Name, ...]):
        listeners = None
        for z, action, target in moves:
            if isinstance(action, Input):
                listeners = listeners or _listeners(replies)
                candidates = listeners.get((action.channel, z.sort))
                if not candidates or not (yield from match_input(Abs(z, target), candidates, z.sort, names)):
                    return False
            else:
                for x, other, q in replies:
                    if type(other) is not type(action) or x.sort != z.sort:
                        continue
                    # _moves allocated z fresh for both processes.
                    # Compare bound outputs at that single name.
                    if isinstance(other, Output) and other.message is x:
                        other, q = swap((other, q), x, z)
                    if other == action and (yield (target, q)):
                        break
                else:
                    return False
        return True

    def match_input(source: Abs[Process], candidates: list[Abs[Process]],
                    sort: str, names: tuple[Name, ...]):
        # As in logic.forall, the support and one fresh name represent
        # every message. Explicit loops allow each comparison to suspend.
        values = (Name(sort=sort), *(n for n in names if n.sort == sort))
        if mode == "late":  # One reply must work for every message.
            for reply in candidates:
                for value in values:
                    if not (yield (source.instantiate(value), reply.instantiate(value))):
                        break
                else:
                    return True
            return False
        # Early input can select a different reply for each message.
        for value in values:
            target = source.instantiate(value)
            for reply in candidates:
                if (yield (target, reply.instantiate(value))):
                    break
            else:
                return False
        return True

    return _run(compare, left, right)
