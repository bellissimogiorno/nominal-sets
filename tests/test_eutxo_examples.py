"""Check the worked blockchain examples and compare histories with an event model.

https://github.com/bellissimogiorno/nominal/blob/master/src/Language/Nominal/Examples/IdealisedEUTxO.hs

See ../docs/EUTXO.md
https://github.com/bellissimogiorno/nominal-sets/blob/main/docs/EUTXO.md
"""

if __name__ == "__main__":
    from pathlib import Path
    from runpy import run_path
    helper = Path(__file__).resolve().with_name("_direct.py")
    if not helper.is_file():
        raise SystemExit(f"No tests ran. Incomplete source tree. Restore {helper}.")
    run = run_path(str(helper))["run"]
    raise SystemExit(run(__file__, __doc__))

from itertools import product
import unittest

from nominal_sets import CaptureError, Nom, support, swap
from nominal_sets import eutxo as e
from examples import idealised_eutxo as demo


class OriginalExamples(unittest.TestCase):
    def test_haskell_examples(self):
        zero = demo.example_ch0()
        self.assertEqual(len(zero), 1)
        self.assertNotEqual(zero, e.Chunk.empty())
        self.assertEqual(zero, e.Chunk.singleton(e.Transaction()))
        self.assertTrue(e.is_blockchain(zero))
        for scoped, closed in ((demo.example_ch1(), True), (demo.example_ch2(), False)):
            self.assertTrue(scoped.map(e.is_chunk).release())
            self.assertEqual(scoped.map(e.is_blockchain).release(), closed)
            with self.assertRaises(CaptureError):
                scoped.release()
        overbound = demo.example_ch12()
        self.assertFalse(e.chunk_binding_ok(overbound))
        self.assertTrue(e.chunk_validators_ok(overbound))
        self.assertFalse(e.is_chunk(overbound))
        self.assertFalse(e.is_blockchain(overbound))
        self.assertIsNone(e.concat_chunk(overbound, e.Chunk.empty()))
        self.assertTrue(e.is_blockchain(demo.example_ch21()))
        self.assertEqual(demo.example_ch21(), demo.example_ch21())
        self.assertIsNone(demo.example_ch12_prime())

    def test_counter_requires_one_successor_with_the_same_rule(self):
        rule = e.Val(demo.increment)
        spend = e.Input(e.position(), "increment")
        next_state = e.Output(e.position(), 8, rule)
        self.assertTrue(rule.validate(7, e.Context((spend,), (next_state,))))
        for invalid in (
            e.Context((spend,), ()),
            e.Context((spend,), (e.Output(next_state.position, 8),)),
            e.Context((spend,), (next_state, e.Output(e.position()))),
            e.Context((spend, e.Input(e.position())), (next_state,)),
        ):
            with self.subTest(context=invalid):
                self.assertFalse(rule.validate(7, invalid))

    def test_counter_action_must_be_a_plain_string(self):
        from dataclasses import dataclass

        @dataclass(frozen=True)
        class Label:
            action: str

            def __eq__(self, other):
                return self.action.lower() == other

        lookalike = Label("INCREMENT")
        self.assertEqual(lookalike, "increment")
        rule = e.Val(demo.increment)
        successor = e.Output(e.position(), 8, rule)
        for action in (lookalike, "decrement", b"increment"):
            with self.subTest(action=action):
                spend = e.Input(e.position(), action)
                self.assertFalse(rule.validate(7, e.Context((spend,), (successor,))))

    def test_changing_the_validator_class_can_change_the_next_spend(self):
        class DifferentRule(e.Val):
            def validate(self, datum, context):
                return True

        p, q = e.position(), e.position()
        rule = e.Val(demo.increment)
        other = DifferentRule(demo.increment)
        self.assertNotEqual(rule, other)
        self.assertEqual(rule, e.Val(demo.increment))
        issue = e.Transaction(outputs=[e.Output(p, 7, rule)])
        update = e.Transaction([e.Input(p, "increment")], [e.Output(q, 8, other)])
        spend = e.Transaction([e.Input(q, "other")])
        # Reject the rule change while checking the update, even before
        # the next transaction tries to spend under the new rule.
        for history in ([issue, update], [issue, update, spend]):
            with self.assertRaisesRegex(e.ValidationError, "transaction 2, input 1 rejected"):
                e.Chunk.from_transactions(history)

    def test_counter_accepts_only_integer_states(self):
        old, new = e.position(), e.position()
        rule = e.Val(demo.increment)
        for before, after in ((7, 8.0), (7.0, 8), (0, True), (False, 1), (None, 1)):
            with self.subTest(before=before, after=after):
                issue = e.Transaction(outputs=(e.Output(old, before, rule),))
                spend = e.Transaction((e.Input(old, "increment"),), (e.Output(new, after, rule),))
                with self.assertRaisesRegex(e.ValidationError, "input 1 rejected"):
                    e.Chunk.from_transactions((issue, spend))

    def test_binding_and_validation_are_independent(self):
        p = e.position()
        spend = e.Transaction((e.Input(p),))
        issue = e.Transaction(outputs=(e.Output(p),))
        exposed = e.Chunk(Nom.pure((spend, issue)))
        early = e.Chunk(Nom((p,), (issue, spend)))
        self.assertTrue(e.chunk_validators_ok(exposed))
        self.assertFalse(e.chunk_binding_ok(exposed))
        self.assertTrue(e.chunk_binding_ok(early))
        self.assertFalse(e.chunk_validators_ok(early))
        for bad in (early, exposed):
            self.assertFalse(e.is_chunk(bad))
            self.assertIsNone(e.concat_chunk(e.Chunk.empty(), bad))
            with self.assertRaises(e.ValidationError):
                e.Blockchain(bad)
        repaired = e.nom_tx_list_to_chunk(exposed.transactions)
        self.assertTrue(e.is_blockchain(repaired))
        self.assertIsNone(e.nom_tx_list_to_chunk(early.transactions))
        self.assertIsNone(e.reverse_txs_of(early))

    def test_scoped_list_conversion(self):
        p = e.position()
        issue = e.Transaction(outputs=(e.Output(p),))
        scoped = Nom((p,), (issue,))
        self.assertIsNone(e.nom_tx_list_to_chunk(scoped))
        wrapped = e.nom_tx_list_to_nom_chunk(scoped)
        self.assertTrue(wrapped.map(e.is_chunk).release())
        self.assertEqual(wrapped, Nom((p,), e.Chunk.singleton(issue)))
        with self.assertRaises(CaptureError):
            wrapped.release()

    def test_failed_append_propagates_through_later_steps(self):
        p = e.position()
        issue = e.Transaction(outputs=(e.Output(p),))
        first = e.append_tx_chunk(issue, e.Chunk.empty())
        self.assertEqual(first, e.Chunk.singleton(issue))
        repeated = e.append_tx_chunk(issue, first)
        self.assertIsNone(repeated)
        self.assertIsNone(e.append_tx_chunk(e.Transaction(), repeated))

    def test_reversal_and_head(self):
        whole = demo.example_ch21()
        self.assertIsNone(e.reverse_txs_of(whole))
        self.assertIsNone(e.chunk_head(e.Chunk.empty()))
        self.assertEqual(e.chunk_head(whole), whole.uncons().map(lambda pair: pair[0]))
        x, y = e.position(), e.position()
        txs = [e.Transaction(outputs=(e.Output(p),)) for p in (x, y)]
        expected = e.Chunk.from_transactions(reversed(txs))
        self.assertEqual(e.reverse_txs_of(e.Chunk.from_transactions(txs)), expected)
        # An unused declaration does not impose a chronological dependency.
        unused = e.Chunk(Nom((e.position(),), tuple(reversed(txs))))
        self.assertEqual(e.reverse_txs_of(unused), expected)
        # Projections still retain the original declaration for opening.
        names, (_, outputs) = unused.boundary.open()
        self.assertEqual(len(names), 1)
        self.assertEqual(tuple(out.position for out in outputs), (y, x))
        with self.assertRaises(IndexError):
            whole.split_at(-1)
        with self.assertRaises(IndexError):
            whole.split_at(3)

    def test_subsequences_and_two_heads_share_their_fresh_names(self):
        p, q = e.position(), e.position()
        chain = e.Chunk.from_transactions((
            e.Transaction(outputs=(e.Output(p),)),
            e.Transaction((e.Input(p),), (e.Output(q),)),
            e.Transaction((e.Input(q),)),
        ))
        parts = e.chunk_to_hd_hd_tl(chain)
        self.assertEqual(parts.map(lambda x: x[2].append(x[1]).append(x[0])).release(),
                         chain)
        self.assertIsNone(e.chunk_to_hd_hd_tl(demo.example_ch0()))
        names, subseqs = e.sub_tx_list_of(chain).open()
        self.assertEqual(len(subseqs), 8)
        self.assertEqual(subseqs[0], ())
        self.assertEqual(e.tx_list_to_chunk(subseqs[-1]), chain)
        self.assertEqual(set(names), support(subseqs))
        self.assertTrue(all(e.is_chunk(e.tx_list_to_chunk(xs)) for xs in subseqs))

    def test_blockchain_extension_cannot_spend_a_hidden_position_twice(self):
        p = e.position()
        issue = e.Transaction(outputs=(e.Output(p),))
        spend = e.Transaction((e.Input(p),))
        chain = e.Blockchain(e.Chunk.empty()).append(issue)
        spent = chain.append(spend)
        self.assertEqual(spent, chain.then(e.Chunk.singleton(spend)))
        with self.assertRaises(e.ValidationError):
            spent.append(spend)
        self.assertTrue(e.is_blockchain(spent.chunk))


