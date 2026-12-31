"""Check which transaction histories can be joined and which payments fail.

Hypothesis port of Language.Nominal.Properties.Examples.IdealisedEUTxOSpec.

Run with python -m nominal_sets.properties eutxo.
Import valid_transactions, chunks, blockchains or payload_histories to reuse
the strategies with @given. Tests from the Haskell suite give the original
QuickCheck names. Other laws check references in payloads, visible positions,
focused spending contexts, validator failures and incremental construction.
The Counterexamples group uses find to search for witnesses to false
claims. An unsuccessful search fails the corresponding test.

https://github.com/bellissimogiorno/nominal/blob/master/src/Language/Nominal/Properties/Examples/IdealisedEUTxOSpec.hs

For the mathematical conditions on chunks see Murdoch J. Gabbay,
Algebras of UTxO blockchains, Definition 3.4.1.
https://doi.org/10.1017/S0960129521000438

Find test commands and coverage in ../../../docs/PROPERTIES.md
https://github.com/bellissimogiorno/nominal-sets/blob/main/docs/PROPERTIES.md

Check a spend in ../../../docs/EUTXO.md
https://github.com/bellissimogiorno/nominal-sets/blob/main/docs/EUTXO.md
"""
from __future__ import annotations

if __name__ == "__main__":
    if __package__:
        from .__main__ import run_file
    else:
        from pathlib import Path
        from runpy import run_path
        run_file = run_path(str(Path(__file__).resolve().with_name("__main__.py")))["run_file"]
    raise SystemExit(run_file(__file__, __doc__))

import unittest

from hypothesis import HealthCheck, example, given, settings, strategies as st

from nominal_sets import Abs, Name, Nom, apart, closure, freshen, support, swap, unify
from nominal_sets.properties.strategies import witness
from nominal_sets import eutxo as e


# Strategies use integer data and redeemers, like TR and TD in the source.
# Every occurrence of a free position starts fresh. Linking explicitly reuses
# the same object, so shrinking values or list lengths preserves uniqueness.
def _check_validator(validator):
    # Even the empty transaction and empty chunk must reject an invalid
    # configuration. Waiting for an output would make this draw-dependent.
    if validator is not e.ValFin and validator is not e.ValTriv:
        raise ValueError("expected ValFin or ValTriv")


def _output(draw, validator, context=None):
    """Draw an unspent output or one guaranteed to satisfy a given context."""
    p = e.position() if context is None else context.position
    datum = draw(st.integers())
    if validator is e.ValTriv:
        return e.Output(p, datum, e.ValTriv())

    # Keep background rules small. A real spend may have many inputs, outputs
    # and nested validators. Insert its rule last, overriding any earlier match.
    rules = []
    for d, r, decision in draw(st.lists(
            st.tuples(st.integers(), st.integers(), st.booleans()), max_size=2)):
        sample = e.Context((e.Input(e.position(), r),))
        rules.append((d, sample, decision))
    if context is not None:
        rules.append((datum, context, True))
    return e.Output(p, datum, e.ValFin(rules, default=draw(st.booleans())))


@st.composite
def valid_transactions(draw, validator=e.ValFin):
    """Generate a locally valid transaction with up to three inputs and two outputs.

    Pass the class e.ValFin or e.ValTriv as validator. Every position is
    fresh, even when two datums or redeemers happen to agree.
    """
    _check_validator(validator)
    inputs = tuple(e.Input(e.position(), r)
                   for r in draw(st.lists(st.integers(), max_size=3)))
    outputs = tuple(_output(draw, validator) for _ in range(draw(st.integers(0, 2))))
    return e.Transaction(inputs, outputs)


def _history(draw, min_size, max_size, validator, *, fund_pending):
    """Construct links directly, optionally funding every remaining input at genesis."""
    _check_validator(validator)
    if type(min_size) is not int or type(max_size) is not int:
        raise TypeError("chunk size bounds must be integers")
    if not 0 <= min_size <= max_size:
        raise ValueError("expected 0 <= min_size <= max_size")
    rows, pending, links = [], [], []
    for _ in range(draw(st.integers(min_size, max_size))):
        tx = draw(valid_transactions(validator))
        outputs = list(tx.outputs)
        count = draw(st.integers(0, min(2, len(pending))))
        for _ in range(count):
            # Removing a context prevents another output funding it again.
            context = pending.pop(draw(st.integers(0, len(pending) - 1)))
            links.append(context.position)
            output = _output(draw, validator, context)
            outputs.insert(draw(st.integers(0, len(outputs))), output)
        rows.append(e.Transaction(tx.inputs, tuple(outputs)))
        # An input can only be funded by a strictly older transaction.
        for k, item in enumerate(tx.inputs):
            focused = (item,) + tx.inputs[:k] + tx.inputs[k + 1:]
            pending.append(e.Context(focused, tuple(outputs)))
    if fund_pending and pending:
        # Pending contexts already contain the complete spending rows. Use
        # them directly instead of validating and reopening the history.
        links.extend(ctx.position for ctx in pending)
        outputs = tuple(_output(draw, validator, ctx) for ctx in pending)
        rows.append(e.Transaction(outputs=outputs))
    # Use the raw constructor so test_chunk_valid can catch a bad generator.
    return e.Chunk(Nom(links, tuple(rows)))


