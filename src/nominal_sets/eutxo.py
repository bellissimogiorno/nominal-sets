"""Idealised extended UTxO with nominally private transaction links.

A Python port of Murdoch J. Gabbay's Language.Nominal.Examples.IdealisedEUTxO.
https://github.com/bellissimogiorno/nominal/blob/master/src/Language/Nominal/Examples/IdealisedEUTxO.hs

UTxO stands for unspent transaction output. To spend one, give a later
input the same position, a Name shared by the two transactions. A Chunk
groups transactions into a history.

For the mathematical model see Murdoch J. Gabbay, Algebras of UTxO blockchains
(2021), §3. Definition 3.4.1 gives the conditions for a chunk
and Definition 3.4.10 says when it is a blockchain.
https://doi.org/10.1017/S0960129521000438

Definition 3.1.2(4) uses finite sets of inputs and outputs and excludes
a transaction with neither. Python stores ordered tuples and follows
the Haskell example in accepting such a transaction. An empty history
contains no transactions.

The output stores a value (the datum) and a spending rule (the validator).
The input supplies an argument to the rule (the redeemer). For example,
a counter can store 7 and accept an "increment" request only if the next
value is 8. Once the rule accepts the spend, the chunk binds the shared
position as a private name.

Use Chunk.from_transactions in chronological order, or older.then(newer).
These operations raise ValidationError on an invalid history. Python's
tx_list_to_chunk and concat_chunk follow the Haskell functions
txListToChunk and concatChunk. They take the newest item first and
return None on validation failure. Stored histories are newest first.

An input can await funding from an earlier fragment. Wrap a chunk in
Blockchain to require that every input has already been funded.
See examples/idealised_eutxo.py in the source distribution for worked examples.

Check a spend in ../../docs/EUTXO.md
https://github.com/bellissimogiorno/nominal-sets/blob/main/docs/EUTXO.md
"""
from __future__ import annotations

from collections.abc import Callable, Iterable
from dataclasses import dataclass, is_dataclass
from itertools import chain
from typing import TypeAlias, TypeVar

from nominal_sets import CaptureError, Name, Nom, alpha_eq, orbit_key, support
from nominal_sets._core import _AMBIGUOUS_INPUTS, _Nameless, _syntax
from nominal_sets._tree import _enter, _run

__all__ = [
    "ValidationError", "position", "Input", "Output", "Transaction", "Context",
    "ValTriv", "Val", "ValFin", "Validator", "transaction_valid", "tx_point",
    "contexts_of_tx", "Chunk", "Blockchain", "chunk_binding_ok", "chunk_validators_ok",
    "is_chunk", "is_blockchain", "same_boundary", "input_positions", "output_positions",
    "singleton_chunk", "tx_list_to_chunk",
    "nom_tx_list_to_nom_chunk", "nom_tx_list_to_chunk", "append_tx_chunk",
    "concat_chunk", "reverse_txs_of", "chunk_head", "chunk_tail", "chunk_take_end",
    "is_prefix_chunk", "sub_tx_list_of", "chunk_to_hd_hd_tl",
]


class ValidationError(ValueError):
    """Ill-formed history, invalid spend, or unresolved blockchain input.

    Spend errors number transactions from the oldest, starting at one.
    Input numbers use the original spending transaction's order, also from
    one. A predicate failure retains the underlying exception as __cause__.
    """


def position(hint: str = "p") -> Name:
    """Allocate a new position. Reuse the returned object to make a link."""
    return Name(hint, sort="position")


_T = TypeVar("_T")


def _ordered(items: Iterable[_T], label: str) -> Iterable[_T]:
    """Keep repeats and order. Never silently iterate the keys of a mapping."""
    if type(items) is not tuple and type(items) is not list and isinstance(items, _AMBIGUOUS_INPUTS):
        raise TypeError(f"Give {label} in order, using a list, tuple or iterator")
    return items


def _records(items: Iterable[_T], kind: type[_T], label: str) -> tuple[_T, ...]:
    """Take one ordered snapshot and check each record before using it."""
    records = tuple(_ordered(items, label))
    for item in records:
        if not isinstance(item, kind):
            raise TypeError(f"expected {kind.__name__} records")
    return records


@_syntax
class Input:
    """Request a spend at position, passing redeemer to the output's rule."""

    position: Name
    redeemer: object = None

    def __post_init__(self) -> None:
        if not isinstance(self.position, Name):
            raise TypeError("an input position must be a Name")