class Validators(unittest.TestCase):
    def test_finite_rule_uses_sharing_and_the_whole_context(self):
        p, q, r = (e.position(s) for s in "pqr")
        spend = e.Transaction((e.Input(p, 3),), (e.Output(q, 12),))
        context = e.tx_point(spend, p)
        # The datum must be the name of the new output.
        rule = e.ValFin([(q, context, True)])
        self.assertEqual(support(rule), set())
        self.assertFalse(rule.validate(r, context))
        self.assertTrue(rule.validate(r, swap(context, q, r)))
        self.assertEqual(rule, e.ValFin([(r, swap(context, q, r), True)]))
        self.assertEqual(rule, e.ValFin([(q, context, False), (q, context, True)]))
        self.assertEqual(e.ValFin(), e.ValFin([(q, context, True), (q, context, False)]))
        blocked = e.ValFin([(q, context, False)], default=True)
        self.assertTrue(blocked.validate(p, context))
        self.assertFalse(blocked.validate(q, context))
        issue = e.Transaction(outputs=(e.Output(p, q, rule),))
        chain = e.Chunk.from_transactions((issue, spend))
        self.assertTrue(e.is_blockchain(chain))
        self.assertEqual(support(chain), {q})
        self.assertTrue(e.is_blockchain(swap(chain, q, r)))
        different = e.Transaction(spend.inputs, (e.Output(q, 11),))
        self.assertIsNone(e.tx_list_to_chunk([different, issue]))

    def test_predicate_identity_boolean_results_and_exceptions(self):
        p = e.position()
        def same(datum, ctx):
            return ctx.focus.redeemer == datum

        self.assertEqual(e.Val(same), e.Val(same))
        self.assertNotEqual(e.Val(same), e.Val(lambda d, c: c.focus.redeemer == d))
        self.assertFalse(support(e.Val(same)))
        spend = e.Transaction((e.Input(p, 1),))

        def issue(predicate):
            return e.Chunk.singleton(e.Transaction(outputs=(e.Output(p, 1, e.Val(predicate)),)))

        with self.assertRaisesRegex(e.ValidationError, "bool"):
            issue(lambda d, c: 1).append(spend)
        faulty = issue(lambda d, c: d / 0)
        with self.assertRaises(e.ValidationError) as error:
            faulty.append(spend)
        self.assertIsInstance(error.exception.__cause__, ZeroDivisionError)
        self.assertIsNone(e.append_tx_chunk(spend, faulty))

    def test_payload_mentions_a_private_link(self):
        p, q = e.position(), e.position()
        issue = e.Transaction(outputs=(e.Output(p),))
        spend = e.Transaction((e.Input(p),), (e.Output(q, p),))
        history = e.Chunk.from_transactions((issue, spend))
        self.assertEqual(support(history), {q})
        self.assertTrue(e.is_blockchain(history))
        self.assertEqual(history.utxis, ())
        with self.assertRaises(CaptureError):
            _ = history.utxos
        names, (_, (out,)) = history.boundary.open()
        self.assertIn(out.datum, names)
        self.assertEqual(out.position, q)
        self.assertEqual(e.output_positions(history), (q,))
        # Delaying the output by one transaction moves this reference
        # past the spend. Reject the history before a cut can sever it.
        with self.assertRaisesRegex(e.ValidationError, "lifetime"):
            e.Chunk.from_transactions((issue, e.Transaction(spend.inputs),
                                       e.Transaction(outputs=spend.outputs)))


