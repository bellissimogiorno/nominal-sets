"""Check individual transactions, spending conditions and the order of transfers."""

if __name__ == "__main__":
    from pathlib import Path
    from runpy import run_path
    helper = Path(__file__).resolve().with_name("_direct.py")
    if not helper.is_file():
        raise SystemExit(f"No tests ran. Incomplete source tree. Restore {helper}.")
    run = run_path(str(helper))["run"]
    raise SystemExit(run(__file__, __doc__))

import unittest

from nominal_sets import Name, Nom, support, swap
from nominal_sets import eutxo as e


class TransactionTests(unittest.TestCase):
    def test_chunk_takes_a_snapshot_under_the_existing_scope(self):
        p = e.position()
        tx = e.Transaction(outputs=(e.Output(p),))
        rows = [tx]
        chunk = e.Chunk(Nom([p], rows))
        rows.clear()
        self.assertEqual(chunk.transactions.open_at((p,)), (tx,))
        self.assertFalse(support(chunk))
        already_frozen = Nom([p], (tx,))
        self.assertIs(e.Chunk(already_frozen).transactions, already_frozen)

    def test_ordered_records_preserve_duplicates_and_values(self):
        p = e.position()
        item, output = e.Input(p), e.Output(p, 7)
        for bad in ({item}, {item: "redeemer"}, frozenset(), "", b""):
            with self.assertRaisesRegex(TypeError, "inputs in order"):
                e.Transaction(inputs=bad)
        with self.assertRaisesRegex(TypeError, "outputs in order"):
            e.Transaction(outputs={output: 7})
        tx = e.Transaction(inputs=iter((item, item)))
        self.assertFalse(e.transaction_valid(tx))

        # Ordered generators can still yield the wrong kind of record.
        with self.assertRaisesRegex(TypeError, "Input records"):
            e.Transaction(inputs=iter((item, output)))
        with self.assertRaisesRegex(TypeError, "Output records"):
            e.Transaction(outputs=iter((output, item)))
        for build in (e.Chunk.from_transactions, e.tx_list_to_chunk):
            with self.assertRaisesRegex(TypeError, "Transaction records"):
                build(iter((tx, item)))
        # A hand-built scope still needs an ordered sequence of transactions.
        with self.assertRaisesRegex(TypeError, "Transaction records"):
            e.Chunk(Nom.pure((tx, item)))
        with self.assertRaisesRegex(TypeError, "sequence"):
            e.Chunk(Nom.pure(iter((tx,))))

    def test_history_cannot_discard_a_repeated_spend(self):
        spend = e.Transaction([e.Input(e.position())])
        for build in (e.Chunk.from_transactions, e.tx_list_to_chunk, e.Chunk.empty().extend,
                      e.Blockchain(e.Chunk.empty()).extend):
            for bad in ({spend, spend}, {spend: False}, ""):
                with self.assertRaisesRegex(TypeError, "transactions in order"):
                    build(bad)
        with self.assertRaisesRegex(e.ValidationError, "repeats an input"):
            e.Chunk.from_transactions(iter((spend, spend)))
        self.assertIsNone(e.tx_list_to_chunk(iter((spend, spend))))

    def test_last_rule_wins_only_with_a_defined_order(self):
        context = e.Context([e.Input(e.position())])
        yes, no = (7, context, True), (7, context, False)
        for bad in ({yes: False}, {yes, no}, [{7: 0, context: 1, True: 2}]):
            with self.assertRaisesRegex(TypeError, "in order"):
                e.ValFin(bad)
        self.assertFalse(e.ValFin(iter((yes, no))).validate(7, context))
        self.assertTrue(e.ValFin(iter((no, yes))).validate(7, context))

    def test_unique_positions_across_both_sides(self):
        p, q = e.position("p"), e.position("p")
        self.assertIsInstance(p, Name)
        self.assertNotEqual(p, q)
        self.assertTrue(e.transaction_valid(e.Transaction()))
        self.assertTrue(e.transaction_valid(e.Transaction([e.Input(p)], [e.Output(q)])))
        for tx in (
            e.Transaction([e.Input(p, 1), e.Input(p, 2)]),
            e.Transaction(outputs=[e.Output(p, 1), e.Output(p, 2)]),
            e.Transaction([e.Input(p)], [e.Output(p)]),
        ):
            with self.subTest(tx=tx):
                self.assertFalse(e.transaction_valid(tx))
                self.assertIsNone(e.singleton_chunk(tx))
                with self.assertRaises(e.ValidationError):
                    e.Chunk.singleton(tx)

    def test_point_preserves_the_other_inputs_and_all_outputs(self):
        a, b, c = (e.Input(e.position(s), s) for s in "abc")
        out = e.Output(e.position("out"), 5)
        inputs = [a, b, c]
        tx = e.Transaction(inputs, [out])
        inputs.clear()
        self.assertEqual(tx.inputs, (a, b, c))
        contexts = e.contexts_of_tx(tx)
        self.assertEqual(tuple(ctx.focus for ctx in contexts), tx.inputs)
        for ctx in contexts:
            self.assertEqual(ctx, e.tx_point(tx, ctx.position))
            self.assertEqual(ctx.focus.position, ctx.position)
            rest = tuple(i for i in tx.inputs if i != ctx.focus)
            self.assertEqual(ctx.inputs, (ctx.focus,) + rest)
            self.assertEqual(ctx.outputs, (out,))

    def test_focus_uses_input_position_even_if_redeemer_mentions_it(self):
        p, q = e.position("p"), e.position("q")
        tx = e.Transaction([e.Input(q, p), e.Input(p, None)])
        self.assertEqual(e.tx_point(tx, p).focus, tx.inputs[1])