@dataclass(frozen=True, slots=True)
class ValTriv:
    """Accept every spend."""

    def validate(self, datum: object, context: Context) -> bool:
        """Accept regardless of the stored datum or spending transaction."""
        return True


def _decision(predicate: Callable[..., bool], *args: object, where: str = "") -> bool:
    """Call one rule, retaining the cause without printing the payload."""
    try:
        result = predicate(*args)
    except Exception as exc:
        raise ValidationError(f"{where}validator raised an exception") from exc
    if type(result) is not bool:
        raise ValidationError(f"{where}validator must return a bool")
    return result


@dataclass(frozen=True, slots=True, eq=False)
class Val(_Nameless):
    """Wrap a pure predicate invariant under uniform renaming of its arguments.

    For example, Val(lambda d, ctx: d == ctx.focus.redeemer) compares the
    stored datum with the value supplied by the spender. A rule can compare
    positions within its arguments. Depending on a captured position or on
    a name's spelling can change the answer when a scope opens.

    A callable record, including a nominal closure, must have empty
    support. Pass names in the datum or redeemer so they move with the
    transaction. For opaque Python code, equivariance remains a promise.
    Validation may run several times, including when reading unspent outputs.
    Two wrappers of the same class compare equal when they hold the same
    callable. A subclass can override validate, keeping the same fields. Put
    additional data in a surrounding record, the datum or the redeemer.
    """

    predicate: Callable[[object, Context], bool]

    def __post_init__(self) -> None:
        if not callable(self.predicate):
            raise TypeError("Val requires a callable")
        self._check_support()

    def _check_support(self) -> None:
        # Val is a nominal constant. Hiding a closure's declared dependency
        # here could let a spend pass on construction and fail as soon as
        # the chunk opens its private links under fresh names.
        if is_dataclass(self.predicate):
            try:
                names = support(self.predicate)
            except (TypeError, ValueError) as exc:
                raise ValidationError("Val needs a callable record with checkable support") from exc
            if names:
                raise ValidationError("Val requires empty support. Pass names in the datum or redeemer")

    def __eq__(self, other: object) -> bool:
        return type(self) is type(other) and self.predicate is other.predicate

    def __hash__(self) -> int:
        return id(self.predicate)

    def validate(self, datum: object, context: Context) -> bool:
        """Require a bool. Wrap predicate exceptions in ValidationError."""
        self._check_support()
        return _decision(self.predicate, datum, context)


@dataclass(frozen=True, slots=True, init=False)
class ValFin(_Nameless):
    """Finite decision table up to renaming, with a default for other cases.

    Each rule is (datum, context, decision). Uniformly renaming the positions
    gives another instance of the same pattern, called its orbit. The last
    rule for an orbit wins. The default decision is to reject the spend.

    Read exception_patterns to inspect the immutable orbit keys whose
    decisions differ from the default. Each key is orbit_key((datum, context)).
    These keys preserve name sharing and omit the spelling of positions.
    Like Val, this table is a nominal constant. Subclasses can override
    methods but must keep the same stored fields.
    """

    default: bool
    exception_patterns: frozenset[tuple]

    def __init__(self, rules: Iterable[tuple[object, Context, bool]] = (),
                 *, default: bool = False) -> None:
        if type(default) is not bool:
            raise TypeError("expected a Boolean default")
        exceptions: set[tuple] = set()
        for row in _ordered(rules, "validator rules"):
            datum, context, decision = _ordered(row, "the fields of a validator rule")
            if not isinstance(context, Context) or type(decision) is not bool:
                raise TypeError("expected (datum, Context, bool) rules")
            # One key preserves sharing between datum and context. Separate
            # keys would forget whether the same name occurs in both.
            update = exceptions.discard if decision == default else exceptions.add
            update(orbit_key((datum, context)))
        object.__setattr__(self, "default", default)
        object.__setattr__(self, "exception_patterns", frozenset(exceptions))

    def validate(self, datum: object, context: Context) -> bool:
        """Flip the default exactly for the patterns in the exception set."""
        return self.default != (orbit_key((datum, context)) in self.exception_patterns)

    def _constant(self, datum: object) -> bool:
        """Check the remaining argument of a table with no exceptions."""
        orbit_key(datum)
        return self.default

    def __eq__(self, other: object) -> bool:
        if type(other) is not type(self):
            return NotImplemented
        if self is other:
            return True
        if (self.default != other.default
                or hash(self.exception_patterns) != hash(other.exception_patterns)):
            return False
        # An orbit key treats validators as constants. Two independently
        # built tables can therefore contain equal but distinct earlier
        # tables at arbitrary depth. Give each distinct subtable a local
        # number, shared between the two walks. Process shared tables once.
        seen: dict[int, int] = {}
        numbers: dict[tuple, int] = {}

        def number(table):
            if (table_id := id(table)) in seen:
                return seen[table_id]
            patterns = set()
            for key in table.exception_patterns:
                parts = []
                for token in key:
                    # A scalar row has its value in slot 1.
                    if isinstance(token[1], ValFin):
                        token = (token[0], (yield (token[1],)))
                    parts.append(token)
                patterns.add(tuple(parts))
            shape = (type(table), table.default, frozenset(patterns))
            seen[table_id] = numbers.setdefault(shape, len(numbers))
            return seen[table_id]

        return _run(number, self) == _run(number, other)

    def __repr__(self) -> str:
        # Contexts can refer to whole earlier tables. Expanding a shared
        # table at every occurrence makes innocuous test failures unreadable.
        return f"ValFin(default={self.default}, exceptions={len(self.exception_patterns)})"