class PositionQueries(unittest.TestCase):
    def test_sequence_scope_ends_before_the_next_sibling(self):
        p, q = e.position(), e.position()
        row = e.Transaction((e.Input(p),), (e.Output(q),))
        # The exact same list occurs in three scopes. Visit each occurrence
        # with its own visibility, preserving the repeated public endpoints.
        items = [row, e.Input(p), e.Output(q)]
        siblings = [Nom((p,), items), Nom((q,), items), items]
        self.assertEqual(e.input_positions(siblings), (p, p, p, p))
        self.assertEqual(e.output_positions(siblings), (q, q, q, q))
        items.append(Nom.pure(items))
        with self.assertRaisesRegex(ValueError, "cyclic"):
            e.input_positions(siblings)

    def test_endpoint_projection_preserves_order_and_ignores_payloads(self):
        p, q, r = (e.position() for _ in range(3))
        tx = e.Transaction((e.Input(p, e.Output(r)), e.Input(q)), (e.Output(r, e.Input(p)),))
        self.assertEqual(e.input_positions(tx), (p, q))
        self.assertEqual(e.output_positions(tx), (r,))
        self.assertEqual(e.input_positions(e.tx_point(tx, q)), (q, p))
        self.assertEqual(e.input_positions((tx, [tx.inputs[0], tx.outputs[0]])), (p, q, p))
        self.assertEqual(e.output_positions((tx.inputs, tx.outputs, tx)), (r, r))

    def test_scopes_hide_only_endpoint_names_bound_on_that_branch(self):
        p, q = e.position(), e.position()
        pair = (e.Input(p), e.Output(q))
        wrapped = Nom((q,), (pair, Nom((p,), pair)))
        self.assertEqual(e.input_positions([wrapped, pair]), (p, p))
        self.assertEqual(e.output_positions([wrapped, pair]), (q,))
        self.assertEqual(e.input_positions(Nom((p,), wrapped)), ())

    def test_scoped_endpoint_projection_does_not_traverse_payloads(self):
        p = e.position()
        self.assertEqual(e.input_positions(Nom.pure(e.Input(p, object()))), (p,))
        self.assertEqual(e.output_positions(Nom.pure(e.Output(p, object()))), (p,))

    def test_nested_chain_query_freshens_locals_and_validates_once(self):
        p, q, r = e.position(), e.position(), e.position()
        observed = []

        def check(datum, context):
            observed.append(context.outputs[0].position)
            return context.outputs[0].position == datum

        issue = e.Transaction(outputs=(e.Output(p, q, e.Val(check)),))
        spend = e.Transaction((e.Input(p),), (e.Output(q), e.Output(r)))
        chain = e.Blockchain(e.Chunk.from_transactions((issue, spend)))
        wrapped = Nom((q,), Nom.pure(chain))
        for project, expected in ((e.input_positions, ()), (e.output_positions, (r,))):
            observed.clear()
            self.assertEqual(project(wrapped), expected)
            self.assertEqual(len(observed), 1)
            self.assertNotEqual(observed[0], q)

    def test_chunk_projection_excludes_links_and_preserves_newest_first_order(self):
        p, q, r, s, t = (e.position() for _ in range(5))
        old = e.Transaction((e.Input(r),), (e.Output(p), e.Output(q)))
        new = e.Transaction((e.Input(p), e.Input(s, p)), (e.Output(t, p),))
        history = e.Chunk.from_transactions((old, new))
        with self.assertRaises(CaptureError):
            _ = history.utxis
        with self.assertRaises(CaptureError):
            _ = history.utxos
        self.assertEqual(e.input_positions(history), (s, r))
        self.assertEqual(e.output_positions(history), (t, q))
        self.assertEqual(e.input_positions(Nom((s,), history)), (r,))
        genesis = e.Transaction(outputs=(e.Output(r), e.Output(s)))
        chain = e.Blockchain(e.Chunk.singleton(genesis).then(history))
        self.assertEqual(e.input_positions(chain), ())
        self.assertEqual(e.output_positions(chain), (t, q))

    def test_unsupported_and_cyclic_inputs_are_explicit_errors(self):
        cycle = []
        cycle.append(cycle)
        for project in (e.input_positions, e.output_positions):
            with self.assertRaises(TypeError):
                project([e.position()])
            with self.assertRaisesRegex(ValueError, "cyclic"):
                project(cycle)