@st.composite
def chunks(draw, *, min_size=0, max_size=15, validator=e.ValFin):
    """Build a scoped history without asking the implementation if it is valid.

    Both size bounds count transactions and are inclusive. Work backwards
    so each older output can be tailored to the complete spending context
    of a pending input. Any inputs left over at the end stay public.
    Rebuilding the links on every draw keeps smaller examples well formed
    when Hypothesis shrinks the history.
    """
    return _history(draw, min_size, max_size, validator, fund_pending=False)


@st.composite
def blockchains(draw, *, min_size=0):
    """Generate a blockchain with finite validators and no pending inputs.

    Draw between min_size and 15 transactions, then prepend one older
    transaction to fund all remaining inputs if needed.
    """
    return e.Blockchain(_history(draw, min_size, 15, e.ValFin, fund_pending=True))


@st.composite
def payload_histories(draw, *, outside=None):
    """Draw three to six raw transactions in chronological order.

    Generate one to three links. Each occurs in at least one payload between
    its issue and spend. A separate public name of sort "payload" has the
    same display hint as the links.
    With outside="before" or "after", an extra reference in the first or
    last transaction deliberately lies outside a link's lifetime.
    """
    if outside not in (None, "before", "after"):
        raise ValueError("outside must be None, 'before' or 'after'")
    size = draw(st.integers(3, 6))
    inputs = [[] for _ in range(size)]
    outputs = [[] for _ in range(size)]
    references = [[] for _ in range(size)]
    tag = Name("p", sort="payload")
    links = [e.position("p") for _ in range(draw(st.integers(1, 3)))]

    # Reserve an end transaction for an invalid reference when requested.
    # Drawing each index within the previous bounds preserves the intended
    # ordering even when Hypothesis shrinks the history to three rows.
    first = 1 if outside == "before" else 0
    last = size - 2 if outside == "after" else size - 1
    for p in links:
        start = draw(st.integers(first, last - 1))
        end = draw(st.integers(start + 1, last))
        outputs[start].append(e.Output(p, p))
        inputs[end].append(e.Input(p, p))
        references[draw(st.integers(start, end))].append(p)

    # This locally bound occurrence never refers to the transaction link,
    # even in a row that precedes its producer.
    references[0].append(Nom((links[0],), links[0]))
    if outside is not None:
        references[0 if outside == "before" else -1].append(links[0])

    for i, refs in enumerate(references):
        payload = (tag, tuple(refs))
        if draw(st.booleans()):
            inputs[i].append(e.Input(e.position(), payload))
        else:
            outputs[i].append(e.Output(e.position(), payload))
    return tuple(e.Transaction(tuple(ins), tuple(outs)) for ins, outs in zip(inputs, outputs))


def _freshen(value):
    """Give all public positions new identities without breaking sharing."""
    return freshen(value).open()[1]


def _observe(chunk, observer):
    """Ask whether the observer can follow the chunk and whether it can precede it."""
    # A successful composition can itself be empty and therefore falsy.
    return (e.concat_chunk(observer, chunk) is not None,
            e.concat_chunk(chunk, observer) is not None)


def _issue_and_spend():
    """A closed history where removing the producer leaves an unfunded input."""
    p = e.position()
    issue = e.Transaction(outputs=(e.Output(p, 0),))
    spend = e.Transaction(inputs=(e.Input(p, 0),))
    return e.Chunk.from_transactions((issue, spend))


def _two_issuances():
    """A closed history whose newest transaction is independent of its neighbour."""
    return e.Chunk.from_transactions(
        e.Transaction(outputs=(e.Output(e.position(), 0, e.ValFin()),)) for _ in range(2)
    )


# Drawing a Blockchain includes validating the entire funded history, with
# finite validator tables for each spend. Keep the full size range and all
# examples on slower runners. Only these laws pay that cost during generation.
_chain_settings = settings(deadline=None, suppress_health_check=[HealthCheck.too_slow])