Validator: TypeAlias = ValTriv | Val | ValFin


@_syntax
class Output:
    """Store the datum and validator to use when a later input spends position.

    Every validator, including an overridden validate method, must return
    a bool. A truthy value such as the string "False" cannot approve a spend.
    """

    position: Name
    datum: object = None
    validator: Validator = ValTriv()

    def __post_init__(self) -> None:
        if not isinstance(self.position, Name):
            raise TypeError("an output position must be a Name")
        if not isinstance(self.validator, Validator):
            raise TypeError("use Val(predicate), ValTriv() or ValFin(rules)")


@_syntax
class Transaction:
    """An ordered collection of input and output records.

    Construction copies two ordered iterables into tuples. Sets could remove
    duplicate inputs before validation. Use immutable nominal
    data for redeemers and datums because nested payloads are shared. Call
    transaction_valid for the local position check, or build a Chunk to
    check spends against earlier outputs as well.
    """

    inputs: tuple[Input, ...] = ()
    outputs: tuple[Output, ...] = ()

    def __post_init__(self) -> None:
        object.__setattr__(self, "inputs", _records(self.inputs, Input, "inputs"))
        object.__setattr__(self, "outputs", _records(self.outputs, Output, "outputs"))


@_syntax
class Context(Transaction):
    """The spending transaction, with the input being checked moved first."""

    def __post_init__(self) -> None:
        Transaction.__post_init__(self)
        if not self.inputs:
            raise ValueError("a context needs a focused input")

    @property
    def focus(self) -> Input:
        """The particular input whose redeemer the validator should inspect."""
        return self.inputs[0]

    @property
    def position(self) -> Name:
        """Position of the focused input, shared with the output it spends."""
        return self.focus.position


def transaction_valid(tx: Transaction) -> bool:
    """Require every position to occur at most once across both sides.

    This also rules out creating and spending an output in the same
    transaction. Checking a validator requires the earlier output's datum.
    """
    endpoints = tx.inputs + tx.outputs
    return len({item.position for item in endpoints}) == len(endpoints)


def _point(tx: Transaction, index: int) -> Context:
    """Move one input first, preserving the order of all its siblings."""
    ins = tx.inputs
    return Context((ins[index],) + ins[:index] + ins[index + 1:], tx.outputs)


def tx_point(tx: Transaction, p: Name) -> Context:
    """Focus the unique input at p, ignoring names in the redeemer.

    Raise ValidationError if the position is absent or ambiguous.
    """
    matches = [k for k, i in enumerate(tx.inputs) if i.position == p]
    if len(matches) != 1:
        raise ValidationError("expected one input at the given position")
    return _point(tx, matches[0])


def contexts_of_tx(tx: Transaction) -> tuple[Context, ...]:
    """Return one spending context per input, in input order."""
    return tuple(_point(tx, k) for k in range(len(tx.inputs)))


# Each operation pairs newest-first transactions with the names used in
# the corresponding rows. The two tuples are concatenated in the same order.
_Rows: TypeAlias = tuple[Transaction, ...]
_Uses: TypeAlias = tuple[frozenset[Name], ...]
_Batch: TypeAlias = tuple[_Rows, _Uses]
_Links: TypeAlias = dict[Name, tuple[int, int]]  # position -> (issue row, spend row)
_Checked: TypeAlias = tuple[tuple[Name, ...], _Rows, _Links]


def _raw_rows(history: Iterable[Transaction], *, newest_first: bool = False) -> _Batch:
    """Validate all payloads before running any user rule. Store newest first."""
    label = "newest-first transactions" if newest_first else "transactions"
    rows = _records(history, Transaction, label)
    rows = rows if newest_first else rows[::-1]
    return rows, tuple(map(support, rows))


