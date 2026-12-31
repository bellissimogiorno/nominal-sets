"""A finite, synchronous π-calculus with name passing and private channels.

Think of a channel as an address. A Send waits until a Receive on that
address can take its message. Parallel puts the two processes side by
side and steps lists the possible results of one interaction.

Sending a channel lets the receiver use it in a later communication. Here a
client sends its private reply address to a server. Only the final report
can be seen on the public output channel.

>>> request, report, value = Name("request"), Name("report"), Name("value")
>>> client = new(lambda r: Send(request, r, receive(r, lambda x: Send(report, x))))
>>> server = receive(request, lambda r: Send(r, value))
>>> waiting, = steps(Parallel(client, server))
>>> isinstance(waiting, New)
True
>>> steps(waiting) == (Send(report, value),)
True

This module explores internal steps. The pi_fm module uses the same
syntax for labelled transitions and bisimulation. See examples/pi.py
for the client and server.

For communication by passing names see Milner, Parrow and Walker,
A Calculus of Mobile Processes, I (1992), p. 1.
https://doi.org/10.1016/0890-5401(92)90008-4

For the process datatype and the τ case of its recursion scheme, see
Gabbay, The π-Calculus in FM, §3.1, equations (11) and (12).
https://doi.org/10.1007/978-94-017-0253-9_10

For the freshness condition on moving a restriction see Bengtson
and Parrow, Formalising the π-calculus using nominal logic, Figure 2 (4).
https://doi.org/10.2168/LMCS-5(2:16)2009

Trace a private reply in ../../docs/PI.md
https://github.com/bellissimogiorno/nominal-sets/blob/main/docs/PI.md
"""
from __future__ import annotations

from collections.abc import Callable, Iterator
from typing import TypeAlias

from nominal_sets import Abs, Name, Nom, alpha_key, support
from nominal_sets._core import _syntax
from nominal_sets._tree import transform

__all__ = [
    "Process", "Stop", "Tau", "Send", "Receive", "Parallel", "New",
    "new", "receive", "steps", "outcomes",
]


@_syntax
class Stop:
    """The inactive process, written 0."""


@_syntax
class Tau:
    """Take one silent step, written τ.P. No communication partner is needed."""

    then: Process = Stop()

    def __post_init__(self) -> None:
        if not isinstance(self.then, Process):
            raise TypeError("Tau requires a process as its continuation")


@_syntax
class Send:
    """Offer message on channel. The continuation waits for a receiver."""

    channel: Name
    message: Name
    then: Process = Stop()

    def __post_init__(self) -> None:
        if not (isinstance(self.channel, Name) and isinstance(self.message, Name)
                and isinstance(self.then, Process)):
            raise TypeError("Send requires two names (channel and message) and a process")


@_syntax
class Receive:
    """Wait on channel. The parameter is bound only in the continuation."""

    channel: Name
    binding: Abs[Process]

    def __post_init__(self) -> None:
        if not (isinstance(self.binding, Abs) and isinstance(self.binding._body, Process)
                and isinstance(self.channel, Name)):
            raise TypeError("Receive requires a channel name and an Abs containing a process")


@_syntax
class Parallel:
    """Run two processes side by side, allowing either to communicate."""

    left: Process
    right: Process

    def __post_init__(self) -> None:
        if not isinstance(self.left, Process) or not isinstance(self.right, Process):
            raise TypeError("Parallel requires two processes")


@_syntax
class New:
    """Restrict the names in a Nom to the process inside it, written ν."""

    scope: Nom[Process]

    def __post_init__(self) -> None:
        if not isinstance(self.scope, Nom) or not isinstance(self.scope._body, Process):
            raise TypeError("New requires a Nom containing a process")


_Prefix: TypeAlias = Tau | Send | Receive
Process: TypeAlias = Stop | _Prefix | Parallel | New


def new(body: Callable[[Name], Process], *, hint: str = "r", sort: str = "default") -> New:
    """Build a process with a fresh private name."""
    channel = Name(hint, sort)
    return New(Nom((channel,), body(channel)))


def receive(channel: Name, then: Callable[[Name], Process], *,
            hint: str = "x", sort: str = "default") -> Receive:
    """Bind a fresh parameter in then. Only messages of its sort match."""
    return Receive(channel, Abs.fresh(then, hint=hint, sort=sort))