class GeneratedValues(unittest.TestCase):
    """Check generated histories and compare them with fresh reconstructions."""

    @given(valid_transactions())
    def test_transaction_valid(self, tx):
        """prop_arbitraryTxIsValid"""
        self.assertTrue(e.transaction_valid(tx))

    @given(chunks())
    def test_chunk_valid(self, chunk):
        """prop_arbitraryChunkIsValid"""
        self.assertTrue(e.is_chunk(chunk))

    @given(chunks())
    def test_chunk_reconstruction(self, chunk):
        """prop_arbitraryChunkIsValid'"""
        _, rows = chunk.transactions.open()
        self.assertEqual(e.tx_list_to_chunk(rows), chunk)

    @given(chunks())
    def test_chunk_equality(self, chunk):
        """prop_arbitraryChunkEqCheck"""
        self.assertEqual(chunk, chunk)
        self.assertEqual(chunk, e.Chunk(Nom(*chunk.transactions.open())))

    @given(chunks(validator=e.ValFin))
    def test_reflexivity_finite(self, chunk):
        """prop_chunkrefl atValFin"""
        self.assertTrue(chunk == chunk)
        self.assertEqual(chunk, e.Chunk(chunk.transactions.map(tuple)))

    @given(chunks(validator=e.ValTriv))
    def test_reflexivity_trivial(self, chunk):
        """prop_chunkrefl atValTriv"""
        self.assertTrue(chunk == chunk)
        self.assertEqual(chunk, e.Chunk(chunk.transactions.map(tuple)))

    @_chain_settings
    @given(blockchains())
    def test_blockchain_valid(self, chain):
        """prop_arbitraryBlockchainIsValid"""
        self.assertTrue(e.is_blockchain(chain.chunk))

    @_chain_settings
    @given(blockchains())
    def test_blockchain_round_trip(self, chain):
        """prop_blockchainToChunkAndBack"""
        rebuilt = e.Blockchain(e.Chunk(Nom(*chain.chunk.transactions.open())))
        self.assertIsNotNone(unify(rebuilt, chain))
        self.assertEqual(rebuilt, chain)

    @_chain_settings
    @given(blockchains())
    def test_no_dangling_inputs(self, chain):
        """prop_blockchainHasNoUTxIs"""
        self.assertEqual(chain.chunk.utxis, ())