def _check_lifetimes(uses: _Uses, links: _Links) -> None:
    """Keep references to a private position between issue and spend inclusive.

    A cut on either side of that interval leaves the complete link in one
    fragment. No payload in the other fragment may still need its identity.
    Taking support per transaction includes the endpoints themselves and
    respects any shadowing inside the payloads.
    """
    for n, names in enumerate(reversed(uses), 1):
        for p in names:
            if (span := links.get(p)) is not None and not span[0] <= n <= span[1]:
                raise ValidationError(
                    f"transaction {n} refers to a position outside its lifetime "
                    f"(issued in {span[0]}, spent in {span[1]})"
                )


def _check_spend(out: Output, tx: Transaction, number: int, index: int,
                 context_checked: bool) -> bool:
    """Validate one spend and report whether a later table can reuse the context check."""
    rule = out.validator
    where = f"transaction {number}, input {index + 1} "
    if context_checked and type(rule) is ValFin and not rule.exception_patterns:
        # Focus only reorders a row already checked. With no exceptions
        # the answer is fixed, so only this datum still needs an orbit key.
        accepted = _decision(rule._constant, out.datum, where=where)
    else:
        # Keep predicate exceptions as direct causes. Overrides still
        # need the same strict Boolean check.
        plain_val = isinstance(rule, Val) and type(rule).validate is Val.validate
        predicate = rule.predicate if plain_val else rule.validate
        accepted = _decision(predicate, out.datum, _point(tx, index), where=where)
    if not accepted:
        raise ValidationError(f"{where}rejected")
    return type(rule) is ValFin  # Recheck after any call to user code.


def _scan(rows: _Rows, uses: _Uses | None = None, *,
          require_closed: bool = False) -> _Links:
    """Check a newest-first list in time order and return its internal links.

    Each position may have just an output, just an input, or an output
    followed by an input. Only the last case contributes a private link.
    """
    # Remember even the spent outputs and still-pending inputs. Forgetting
    # either could let a later transaction reuse the same position.
    seen_inputs: set[Name] = set()
    outputs: dict[Name, tuple[int, Output]] = {}
    links: _Links = {}
    for number, tx in enumerate(reversed(rows), 1):
        if not transaction_valid(tx):
            raise ValidationError(f"transaction {number} repeats a position")
        context_checked = False
        for k, item in enumerate(tx.inputs):
            p = item.position
            if p in seen_inputs:
                raise ValidationError(f"transaction {number} repeats an input position")
            seen_inputs.add(p)
            if (source := outputs.get(p)) is not None:
                issued, out = source
                links[p] = issued, number
                if type(out.validator) is not ValTriv:
                    context_checked = _check_spend(out, tx, number, k, context_checked)
        for out in tx.outputs:
            if isinstance(out.validator, Val):
                # A mutable capture may have acquired a name since
                # construction, even on an output still awaiting a spend.
                out.validator._check_support()
            if out.position in outputs:
                raise ValidationError(f"transaction {number} repeats an output position")
            if out.position in seen_inputs:
                raise ValidationError(f"transaction {number} produces an output after its input")
            outputs[out.position] = number, out
    if require_closed and len(links) != len(seen_inputs):
        raise ValidationError("unresolved blockchain input")
    # Only unique, correctly ordered endpoints define a lifetime. Delaying
    # this check also lets it catch an early reference to a future link.
    # In two rows every link spans the whole history. A standalone
    # validator check still needs to verify the payloads in that case.
    if links and (uses is None or len(rows) > 2):
        _check_lifetimes(uses or tuple(map(support, rows)), links)
    return links


def _bound_rows(names: tuple[Name, ...], rows: _Rows) -> _Batch:
    """Check the declared scope and prepare the same batch as _raw_rows.

    Ignore vacuous binders but catch a local used only in a payload.
    Computing support per transaction lets the lifetime check reuse it
    without traversing the data again. Never cache it across operations.
    """
    uses = tuple(map(support, rows))
    bound = set(names).intersection(chain.from_iterable(uses))
    produced = {out.position for tx in rows for out in tx.outputs}
    if bound != produced.intersection(i.position for tx in rows for i in tx.inputs):
        raise ValidationError("the local names must bind exactly the matched positions")
    return rows, uses


def _opened(chunk: Chunk) -> _Batch:
    """Open a chunk independently and check its private links before checking spends."""
    if not isinstance(chunk, Chunk):
        raise TypeError("expected a Chunk")
    return _bound_rows(*chunk.transactions.open())