class ValidationTests(unittest.TestCase):
    def test_dangling_input_is_legal_until_blockchain_construction(self):
        p = e.position("p")
        issue = e.Transaction(outputs=[e.Output(p, 4)])
        spend = e.Transaction([e.Input(p, 4)])
        pending = e.Chunk.singleton(spend)
        self.assertTrue(e.is_chunk(pending))
        self.assertFalse(e.is_blockchain(pending))
        with self.assertRaises(e.ValidationError):
            e.Blockchain(pending)
        self.assertEqual(pending.utxis, spend.inputs)
        self.assertEqual(pending.utxos, ())
        genesis = e.Chunk.singleton(issue)
        self.assertTrue(e.is_blockchain(genesis))
        self.assertTrue(e.is_blockchain(e.Chunk.empty()))
        joined = genesis.then(pending)
        self.assertEqual(joined.utxis, ())
        self.assertEqual(joined.utxos, ())
        self.assertTrue(e.is_blockchain(joined))
        e.Blockchain(joined)

    def test_each_validator_gets_its_own_input_and_the_whole_spending_transaction(self):
        p, q, r = (e.position(s) for s in "pqr")

        def valid(datum, ctx):
            return (ctx.focus.redeemer == datum
                    and len(ctx.inputs) == 2
                    and len(ctx.outputs) == 1
                    and ctx.outputs[0].datum == sum(i.redeemer for i in ctx.inputs))

        validator = e.Val(valid)
        issue = e.Transaction(outputs=[e.Output(p, 4, validator), e.Output(q, 7, validator)])
        funding = e.Chunk.singleton(issue)
        spend = e.Transaction([e.Input(q, 7), e.Input(p, 4)], [e.Output(r, 11)])
        joined = funding.append(spend)
        self.assertEqual(joined.utxos, spend.outputs)
        self.assertEqual(support(joined), {r})
        self.assertTrue(e.is_blockchain(joined))
        self.assertEqual(joined, funding.then(e.Chunk.singleton(spend)))
        self.assertEqual(swap(joined, p, r),
                         e.Chunk.from_transactions(swap((issue, spend), p, r)))
        for bad in (
            e.Transaction([e.Input(q, 7), e.Input(p, 3)], [e.Output(r, 10)]),
            e.Transaction([e.Input(q, 6), e.Input(p, 4)], [e.Output(r, 10)]),
            e.Transaction(spend.inputs, [e.Output(r, 12)]),
        ):
            with self.subTest(tx=bad):
                self.assertTrue(e.transaction_valid(bad))
                with self.assertRaises(e.ValidationError):
                    funding.append(bad)
                with self.assertRaises(e.ValidationError):
                    e.Chunk.from_transactions([issue, bad])
                self.assertIsNone(e.append_tx_chunk(bad, funding))
                self.assertIsNone(e.concat_chunk(e.Chunk.singleton(bad), funding))
                self.assertEqual(funding.utxos, issue.outputs)

    def test_pending_context_keeps_earlier_matches_private(self):
        p, q, r = (e.position(s) for s in "pqr")
        issue = e.Transaction(outputs=[e.Output(p)])
        spend = e.Transaction([e.Input(p, 1), e.Input(q, 2)], [e.Output(r)])
        partial = e.Chunk.from_transactions([issue, spend])
        self.assertEqual(partial.utxis, (spend.inputs[1],))
        self.assertEqual(support(partial.utxcs), {q, r})
        names, (context,) = partial.utxcs.open()
        self.assertEqual(context.focus, spend.inputs[1])
        self.assertEqual(context.outputs, spend.outputs)
        self.assertIn(context.inputs[1].position, names)
        self.assertNotEqual(context.inputs[1].position, p)

        # The earlier funding transaction for q arrives as another chunk.
        rule = e.Val(lambda d, c: d == (c.focus.redeemer, c.inputs[1].redeemer))

        def fund_q(datum):
            return e.Chunk.singleton(e.Transaction(outputs=[e.Output(q, datum, rule)]))

        self.assertTrue(e.is_blockchain(fund_q((2, 1)).then(partial)))
        with self.assertRaises(e.ValidationError):
            fund_q((1, 2)).then(partial)

    def test_haskell_order_and_wrong_direction(self):
        p = e.position("p")
        create = e.Transaction(outputs=[e.Output(p)])
        spend = e.Transaction([e.Input(p)])
        old, new = e.Chunk.singleton(create), e.Chunk.singleton(spend)
        expected = e.Chunk.from_transactions([create, spend])
        self.assertEqual(expected, e.tx_list_to_chunk([spend, create]))
        self.assertEqual(expected, e.concat_chunk(new, old))
        self.assertEqual(expected, e.append_tx_chunk(spend, old))
        self.assertIsNone(e.tx_list_to_chunk([create, spend]))
        self.assertIsNone(e.concat_chunk(old, new))
        with self.assertRaises(e.ValidationError):
            new.then(old)

    def test_duplicate_positions_in_raw_history(self):
        p = e.position("p")
        create = e.Transaction(outputs=[e.Output(p)])
        spend = e.Transaction([e.Input(p)])
        for history in (
            [spend, create], [create, create], [spend, spend],
            [create, spend, spend], [create, spend, create],
        ):
            with self.subTest(history=history):
                with self.assertRaises(e.ValidationError):
                    e.Chunk.from_transactions(history)