class ScopeAndComposition(unittest.TestCase):
    """Test how private names behave when cutting and joining histories."""

    @given(chunks())
    def test_empty_prefix(self, chunk):
        """prop_emptyIsPrefix"""
        self.assertTrue(e.is_prefix_chunk(Nom.pure(e.Chunk.empty()), chunk))

    @given(chunks(min_size=1))
    def test_tail_valid(self, chunk):
        """prop_chunkTail_is_chunk"""
        tail = e.chunk_tail(chunk)
        self.assertIsNotNone(tail)
        self.assertTrue(tail.map(e.is_chunk).release())

    @given(chunks(min_size=1))
    def test_tail_prefix(self, chunk):
        """prop_chunkTail_is_prefix"""
        self.assertTrue(e.is_prefix_chunk(e.chunk_tail(chunk), chunk))

    # Time spent waiting for the runner says nothing about shared names.
    @settings(deadline=None)
    @given(chunks(min_size=1))
    def test_shared_scope_recombines(self, chunk):
        """prop_chunkHdTl_recombine"""
        pair = chunk.uncons()
        self.assertIsNotNone(pair)
        # Rejoin inside the scope. Only then are the exposed links private
        # to the rebuilt chunk, so the surrounding scope can be released.
        rebuilt = pair.map(lambda parts: e.append_tx_chunk(*parts)).release()
        self.assertEqual(rebuilt, chunk)

    @settings(deadline=None)
    @given(chunks(max_size=7))
    @example(_issue_and_spend())
    def test_subsequences(self, chunk):
        """prop_subchunksValid"""
        # Bit zero selects the newest row. Compare all selections in one
        # scope to check sharing even across different subsequences.
        names, rows = chunk.transactions.open()
        expected = tuple(
            tuple(tx for i, tx in enumerate(rows) if mask & (1 << i))
            for mask in range(1 << len(rows))
        )
        selections = e.sub_tx_list_of(chunk)
        self.assertEqual(selections, Nom(names, expected))
        for selected in selections.open()[1]:
            self.assertIsNotNone(e.tx_list_to_chunk(selected))

    @given(valid_transactions(), valid_transactions(), st.booleans())
    def test_apart_transactions(self, left, other, reuse):
        """prop_apart_is_valid_tx"""
        # Reusing the first value forces freshening to remove real overlap.
        right = _freshen(left if reuse else other)
        self.assertTrue(apart(left, right))
        self.assertIsNotNone(e.tx_list_to_chunk((left, right)))

    @given(chunks(), chunks(), st.booleans())
    def test_apart_chunks(self, left, other, reuse):
        """prop_apart_is_valid_ch"""
        right = _freshen(left if reuse else other)
        self.assertTrue(apart(left, right))
        self.assertIsNotNone(e.concat_chunk(left, right))

    # This checks both orders with two different observing histories.
    # Scheduling delays on a shared machine should not decide the law.
    @settings(deadline=None)
    @given(chunks(max_size=7), chunks(max_size=7), chunks(max_size=7), st.data())
    def test_apart_commute_observationally(self, left, other, observer, data):
        """prop_chunk_apart_commutes"""
        right = _freshen(other)
        self.assertTrue(apart(left, right))
        ab, ba = e.concat_chunk(left, right), e.concat_chunk(right, left)
        self.assertIsNotNone(ab)
        self.assertIsNotNone(ba)
        # The two histories can differ in order. The law asks whether an
        # observer can distinguish them by success or failure of composition.
        self.assertEqual(_observe(ab, observer), _observe(ba, observer))

        # Independent Python names would make every third chunk disjoint.
        # Also align an observer endpoint to exercise failures and spends.
        ports = e.input_positions((left, right)) + e.output_positions((left, right))
        if ports:
            p = data.draw(st.sampled_from(ports))
            observer_ports = e.input_positions(observer) + e.output_positions(observer)
            if observer_ports:
                q = data.draw(st.sampled_from(observer_ports))
                observer = swap(observer, q, p)
            else:
                observer = e.Chunk.singleton(e.Transaction((e.Input(p, 0),)))
            self.assertEqual(_observe(ab, observer), _observe(ba, observer))

    @_chain_settings
    @given(st.one_of(chunks(min_size=2), blockchains(min_size=2).map(lambda b: b.chunk)))
    @example(_issue_and_spend())
    @example(_two_issuances())
    def test_validity_fresh(self, chunk):
        """prop_validity_fresh"""
        # Both heads must open together so a shared position stays visible.
        # When both histories are closed, removing the previous transaction
        # cannot have deprived the newest one of a funding output.
        _, (latest, previous, rest) = e.chunk_to_hd_hd_tl(chunk).open()
        shortened = e.append_tx_chunk(latest, rest)
        self.assertIsNotNone(shortened)
        if e.is_blockchain(chunk) and e.is_blockchain(shortened):
            self.assertTrue(apart(latest, previous))


class PayloadScopes(unittest.TestCase):
    """Check how references to positions in data affect grouping and cuts."""

    @given(payload_histories(), st.data())
    def test_regrouping_with_live_references(self, rows, data):
        """Both groupings must agree with one batch of the same rows."""
        first = data.draw(st.integers(1, len(rows) - 2))
        second = data.draw(st.integers(first + 1, len(rows) - 1))

        checked = e.Chunk.from_transactions
        whole = checked(rows)
        a = checked(rows[:first])
        b = checked(rows[first:second])
        c = checked(rows[second:])
        ab, bc = a.then(b), b.then(c)
        self.assertEqual(ab, checked(rows[:second]))
        self.assertEqual(bc, checked(rows[first:]))
        self.assertEqual(ab.then(c), whole)
        self.assertEqual(a.then(bc), whole)

    # Revalidate every cut of the same generated history. On shared runners
    # a single example can exceed Hypothesis's default wall-clock deadline.
    @settings(deadline=None)
    @given(payload_histories())
    def test_split_preserves_live_references(self, rows):
        """Every cut preserves both the shared links and the public payload name."""
        whole = e.Chunk.from_transactions(rows)
        tags = {p for p in support(rows) if p.sort == "payload"}
        self.assertEqual(len(tags), 1)
        public = support(whole)
        self.assertTrue(tags <= public)
        for cut in range(len(rows) + 1):
            parts = whole.split_at(cut)
            # Count the spanning links independently from the raw endpoints.
            issued = {out.position for tx in rows[:cut] for out in tx.outputs}
            spent = {item.position for tx in rows[cut:] for item in tx.inputs}
            names, _ = parts.open()
            self.assertEqual(len(names), len(issued & spent))
            self.assertEqual(support(parts), public)
            self.assertEqual(parts.map(lambda pair: pair[0].then(pair[1])).release(), whole)

    @given(payload_histories(outside="before"), payload_histories(outside="after"))
    def test_outside_references_prevent_lossless_cuts(self, before, after):
        """Both raw batches and joins reject a reference that a cut would lose."""
        for rows, outside in ((before, before[0]), (after, after[-1])):
            with self.assertRaisesRegex(e.ValidationError, "lifetime"):
                e.Chunk.from_transactions(rows)

            # Split immediately after the offending link's issue. Its
            # endpoints stay public in both fragments until we join them.
            links = set(e.input_positions(rows)) & set(e.output_positions(rows))
            p, = links & support(outside)
            cut = next(i for i, tx in enumerate(rows, 1) if p in e.output_positions(tx))
            older = e.Chunk.from_transactions(rows[:cut])
            newer = e.Chunk.from_transactions(rows[cut:])
            with self.assertRaisesRegex(e.ValidationError, "lifetime"):
                older.then(newer)
            self.assertFalse(e.is_chunk(e.Chunk(Nom(links, rows[::-1]))))