def _pending(rows: _Rows, links: _Links) -> tuple[Input, ...]:
    return tuple(i for tx in rows for i in tx.inputs if i.position not in links)


def _unspent(rows: _Rows, links: _Links) -> tuple[Output, ...]:
    return tuple(o for tx in rows for o in tx.outputs if o.position not in links)


def _cut_index(n: int, length: int) -> int:
    """Convert an oldest-first count to a slice index in newest-first storage."""
    if type(n) is not int:
        raise TypeError("the number of transactions must be an integer")
    if not 0 <= n <= length:
        raise IndexError("cut outside the chunk")
    return length - n


def _crossing(names: tuple[Name, ...], links: _Links, n: int) -> Iterable[Name]:
    """Keep links issued by n but spent later, plus any unused declarations."""
    return (p for p in names if p not in links or links[p][0] <= n < links[p][1])


def _fragment(rows: _Rows, links: _Links, *, offset: int = 0) -> Chunk:
    """Rebind links wholly inside these rows, numbered from offset + 1.

    The slice keeps each spending context intact. The checked links are
    in spending order, so filtering them also preserves declaration order.
    """
    end = offset + len(rows)
    internal = (p for p, (issued, spent) in links.items() if offset < issued and spent <= end)
    return Chunk(Nom(internal, rows))