class SmallHistories(unittest.TestCase):
    def test_all_two_position_histories_up_to_length_three(self):
        # Independently describe allowed per-position event strings in time
        # order. Each position is absent, an input, or an output in each tx.
        names = e.position("x"), e.position("y")
        alphabet = tuple(product(("", "i", "o"), repeat=2))

        def as_tx(events):
            return e.Transaction(
                tuple(e.Input(p) for p, evt in zip(names, events) if evt == "i"),
                tuple(e.Output(p) for p, evt in zip(names, events) if evt == "o"),
            )

        total = valid = cuts = 0
        for length in range(4):
            for history in product(alphabet, repeat=length):
                total += 1
                words = tuple("".join(row[i] for row in history) for i in range(2))
                rows = tuple(map(as_tx, history))
                if any(word not in ("", "o", "i", "oi") for word in words):
                    with self.assertRaises(e.ValidationError, msg=history):
                        e.Chunk.from_transactions(rows)
                    continue
                valid += 1
                whole = e.Chunk.from_transactions(rows)
                self.assertEqual(e.is_blockchain(whole), "i" not in words, history)
                self.assertEqual(support(whole),
                                 {p for p, w in zip(names, words) if w in ("o", "i")})
                for n in range(length + 1):
                    cuts += 1
                    pieces = whole.split_at(n)
                    self.assertEqual(pieces.map(lambda x: x[0].then(x[1])).release(), whole)
                    self.assertEqual(e.Chunk.from_transactions(rows[:n]).then(
                        e.Chunk.from_transactions(rows[n:])), whole)
        self.assertEqual((total, valid, cuts), (820, 146, 527))