def _witness(predicate, *, min_size=0):
    """Find and shrink a short history exhibiting the requested behaviour."""
    return witness(chunks(min_size=min_size, max_size=4), predicate)


def _unscoped_tail(chunk):
    """Open the correct tail but forget the scope of the exposed links."""
    _, tail = e.chunk_tail(chunk).open()
    return Nom.pure(tail)


def _raw_tail(chunk):
    """The erroneous warningNotChunkTail also loses links inside the tail."""
    _, rows = chunk.transactions.open()
    return e.Chunk(Nom.pure(rows[1:]))


def _underbind(chunk):
    """Discard all private binders, exposing any matched positions."""
    _, rows = chunk.transactions.open()
    return e.Chunk(Nom.pure(rows))


def _overbind(chunk):
    """Also hide every free position, including any unmatched endpoints."""
    private, rows = chunk.transactions.open()
    return e.Chunk(Nom(private + tuple(support(chunk)), rows))


def _links_to_head(chunk):
    """Count outputs in older rows spent by the newest transaction."""
    _, (head, *older) = chunk.transactions.open()
    produced = {o.position for tx in older for o in tx.outputs}
    return sum(i.position in produced for i in head.inputs)


class Counterexamples(unittest.TestCase):
    """Find concrete failures of plausible claims about binding and history."""

    def test_open_chunk_exists(self):
        """prop_notEveryChunkBlockchain"""
        ch = _witness(lambda c: not e.is_blockchain(c))
        self.assertTrue(e.is_chunk(ch))
        self.assertTrue(ch.utxis)

    def test_distinct_chunks_exist(self):
        """prop_chunkneq"""
        small = chunks(max_size=4)
        a, b = witness(st.tuples(small, small), lambda pair: pair[0] != pair[1])
        self.assertTrue(e.is_chunk(a) and e.is_chunk(b))
        self.assertNotEqual(a, b)

    def test_forgotten_scope_loses_prefix(self):
        """prop_chunkTail_is_prefix_gotcha"""
        ch = _witness(lambda c: not e.is_prefix_chunk(_unscoped_tail(c), c), min_size=1)
        self.assertTrue(e.is_prefix_chunk(e.chunk_tail(ch), ch))
        self.assertFalse(e.is_prefix_chunk(_unscoped_tail(ch), ch))

    def test_raw_tail_loses_internal_links(self):
        """prop_warningNotChunkTail_is_not_chunk"""
        ch = _witness(lambda c: not e.is_chunk(_raw_tail(c)), min_size=1)
        self.assertTrue(e.chunk_tail(ch).map(e.is_chunk).release())
        self.assertFalse(e.chunk_binding_ok(_raw_tail(ch)))

    def test_underbinding(self):
        """prop_underbinding"""
        ch = _witness(lambda c: not e.is_chunk(_underbind(c)))
        self.assertTrue(e.is_chunk(ch))
        self.assertFalse(e.chunk_binding_ok(_underbind(ch)))

    def test_overbinding(self):
        """prop_overbinding"""
        ch = _witness(lambda c: not e.is_chunk(_overbind(c)))
        self.assertTrue(e.is_chunk(ch))
        self.assertTrue(support(ch))
        self.assertFalse(e.chunk_binding_ok(_overbind(ch)))

    def test_separate_openings_lose_sharing(self):
        """prop_chunkHead_chunkTail_recombine"""
        ch = _witness(lambda c: _links_to_head(c) > 0, min_size=2)
        self.assertEqual(ch.uncons().map(lambda pair: e.append_tx_chunk(*pair)).release(), ch)
        _, head = e.chunk_head(ch).open()
        _, tail = e.chunk_tail(ch).open()
        separate = e.append_tx_chunk(head, tail)
        self.assertIsNotNone(separate)
        self.assertNotEqual(separate, ch)
        # Each severed link leaves a pending input and an unspent output.
        lost = _links_to_head(ch)
        self.assertEqual(len(separate.utxis), len(ch.utxis) + lost)
        self.assertEqual(len(separate.utxos), len(ch.utxos) + lost)

    def test_reversal_can_fail(self):
        """prop_reverseIsNotValid"""
        ch = _witness(lambda c: e.reverse_txs_of(c) is None)
        self.assertTrue(e.is_chunk(ch))
        self.assertIsNone(e.reverse_txs_of(ch))