@dataclass(frozen=True, slots=True)
class Chunk:
    """A history with private links and possibly unresolved inputs.

    Use from_transactions, singleton or empty to obtain a checked chunk.
    The bare Chunk(Nom(...)) constructor also accepts malformed histories
    for experiments with is_chunk. Its transaction tuple runs newest first.

    Equality compares the entire history up to renaming private links.
    Use same_boundary to compare just the ordered boundary, the pending
    inputs and unspent outputs that can still link to other transactions.
    """

    transactions: Nom[tuple[Transaction, ...]]

    def __post_init__(self) -> None:
        scope = self.transactions
        if not isinstance(scope, Nom) or not isinstance(rows := scope._body, (tuple, list)):
            raise TypeError("expected Nom(names, sequence). Try Chunk.from_transactions(sequence)")
        # A plain tuple already is the checked snapshot. Convert other sequences under the scope.
        if _records(rows, Transaction, "transactions") is not rows:
            object.__setattr__(self, "transactions", scope.map(tuple))

    def __len__(self) -> int:
        return len(self.transactions._body)

    @classmethod
    def empty(cls) -> Chunk:
        """Return the identity for composition, with no transactions."""
        return cls(Nom.pure(()))

    @classmethod
    def singleton(cls, tx: Transaction) -> Chunk:
        """Check one transaction. All of its inputs are initially pending."""
        return cls.from_transactions((tx,))

    @classmethod
    def from_transactions(cls, history: Iterable[Transaction]) -> Chunk:
        """Check a single history from oldest to newest, then hide its links.

        Every occurrence of a given position refers to the same name
        throughout this batch. A repeated input or output raises
        ValidationError even when an earlier spend has already succeeded.
        A datum or redeemer may refer to a matched position only from its
        issue through its spend, inclusive. This permits safe cuts at every
        transaction boundary. A name bound inside a payload has its own
        scope and does not count as a reference.
        """
        return cls._from_rows(*_raw_rows(history))

    @classmethod
    def _from_rows(cls, rows: _Rows, uses: _Uses, *, require_closed: bool = False) -> Chunk:
        """Check the newest-first history and make every matched position private."""
        return cls(Nom(_scan(rows, uses, require_closed=require_closed), rows))

    def _open_checked(self, *, require_closed: bool = False) -> _Checked:
        """Return the declarations, opened rows and actual links (excluding unused locals)."""
        names, rows = self.transactions.open()
        return names, rows, _scan(*_bound_rows(names, rows), require_closed=require_closed)

    def _extend(self, later: _Batch, *, require_closed: bool = False) -> Chunk:
        """Combine two independently prepared batches and validate the result once."""
        old, old_uses = _opened(self)
        new, new_uses = later
        return self._from_rows(new + old, new_uses + old_uses, require_closed=require_closed)

    def then(self, newer: Chunk) -> Chunk:
        """Append newer, validate the combined history and bind new links.

        Each side opens independently. Reusing the original name of an
        already private position introduces a separate public name. Only
        public endpoints can connect the two fragments.

        A link formed across the join has the same lifetime rule as in
        from_transactions. A later datum referring to the old name cannot
        see a link that an earlier composition has already made private.
        """
        return self._extend(_opened(newer))

    def append(self, tx: Transaction) -> Chunk:
        """Extend by one later transaction, allowing inputs to remain pending."""
        return self.extend((tx,))

    def extend(self, history: Iterable[Transaction]) -> Chunk:
        """Add one chronological batch, validating the combined history once.

        New rows share a single scope until the batch is complete. Repeated
        endpoints within the batch are errors, just as in from_transactions.
        Lifetime checks include links across the join. Positions already
        private in this chunk keep their separate identities.
        """
        return self._extend(_raw_rows(history))

    @property
    def boundary(self) -> Nom[tuple[tuple[Input, ...], tuple[Output, ...]]]:
        """Return (pending inputs, unspent outputs) under one shared scope.

        A public endpoint can carry a datum or redeemer referring to a
        private link. Use boundary.open() to inspect both sides together
        when releasing such an endpoint would raise CaptureError.
        """
        names, rows, links = self._open_checked()
        return Nom(names, (_pending(rows, links), _unspent(rows, links)))

    @property
    def utxis(self) -> tuple[Input, ...]:
        """Return pending inputs newest first.

        If a redeemer mentions a private name, use boundary to avoid CaptureError.
        Use input_positions(self) when only the positions are needed.
        """
        names, rows, links = self._open_checked()
        return Nom(names, _pending(rows, links)).release()

    @property
    def utxos(self) -> tuple[Output, ...]:
        """Return unspent outputs newest first.

        If a datum mentions a private name, use boundary to avoid CaptureError.
        Use output_positions(self) when only the positions are needed.
        """
        names, rows, links = self._open_checked()
        return Nom(names, _unspent(rows, links)).release()

    @property
    def utxcs(self) -> Nom[tuple[Context, ...]]:
        """Focus each pending input while keeping matched siblings private.

        These contexts let an earlier fragment choose a suitable validator
        for each position it will fund.
        """
        names, rows, links = self._open_checked()
        return Nom(names, tuple(_point(tx, k) for tx in rows
                                for k, i in enumerate(tx.inputs)
                                if i.position not in links))

    def split_at(self, n: int) -> Nom[tuple[Chunk, Chunk]]:
        """Return (older, newer) with the oldest n transactions in older.

        Open the pair once to share the fresh positions exposed by the cut.
        For example, after "_, (older, newer) = history.split_at(n).open()",
        older.then(newer) reconstructs history up to private renaming.

        Supply an integer count, excluding booleans. Raise IndexError for a
        cut outside the history. Lifetime checks ensure that every cut of
        a valid history preserves all payload references.
        """
        cut = _cut_index(n, len(self))
        names, rows, links = self._open_checked()
        parts = _fragment(rows[cut:], links), _fragment(rows[:cut], links, offset=n)
        return Nom(_crossing(names, links, n), parts)

    def uncons(self) -> Nom[tuple[Transaction, Chunk]] | None:
        """Return (newest transaction, older chunk), or None if empty.

        Use this shared scope when recombining. Opening chunk_head and
        chunk_tail separately gives a crossing link two different names.
        """
        if not self:
            return None
        names, rows, links = self._open_checked()
        return Nom(_crossing(names, links, len(rows) - 1), (rows[0], _fragment(rows[1:], links)))


def _attempt(check: Callable[..., _T], *args, error=ValidationError, **kwargs) -> _T | None:
    """Turn only the expected failure into None. Propagate programming errors."""
    try:
        return check(*args, **kwargs)
    except error:
        return None


def chunk_binding_ok(chunk: Chunk) -> bool:
    """Check the declared private links independently of validators."""
    return _attempt(_opened, chunk) is not None


def chunk_validators_ok(chunk: Chunk) -> bool:
    """Check order, position uniqueness, validators and lifetimes, ignoring binding."""
    return _attempt(lambda: _scan(chunk.transactions.open()[1])) is not None


def is_chunk(chunk: Chunk | None) -> bool:
    """Check both bindings and spends. None represents a failed construction.

    Pass chain.chunk to inspect the fragment inside a Blockchain. Payloads
    must support nominal traversal. Unsupported Python objects can raise
    TypeError even when checking a hand-built history.
    """
    return isinstance(chunk, Chunk) and _attempt(chunk._open_checked) is not None


def is_blockchain(chunk: Chunk | Blockchain | None) -> bool:
    """Check a chunk or wrapped chain, requiring every input to be funded.

    The wrapper records a successful construction. Its payloads may be
    shared with the caller, so recheck them on each request.
    """
    chunk = chunk.chunk if isinstance(chunk, Blockchain) else chunk
    return isinstance(chunk, Chunk) and _attempt(chunk._open_checked, require_closed=True) is not None