def _expose(outer: list[Name], processes: list[Process], *,
            skip_forced: bool = False) -> tuple[list[Name], list[_Prefix]]:
    """Gather active prefixes under one common restriction.

    Open each private scope separately before moving it across a parallel
    sibling. Its locals are now fresh for that sibling, even if both used
    the very same Name. A search may also consume a sole τ, since
    there can be no competing communication at that point.
    """
    private = outer.copy()  # A continuation can add restrictions local to one choice.
    ready: list[_Prefix] = []

    pending = [(p, False) for p in reversed(processes)]
    while pending:
        p, fresh = pending.pop()
        # Walk the left spine directly, saving each right sibling for later.
        while isinstance(p, Parallel):
            pending.append((p.right, fresh))
            p = p.left
        if isinstance(p, _Prefix):
            ready.append(p)
            # Only consulted when this is the sole active prefix.
            sole_fresh = fresh
        elif isinstance(p, New):
            # Freshen nested scopes together. Calling open at every
            # restriction would copy each suffix of a long chain.
            scope = p.scope if fresh else transform(p.scope, fresh_binders=True)
            private.extend(scope._names)
            pending.append((scope._body, True))
        elif not isinstance(p, Stop):
            raise TypeError("expected a π-calculus process")
        # Only now do we know that the τ is alone. Carry its freshness
        # flag into the continuation. Reopening every New in an alternating
        # New/Tau chain would copy the whole remaining suffix at each step.
        if skip_forced and not pending and len(ready) == 1 and isinstance(ready[0], Tau):
            pending.append((ready.pop().then, sole_fresh))
    return private, ready


def _group(ready: list[_Prefix], lo: int, hi: int) -> Process:
    """Halving keeps the call depth logarithmic even for a very wide row."""
    if hi == lo + 1:
        return ready[lo]
    mid = (lo + hi) // 2
    return Parallel(_group(ready, lo, mid), _group(ready, mid, hi))


def _pack(private: list[Name], ready: list[_Prefix]) -> Process:
    """Rebuild in left-to-right order, dropping inactive parts and unused locals."""
    if not ready:
        return Stop()
    body = _group(ready, 0, len(ready))
    if private:
        used = support(body)
        private = [name for name in private if name in used]
    return New(Nom(private, body)) if private else body


def steps(process: Process) -> tuple[Process, ...]:
    """Return one successor per enabled τ prefix or communicating pair.

    Enumerate τ prefixes first, then senders and their matching receivers,
    each left to right. Different moves can have equal successors.
    An empty tuple means the process has no internal step.
    """
    private, ready = _expose([], [process])
    successors = [_pack(*_expose(private, parts)) for parts in _choices(ready)]
    return tuple(successors)


def _choices(ready: list[_Prefix]) -> Iterator[list[Process]]:
    """Yield one row per possible step, preserving left-to-right order."""
    # Only a silent prefix can act on its own.
    if len(ready) < 2:
        if ready and isinstance(ready[0], Tau):
            yield [ready[0].then]
        return

    inputs: dict[tuple[Name, str], list[tuple[int, Abs[Process]]]] = {}
    for j, prefix in enumerate(ready):
        match prefix:
            case Tau():
                parts: list[Process] = [*ready]
                parts[j] = prefix.then
                yield parts
            case Receive():
                # The channel and message sort together select the listeners.
                key = prefix.channel, prefix.binding._name.sort
                inputs.setdefault(key, []).append((j, prefix.binding))

    if not inputs:
        return
    for i, sender in enumerate(ready):
        if isinstance(sender, Send):
            for j, binding in inputs.get((sender.channel, sender.message.sort), ()):
                # Sending a private channel extends its scope to include
                # the receiver. The same outer restriction covers both
                # continuations, so they can use the channel together.
                parts = [*ready]
                parts[i], parts[j] = sender.then, binding.instantiate(sender.message)
                yield parts


def outcomes(process: Process) -> Iterator[Process]:
    """Yield distinct terminal states, including blocked processes.

    Search depth first, skipping runs with a sole active τ and visiting
    the resulting states once up to alpha-equivalence. Parallel order is
    observable in this representation. Every step removes
    one or two prefixes, so the search is finite but can branch widely.
    """
    pending: list[tuple[list[Name], list[Process]]] = [([], [process])]
    seen = set()
    while pending:
        private, ready = _expose(*pending.pop(), skip_forced=True)
        # Only different schedules can converge. Until the first fork,
        # each step consumes a prefix and no previous state can recur.
        if pending or seen:
            # The list records the leaf order. Nom ignores unused locals.
            if (key := alpha_key(Nom(private, ready))) in seen:
                continue
            seen.add(key)
        if choices := [(private, parts) for parts in _choices(ready)]:
            pending.extend(reversed(choices))
        else:
            yield _pack(private, ready)