class VisiblePositions(unittest.TestCase):
    """Project endpoints through the scopes used by raw and checked histories."""

    @given(st.lists(st.tuples(st.booleans(), st.integers(0, 3)), max_size=8),
           st.sets(st.integers(0, 3)), st.sets(st.integers(0, 3)))
    def test_nested_endpoints(self, entries, outer, inner):
        """Each branch hides its own locals and keeps the order of repeated endpoints."""
        names = [e.position() for _ in range(4)]
        # Nest an opposite endpoint in each payload to catch accidental traversal.
        branch = tuple(e.Input(names[k], e.Output(names[k])) if spend
                       else e.Output(names[k], e.Input(names[k])) for spend, k in entries)
        nested = Nom((names[k] for k in inner), branch[::-1])
        tree = [branch, Nom((names[k] for k in outer), (branch, nested))]
        for side, query in ((True, e.input_positions), (False, e.output_positions)):
            ids = [k for spend, k in entries if spend == side]
            exposed = [k for k in ids if k not in outer]
            order = ids + exposed + [k for k in reversed(exposed) if k not in inner]
            self.assertEqual(query(tree), tuple(names[k] for k in order))

    @given(payload_histories())
    def test_visible_boundary(self, rows):
        """Only endpoints without a partner remain visible, newest transaction first."""
        ins = tuple(i.position for tx in reversed(rows) for i in tx.inputs)
        outs = tuple(o.position for tx in reversed(rows) for o in tx.outputs)
        chunk = e.Chunk.from_transactions(rows)
        for history in (chunk, chunk.transactions):
            self.assertEqual(e.input_positions(history), tuple(p for p in ins if p not in outs))
            self.assertEqual(e.output_positions(history), tuple(p for p in outs if p not in ins))

    # Check every spending context even on a busy runner.
    @settings(deadline=None)
    @given(st.integers(1, 5), st.integers(0, 3), st.booleans())
    def test_spending_contexts(self, count, payments, finite):
        """Every rule sees its own focused input, all siblings in order and every output."""
        inputs = tuple(e.Input(e.position(), i) for i in range(count))
        outputs = tuple(e.Output(e.position(), inputs[i % count].position)
                        for i in range(payments))
        spend = e.Transaction(inputs, outputs)
        expected = []
        funding = []
        for focus in inputs:
            siblings = tuple(item for item in inputs if item != focus)
            ctx = e.Context((focus, *siblings), outputs)
            expected.append(ctx)
            self.assertEqual(e.tx_point(spend, focus.position), ctx)
            self.assertEqual(e.input_positions(ctx), tuple(i.position for i in ctx.inputs))
            self.assertEqual(e.output_positions(ctx), tuple(o.position for o in outputs))

            # Store the expected context in the datum. Opening the chain
            # must keep its positions shared with the actual spending context.
            rule = e.ValFin([(ctx, ctx, True)]) if finite else e.Val(lambda d, c: d == c)
            funding.append(e.Output(focus.position, ctx, rule))

        self.assertEqual(e.contexts_of_tx(spend), tuple(expected))
        issue = e.Transaction(outputs=funding)
        chain = e.Blockchain(e.Chunk.singleton(issue)).append(spend)
        self.assertEqual(e.input_positions(chain), ())
        self.assertEqual(e.output_positions(chain), tuple(o.position for o in outputs))

        # A single wrong datum on the last output must defeat the whole join.
        last = funding[-1]
        funding[-1] = e.Output(last.position, None, last.validator)
        with self.assertRaisesRegex(e.ValidationError, f"input {count} rejected"):
            e.Chunk.singleton(e.Transaction(outputs=funding)).append(spend)