@dataclass(frozen=True, slots=True)
class Blockchain:
    """A checked chunk with no dangling inputs, including after extension."""

    chunk: Chunk

    def __post_init__(self) -> None:
        if not isinstance(self.chunk, Chunk):
            raise ValidationError("expected a chunk")
        # Construction is also used when a larger value is rebuilt. Opening
        # here would reconstruct (and revalidate) each Blockchain nested
        # in a payload, recursively. The checks need no new representative:
        # validators must be invariant under consistent renaming.
        scope = self.chunk.transactions
        _scan(*_bound_rows(scope._names, scope._body), require_closed=True)

    def _extend(self, later: _Batch) -> Blockchain:
        # The combined scan also enforces closure. Running __post_init__ on
        # this freshly checked result would call every validator twice.
        result = object.__new__(Blockchain)
        object.__setattr__(result, "chunk", self.chunk._extend(later, require_closed=True))
        return result

    def append(self, tx: Transaction) -> Blockchain:
        """Extend the chain, raising ValidationError for any unfunded input."""
        return self.extend((tx,))

    def extend(self, history: Iterable[Transaction]) -> Blockchain:
        """Add a chronological batch as in Chunk.extend, requiring full funding."""
        return self._extend(_raw_rows(history))

    def then(self, newer: Chunk) -> Blockchain:
        """Append a whole fragment, requiring every pending input to match."""
        return self._extend(_opened(newer))


def _positions(value: object, endpoint: type[Input] | type[Output]) -> tuple[Name, ...]:
    """Collect endpoint fields only. Scope filtering happens before names escape."""
    path: set[int] = set()
    hidden: set[Name] = set()
    result = []

    def walk(nodes):
        # Visit a whole sequence in one frame. A list of endpoints needs
        # no extra frames, regardless of its length.
        for node in nodes:
            match node:
                case Input() | Output():
                    # Endpoints inside a datum or redeemer are just payloads.
                    if isinstance(node, endpoint) and node.position not in hidden:
                        result.append(node.position)
                    continue
                case list() | tuple():
                    _enter(path, key := id(node))
                    yield (node,)
                    path.remove(key)
                    continue
                case Nom():
                    _enter(path, key := id(node))
                    # An enclosing scope may already hide this position.
                    added = set(node._names) - hidden
                    hidden.update(added)
                    # Visit the body as one child, even when it is a list.
                    yield ((node._body,),)
                    hidden.difference_update(added)
                    path.remove(key)
                    continue
                case Transaction():
                    rows, private = (node,), hidden
                case Chunk() | Blockchain():
                    closed = isinstance(node, Blockchain)
                    chunk = node.chunk if closed else node
                    # Freshen enclosing locals before calling a user's validator.
                    names, chunk = Nom(hidden, chunk).open() if hidden else ((), chunk)
                    _, rows, links = chunk._open_checked(require_closed=closed)
                    private = set(names).union(links) if names else links
                case _:
                    raise TypeError("expected an endpoint, transaction, history, scope, list or tuple")

            for row in rows:
                for item in (row.inputs if endpoint is Input else row.outputs):
                    if item.position not in private:
                        result.append(item.position)

    _run(walk, (value,))
    return tuple(result)


def input_positions(value: object) -> tuple[Name, ...]:
    """Return visible input positions in order, retaining any duplicates.

    Accept Input, Output, Transaction, Context, Chunk, Blockchain, and
    combinations in Nom scopes, tuples and lists. Payloads never count as
    endpoints. Chunks expose pending inputs, newest transaction first.
    Even a redeemer referring to a private link leaves its public input
    position accessible here.
    """
    return _positions(value, Input)


def output_positions(value: object) -> tuple[Name, ...]:
    """Return visible output positions, following input_positions conventions.

    Chunks expose unspent outputs, newest transaction first. This projection
    works even when a private name in a datum prevents releasing chunk.utxos.
    """
    return _positions(value, Output)


def same_boundary(left: Chunk, right: Chunk) -> bool:
    """Compare the ordered pending inputs and unspent outputs up to renaming.

    Unlike the list comparison in Haskell's equivChunk, this checks the
    length of each sequence as well as the entries at matching positions.
    This comparison ignores which transaction contains each pending input.
    An earlier validator can distinguish two equal boundaries by inspecting
    the outputs of the transaction that spends its output. Compare utxcs to
    see those focused contexts, or use == to compare the entire history.
    """
    return alpha_eq(left.boundary, right.boundary)


# Adapters for the original newest-first order and Maybe convention.
def singleton_chunk(tx: Transaction) -> Chunk | None:
    """Build a one-transaction chunk, returning None for repeated positions."""
    return tx_list_to_chunk((tx,))


def tx_list_to_chunk(newest_first: Iterable[Transaction]) -> Chunk | None:
    """Check newest-first transactions, returning None on validation failure."""
    return _attempt(_from_newest, newest_first)


def _from_newest(rows: Iterable[Transaction]) -> Chunk:
    return Chunk._from_rows(*_raw_rows(rows, newest_first=True))


def nom_tx_list_to_nom_chunk(txs: Nom[tuple[Transaction, ...]]) -> Nom[Chunk] | None:
    """Preserve the outer scope when it hides any still-unmatched positions."""
    return _attempt(txs.map, _from_newest)


def nom_tx_list_to_chunk(txs: Nom[tuple[Transaction, ...]]) -> Chunk | None:
    """Return None for invalid rows or if an outer local name would escape."""
    scoped = nom_tx_list_to_nom_chunk(txs)
    return None if scoped is None else _attempt(scoped.release, error=CaptureError)


def append_tx_chunk(tx: Transaction, chunk: Chunk | None) -> Chunk | None:
    """Try chunk.append(tx), propagating None from an earlier failed step.

    This combines appendTxChunk and appendTxMaybeChunk. An empty chunk
    is a successful starting point even though its length is zero.
    """
    return None if chunk is None else _attempt(chunk.append, tx)


def concat_chunk(newer: Chunk, older: Chunk) -> Chunk | None:
    """Try older.then(newer), returning None on validation failure.

    An empty chunk is a successful result. Test for None explicitly.
    """
    return _attempt(older.then, newer)


def reverse_txs_of(chunk: Chunk) -> Chunk | None:
    """Reverse a valid history exactly when it has no matched positions."""
    if not isinstance(chunk, Chunk) or (checked := _attempt(chunk._open_checked)) is None:
        return None
    _, rows, links = checked
    # Every actual link would run backwards. Unused locals impose no order.
    return None if links else Chunk(Nom.pure(rows[::-1]))


def chunk_head(chunk: Chunk) -> Nom[Transaction] | None:
    """Return the newest transaction under its scope, or None if empty."""
    if not chunk:
        return None
    names, rows, _ = chunk._open_checked()
    return Nom(names, rows[0])


def chunk_tail(chunk: Chunk) -> Nom[Chunk] | None:
    """Remove the newest transaction, scoping exposed links. Empty gives None."""
    return chunk_take_end(len(chunk) - 1, chunk) if chunk else None


def chunk_take_end(n: int, chunk: Chunk) -> Nom[Chunk]:
    """Take the oldest n transactions, using the same counts as Chunk.split_at.

    Keep newly exposed links private even if the rest of the history is
    discarded.
    """
    cut = _cut_index(n, len(chunk))
    names, rows, links = chunk._open_checked()
    # Names exposed by removing newer transactions remain bound by the outer Nom.
    return Nom(names, _fragment(rows[cut:], links))


def is_prefix_chunk(earlier: Nom[Chunk], whole: Chunk) -> bool:
    """Compare the scoped prefix, keeping every public name fixed."""
    # Counting transactions does not depend on any hidden position.
    n = len(earlier._body)
    return n <= len(whole) and earlier == chunk_take_end(n, whole)


def sub_tx_list_of(chunk: Chunk) -> Nom[tuple[tuple[Transaction, ...], ...]]:
    """Materialise all 2**len(chunk) newest-first subsequences in one scope.

    Each row can be included or omitted independently. The result includes
    both the empty tuple and the complete history. Use small chunks here.
    """
    names, rows, _ = chunk._open_checked()
    result: tuple[tuple[Transaction, ...], ...] = ((),)
    for tx in rows:
        result += tuple(part + (tx,) for part in result)
    return Nom(names, result)


def chunk_to_hd_hd_tl(chunk: Chunk) -> Nom[tuple[Transaction, Transaction, Chunk]] | None:
    """Return (newest, previous, rest) in one scope or None for fewer than two.

    Keeping both transactions together preserves any link between them
    when testing whether the previous transaction can be removed.
    """
    if len(chunk) < 2:
        return None
    names, rows, links = chunk._open_checked()
    return Nom(names, (rows[0], rows[1], _fragment(rows[2:], links)))