def _spending_case(rule, datum, before, index):
    """Vary the transaction and input numbers independently of the output order."""
    p = e.position()
    others = [e.position() for _ in range(4)]
    outputs = [e.Output(p, datum, rule)] + [e.Output(q) for q in others]
    issue = e.Transaction(outputs=outputs)
    prefix = e.Chunk.from_transactions((e.Transaction(),) * before + (issue,))
    inputs = [e.Input(q) for q in others]
    inputs.insert(index, e.Input(p))
    return prefix, e.Transaction(inputs)


class ValidatorDecisions(unittest.TestCase):
    """Check predicates and overridden methods at the point where a link is spent."""

    @given(st.lists(st.booleans(), min_size=1, max_size=8))
    def test_validator_captures_must_be_closed(self, slots):
        """A validator is fixed. A referenced position must move with its datum."""
        p, other = e.position(), e.position()
        captured = Abs(p, [other if leak else p for leak in slots])
        predicate = closure(lambda keys, d, ctx: all(k == ctx.position for k in keys.instantiate(d)),
                            captured)
        if any(slots):
            with self.assertRaises(ValueError):
                e.Val(predicate)
        else:
            produce = e.Transaction(outputs=(e.Output(p, p, e.Val(predicate)),))
            spend = e.Transaction(inputs=(e.Input(p),))
            chunk = e.Chunk.from_transactions([produce, spend])
            self.assertTrue(e.is_blockchain(chunk))
            self.assertTrue(e.is_blockchain(swap(chunk, p, other)))

    @given(st.one_of(st.booleans(), st.integers(), st.text(max_size=8), st.none()),
           st.integers(0, 3), st.integers(0, 4))
    @example("False", 1, 1)
    @example(0, 0, 0)
    @example(1, 0, 1)
    def test_only_booleans_decide_a_spend(self, result, before, index):
        """False rejects the spend. A non-Boolean is an invalid decision, even if falsy."""
        class FromDatum(e.ValTriv):
            def validate(self, datum, context):
                return datum

        for rule in (e.Val(lambda datum, ctx: datum), FromDatum()):
            prefix, spend = _spending_case(rule, result, before, index)
            if result is True:
                self.assertTrue(e.is_blockchain(prefix.append(spend)))
                continue
            reason = "rejected" if result is False else "validator must return a bool"
            where = f"transaction {before + 2}, input {index + 1}"
            with self.assertRaisesRegex(e.ValidationError, f"{where} {reason}"):
                prefix.append(spend)
            self.assertIsNone(e.append_tx_chunk(spend, prefix))

    @given(st.integers(0, 3), st.integers(0, 4), st.sampled_from([LookupError, ValueError]))
    def test_exception_preserves_location_and_cause(self, before, index, error_type):
        """A failing rule keeps the original cause without exposing its message."""
        cause = error_type("private payload")

        def fail(datum, context):
            raise cause

        class Broken(e.Val):
            def validate(self, datum, context):
                raise cause

        # Calling Broken.predicate directly would silently approve the spend.
        for rule in (e.Val(fail), Broken(lambda datum, ctx: True)):
            prefix, spend = _spending_case(rule, None, before, index)
            where = f"transaction {before + 2}, input {index + 1}"
            with self.assertRaisesRegex(e.ValidationError, where) as failure:
                prefix.append(spend)
            self.assertIs(failure.exception.__cause__, cause)
            self.assertNotIn("private payload", str(failure.exception))

    @given(st.lists(st.integers(), min_size=1, max_size=6), st.booleans())
    def test_wrapped_chain_rechecks_payload(self, values, change_datum):
        """A wrapper and its chunk agree even after a shared payload changes twice."""
        datum, redeemer = values.copy(), values.copy()
        p = e.position()
        rule = e.Val(lambda d, ctx: d == ctx.focus.redeemer)
        issue = e.Transaction(outputs=(e.Output(p, datum, rule),))
        spend = e.Transaction(inputs=(e.Input(p, redeemer),))
        chain = e.Blockchain(e.Chunk.from_transactions((issue, spend)))

        # Frozen records can still share a mutable list with the caller.
        payload = datum if change_datum else redeemer
        last = payload.pop()
        self.assertFalse(e.is_blockchain(chain))
        self.assertFalse(e.is_blockchain(chain.chunk))
        payload.append(last)
        self.assertTrue(e.is_blockchain(chain))
        self.assertTrue(e.is_blockchain(chain.chunk))


class IncrementalHistories(unittest.TestCase):
    """Compare composition with small independent models of the public positions."""

    @given(st.lists(st.tuples(st.booleans(), st.integers(0, 3), st.booleans()), max_size=10))
    @example([(True, 0, True), (False, 0, True), (True, 0, False)])
    @example([(True, 0, True), (False, 0, False), (True, 1, True)])
    def test_optional_append(self, events):
        """A successful spend frees the spelling for reuse and a failure persists."""
        names = [e.position() for _ in range(4)]
        rule = e.Val(lambda datum, ctx: ctx.focus.redeemer == datum)
        pending, unspent = {}, {}
        chunk = e.Chunk.empty()
        failed = False
        for issue, index, value in events:
            p = names[index]
            if issue:
                tx = e.Transaction(outputs=(e.Output(p, value, rule),))
                failed |= p in unspent or p in pending
                unspent[p] = value
            else:
                tx = e.Transaction((e.Input(p, value),))
                if p in unspent:
                    failed |= unspent.pop(p) != value
                else:
                    failed |= p in pending
                    pending[p] = value

            chunk = e.append_tx_chunk(tx, chunk)
            if failed:
                self.assertIsNone(chunk)
            else:
                self.assertIsNotNone(chunk)
                self.assertEqual(e.input_positions(chunk), tuple(reversed(pending)))
                self.assertEqual(e.output_positions(chunk), tuple(reversed(unspent)))

    @given(st.integers(0, 1), st.integers(2, 3), st.integers(3, 4),
           st.integers(0, 4), st.booleans(), st.booleans())
    def test_crossing_link_lifetime(self, issue, cut, spend, reference, shadowed, redeemer):
        """A join restricts free references to the inclusive interval from issue to spend."""
        # The selected cut always leaves one endpoint on each side. Until
        # the join, the referenced position is public in both fragments.
        p = e.position()
        payload = Nom((p,), p) if shadowed else p
        inputs, outputs = [[] for _ in range(5)], [[] for _ in range(5)]
        outputs[issue].append(e.Output(p))
        inputs[spend].append(e.Input(p))
        if redeemer:
            inputs[reference].append(e.Input(e.position(), payload))
        else:
            outputs[reference].append(e.Output(e.position(), payload))

        rows = tuple(e.Transaction(ins, outs) for ins, outs in zip(inputs, outputs))
        older = e.Chunk.from_transactions(rows[:cut])
        newer = e.Chunk.from_transactions(rows[cut:])
        if shadowed or issue <= reference <= spend:
            whole = e.Chunk.from_transactions(rows)
            self.assertEqual(older.then(newer), whole)
            self.assertEqual(older.extend(rows[cut:]), whole)
            self.assertEqual(e.concat_chunk(newer, older), whole)
        else:
            with self.assertRaisesRegex(e.ValidationError, "lifetime"):
                older.then(newer)
            with self.assertRaisesRegex(e.ValidationError, "lifetime"):
                older.extend(rows[cut:])
            self.assertIsNone(e.concat_chunk(newer, older))


class DeepHistories(unittest.TestCase):
    """Deep scopes and references to earlier decision tables."""

    @settings(max_examples=12, deadline=None)
    @given(st.integers(1000, 1600), st.lists(st.booleans(), min_size=1, max_size=6))
    @example(1200, [True, False])
    def test_shadowed_endpoints(self, depth, pattern):
        """Hiding one side of a branch leaves sibling endpoints in their original order."""
        p, q, free = e.position(), e.position(), e.position()
        pair = (e.Input(p), e.Output(q), e.Input(free))
        body = pair
        hidden = set()
        for i in range(depth):
            n = p if pattern[i % len(pattern)] else q
            hidden.add(n)
            body = Nom((n,), [body])
        history = [body, pair]
        inputs = (() if p in hidden else (p,)) + (free, p, free)
        self.assertEqual(e.input_positions(history), inputs)
        self.assertEqual(e.output_positions(history), (q,) if q in hidden else (q, q))

    @settings(max_examples=6, deadline=None)
    @given(st.integers(1000, 1200), st.booleans())
    def test_nested_validator_tables(self, depth, decision):
        """Two independently built rule chains agree exactly when their oldest rules do."""
        def chain(initial):
            p, q = e.position(), e.position()
            rule = e.ValFin(default=initial)
            for _ in range(depth):
                ctx = e.Context((e.Input(p),), (e.Output(q, None, rule),))
                rule = e.ValFin([(0, ctx, True)])
            return rule

        left = chain(decision)
        right = chain(True)
        self.assertEqual(left == right, decision)
        self.assertEqual(left.exception_patterns == right.exception_patterns, decision)
