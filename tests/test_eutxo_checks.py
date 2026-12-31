"""Check transaction histories, spending errors and how often validators run."""

if __name__ == "__main__":
    from pathlib import Path
    from runpy import run_path
    helper = Path(__file__).resolve().with_name("_direct.py")
    if not helper.is_file():
        raise SystemExit(f"No tests ran. Incomplete source tree. Restore {helper}.")
    run = run_path(str(helper))["run"]
    raise SystemExit(run(__file__, __doc__))

import pickle
import unittest
from unittest.mock import patch

from nominal_sets import Name, Nom, alpha_eq, orbit_key, support
from nominal_sets import eutxo as e
from examples import idealised_eutxo as demo


class LinkLifetimeTests(unittest.TestCase):
    def test_permitted_references_at_both_ends_and_between(self):
        p = e.position()
        tag = Name(p.hint, sort="payload")
        history = (
            e.Transaction(outputs=(e.Output(e.position(), Nom((p,), p)),)),
            e.Transaction(outputs=(e.Output(p, (p, tag)),)),
            e.Transaction(inputs=(e.Input(e.position(), {"references": (p, tag)}),)),
            e.Transaction(inputs=(e.Input(p, p),)),
            e.Transaction(outputs=(e.Output(e.position(), tag),)),
        )
        whole = e.Chunk.from_transactions(iter(history))
        self.assertNotIn(p, support(whole))
        self.assertIn(tag, support(whole))
        for i in range(len(history) + 1):
            parts = whole.split_at(i)
            self.assertEqual(parts.map(lambda c: c[0].then(c[1])).release(), whole)

    def test_rejects_early_and_late_free_references_before_hiding_links(self):
        p = e.position("private")
        issue = e.Transaction(outputs=(e.Output(p),))
        spend = e.Transaction(inputs=(e.Input(p),))
        early = e.Transaction(inputs=(e.Input(e.position(), {"ref": p}),))
        late = e.Transaction(outputs=(e.Output(e.position(), (p,)),))
        for rows, number, cut in (((early, issue, spend), 1, 2),
                                  ((issue, spend, late), 3, 1)):
            with self.subTest(number=number):
                with self.assertRaisesRegex(e.ValidationError, f"transaction {number}.*lifetime") as err:
                    e.Chunk.from_transactions(rows)
                self.assertNotIn("private", str(err.exception))
                self.assertIsNone(e.tx_list_to_chunk(rows[::-1]))
                # The halves are valid, but the join connects an output
                # and input that make an outside reference invalid.
                older = e.Chunk.from_transactions(rows[:cut])
                newer = e.Chunk.from_transactions(rows[cut:])
                with self.assertRaisesRegex(e.ValidationError, "lifetime"):
                    older.then(newer)
                self.assertIsNone(e.concat_chunk(newer, older))
                with self.assertRaisesRegex(e.ValidationError, "lifetime"):
                    older.extend(rows[cut:])

    def test_bad_lifetime_cannot_enter_through_hand_built_chunk(self):
        p = e.position()
        issue = e.Transaction(outputs=(e.Output(p),))
        spend = e.Transaction(inputs=(e.Input(p),))
        late = e.Transaction(outputs=(e.Output(e.position(), p),))
        bad = e.Chunk(Nom((p,), (late, spend, issue)))
        self.assertTrue(e.chunk_binding_ok(bad))
        self.assertFalse(e.chunk_validators_ok(bad))
        self.assertFalse(e.is_chunk(bad))
        self.assertFalse(e.is_blockchain(bad))
        for operation in (
            lambda: e.Blockchain(bad), lambda: bad.split_at(2), bad.uncons,
            lambda: bad.boundary, lambda: e.chunk_take_end(2, bad),
            lambda: e.chunk_to_hd_hd_tl(bad), lambda: bad.then(e.Chunk.empty()),
            lambda: e.Chunk.empty().then(bad), lambda: e.output_positions(bad),
            lambda: e.chunk_head(bad), lambda: e.sub_tx_list_of(bad),
        ):
            with self.subTest(operation=operation):
                with self.assertRaisesRegex(e.ValidationError, "lifetime"):
                    operation()

    def test_sealing_a_link_makes_the_old_spelling_independent(self):
        p = e.position()
        issue = e.Transaction(outputs=(e.Output(p),))
        spend = e.Transaction(inputs=(e.Input(p),))
        other = e.Transaction(outputs=(e.Output(e.position(), p),))
        with self.assertRaises(e.ValidationError):
            e.Chunk.from_transactions((issue, spend, other))
        sealed = e.Chunk.from_transactions((issue, spend))
        combined = sealed.append(other)
        self.assertTrue(e.is_blockchain(combined))
        self.assertIn(p, support(combined))
        self.assertIs(combined.utxos[0].datum, p)

    def test_lifetimes_constrain_only_matched_positions(self):
        p, q = e.position(), e.position()
        tx = e.Transaction((e.Input(p, q),), (e.Output(q, p),))
        self.assertEqual(e.Chunk.from_transactions([tx]), e.Chunk.singleton(tx))
        with self.assertRaises(e.ValidationError):
            e.Chunk.from_transactions([tx, tx])


class DiagnosticTests(unittest.TestCase):
    def test_reports_endpoint_errors_before_lifetimes(self):
        p = e.position()
        issue = e.Transaction(outputs=(e.Output(p),))
        spend = e.Transaction(inputs=(e.Input(p),))
        for rows, reason in (
            ((spend, issue), "transaction 2 produces an output after its input"),
            ((issue, issue, spend), "transaction 2 repeats an output position"),
            ((issue, spend, issue), "transaction 3 repeats an output position"),
            ((issue, spend, spend), "transaction 3 repeats an input position"),
        ):
            with self.subTest(rows=rows):
                with self.assertRaisesRegex(e.ValidationError, reason):
                    e.Chunk.from_transactions(rows)
                prefix = e.Chunk.singleton(rows[0])
                with self.assertRaisesRegex(e.ValidationError, reason):
                    prefix.extend(rows[1:])

    def test_invalid_cut_counts_fail_before_running_validators(self):
        whole = demo.example_ch21()
        with patch.object(e, "_scan", wraps=e._scan) as scan:
            for n in (False, True, 0.5, 1.0, "1", None, -1, 3):
                error = IndexError if type(n) is int else TypeError
                with self.subTest(count=n):
                    with self.assertRaises(error):
                        whole.split_at(n)
                    with self.assertRaises(error):
                        e.chunk_take_end(n, whole)
            scan.assert_not_called()

    def test_error_location_and_cause_with_multiple_inputs(self):
        p, q = e.position(), e.position("sensitive")
        error = LookupError("sensitive payload")

        def faulty(datum, context):
            raise error

        spend = e.Transaction((e.Input(p), e.Input(q, "sensitive redeemer")))
        for predicate, message in ((faulty, "exception"), (lambda d, c: 1, "bool"),
                                   (lambda d, c: False, "rejected")):
            issue = e.Transaction(outputs=(
                e.Output(q, "sensitive datum", e.Val(predicate)), e.Output(p),
            ))
            history = (e.Transaction(), issue, spend)
            with self.subTest(reason=message):
                for build in (lambda: e.Chunk.from_transactions(history),
                              lambda: e.Blockchain(e.Chunk(Nom((p, q), history[::-1]))),
                              lambda: e.Blockchain(e.Chunk.from_transactions(history[:2])).append(spend)):
                    with self.assertRaisesRegex(e.ValidationError,
                                                "transaction 3, input 2.*" + message) as fail:
                        build()
                    self.assertNotIn("sensitive", str(fail.exception))
                    if predicate is faulty:
                        self.assertIs(fail.exception.__cause__, error)

    def test_overridden_rules_cannot_approve_spends_by_truthiness(self):
        class Ambiguous(e.ValTriv):
            def validate(self, datum, context):
                return "False"

        error = LookupError("private payload")

        class Broken(e.Val):
            def validate(self, datum, context):
                raise error

        p = e.position()
        spend = e.Transaction((e.Input(p),))
        for rule, reason, cause in (
            (Ambiguous(), "bool", None),
            (Broken(lambda d, ctx: True), "exception", error),
        ):
            with self.subTest(rule=rule):
                issue = e.Transaction(outputs=(e.Output(p, validator=rule),))
                with self.assertRaisesRegex(e.ValidationError,
                                            "transaction 2, input 1.*" + reason) as fail:
                    e.Chunk.from_transactions((issue, spend))
                self.assertIs(fail.exception.__cause__, cause)
                self.assertNotIn("private payload", str(fail.exception))
                self.assertIsNone(e.tx_list_to_chunk((spend, issue)))
                self.assertFalse(e.is_chunk(e.Chunk(Nom((p,), (spend, issue)))))

    def test_repr_is_bounded_but_rule_patterns_are_inspectable(self):
        outputs = ()
        for _ in range(8):
            inputs = (e.Input(e.position(), 0), e.Input(e.position(), 0))
            tx = e.Transaction(inputs, outputs)
            outputs = tuple(e.Output(c.position, 0, e.ValFin([(0, c, True)]))
                            for c in e.contexts_of_tx(tx))
        self.assertLess(len(repr(outputs)), 300)
        validator = outputs[0].validator
        self.assertEqual(repr(validator), "ValFin(default=False, exceptions=1)")
        key = orbit_key((0, e.tx_point(tx, inputs[0].position)))
        self.assertEqual(validator.exception_patterns, frozenset((key,)))
        self.assertIsInstance(validator.exception_patterns, frozenset)
        self.assertEqual(repr(e.ValFin(default=True)), "ValFin(default=True, exceptions=0)")

    def test_boundary_comparison_respects_payload_types(self):
        p = e.position()
        boolean, integer = e.Output(p, True), e.Output(p, 1)
        self.assertFalse(alpha_eq(boolean, integer))
        a, b = [e.Chunk.singleton(e.Transaction(outputs=(o,))) for o in (boolean, integer)]
        self.assertFalse(e.same_boundary(a, b))
        self.assertTrue(e.same_boundary(a, a.then(demo.example_ch0())))

    def test_exception_patterns_remain_read_only_after_round_trip(self):
        p = e.position()
        context = e.Context((e.Input(p),))
        table = e.ValFin([(p, context, True)])
        restored = pickle.loads(pickle.dumps(table))
        self.assertEqual(table, restored)
        self.assertEqual(hash(table), hash(restored))
        self.assertTrue(restored.validate(p, context))
        with self.assertRaises(AttributeError):
            restored.exception_patterns = frozenset()


class ValidationWorkTests(unittest.TestCase):
    def test_lifetimes_reuse_the_current_support_of_each_transaction(self):
        p, q = e.position(), e.position()
        issue = e.Transaction(outputs=(e.Output(p),))
        transfer = e.Transaction((e.Input(p),), (e.Output(q, [p]),))
        spend = e.Transaction(inputs=(e.Input(q),))
        rows = issue, transfer, spend
        whole = e.Chunk.from_transactions(rows)
        first = e.Chunk.singleton(issue)
        rest = e.Chunk.from_transactions(rows[1:])
        for operation in (
            lambda: e.Chunk.from_transactions(rows), lambda: first.then(rest),
            lambda: first.extend(rows[1:]), lambda: e.is_chunk(whole),
        ):
            with patch.object(e, "support", wraps=support) as inspect:
                operation()
                self.assertEqual(inspect.call_count, len(rows))
                self.assertTrue(all(isinstance(c.args[0], e.Transaction)
                                    for c in inspect.call_args_list))

    def test_trivial_rules_skip_context_construction_but_overrides_do_not(self):
        class Reject(e.ValTriv):
            def validate(self, datum, context):
                return False

        names = tuple(e.position() for _ in range(30))
        outputs = tuple(e.Output(p) for p in names)
        spend = e.Transaction(inputs=tuple(e.Input(p) for p in names))
        with patch.object(e, "_point", wraps=e._point) as point:
            issue = e.Transaction(outputs=outputs)
            history = e.Chunk.from_transactions((issue, spend))
            self.assertFalse(support(history))
            point.assert_not_called()

            last = e.Output(names[-1], validator=Reject())
            issue = e.Transaction(outputs=outputs[:-1] + (last,))
            with self.assertRaisesRegex(e.ValidationError, "input 30 rejected"):
                e.Chunk.from_transactions((issue, spend))
            point.assert_called_once_with(spend, len(names) - 1)

    def test_constant_tables_need_one_focused_context_per_spending_row(self):
        names = [e.position() for _ in range(40)]
        allow = e.ValFin(default=True)
        outputs = [e.Output(p, k, allow) for k, p in enumerate(names)]
        first, second = (e.Transaction([e.Input(p) for p in group])
                         for group in (names[:20], names[20:]))
        with patch.object(e, "_point", wraps=e._point) as point:
            e.Chunk.from_transactions((e.Transaction(outputs=outputs), first, second))
            self.assertEqual(point.call_count, 2)

        # A nonconstant table and an override both need their own focus.
        focused = e.tx_point(second, names[-1])
        table = e.ValFin([(names[-1], focused, True)])
        outputs[-1] = e.Output(names[-1], names[-1], table)
        e.Chunk.from_transactions((e.Transaction(outputs=outputs), first, second))

        class Inspect(e.ValFin):
            def validate(self, datum, context):
                return context.position is names[-1] and len(context.inputs) == 20

        outputs[-1] = e.Output(names[-1], validator=Inspect())
        e.Chunk.from_transactions((e.Transaction(outputs=outputs), first, second))
        outputs[-1] = e.Output(names[-1], validator=e.ValFin())
        with self.assertRaisesRegex(e.ValidationError, "transaction 3, input 20 rejected"):
            e.Chunk.from_transactions((e.Transaction(outputs=outputs), first, second))

    def test_recheck_the_transaction_after_calling_user_code(self):
        allow = e.ValFin(default=True)
        rules = (allow, allow, e.Val(lambda datum, ctx: True), allow)
        outputs = tuple(e.Output(e.position(), validator=rule) for rule in rules)
        spend = e.Transaction(inputs=tuple(e.Input(out.position) for out in outputs))
        with patch.object(e, "_point", wraps=e._point) as point:
            e.Chunk.from_transactions((e.Transaction(outputs=outputs), spend))
            self.assertEqual([call.args[1] for call in point.call_args_list], [0, 2, 3])

    def test_constant_tables_still_check_every_datum(self):
        p, q = e.position(), e.position()
        allow = e.ValFin(default=True)
        issue = e.Transaction(outputs=(e.Output(p, 0, allow), e.Output(q, lambda: q, allow)))
        spend = e.Transaction(inputs=(e.Input(p), e.Input(q)))
        # The standalone check does not get a prior payload traversal.
        self.assertFalse(e.chunk_validators_ok(e.Chunk(Nom((p, q), (spend, issue)))))

    def test_malformed_late_payload_prevents_earlier_predicate_calls(self):
        p = e.position()
        calls = []

        def check(datum, context):
            calls.append(context)
            return True

        issue = e.Transaction(outputs=(e.Output(p, validator=e.Val(check)),))
        spend = e.Transaction(inputs=(e.Input(p),))
        malformed = e.Transaction(outputs=(e.Output(e.position(), object()),))
        with self.assertRaises(TypeError):
            e.Chunk.from_transactions((issue, spend, malformed))
        with self.assertRaises(TypeError):
            e.Chunk.singleton(issue).extend((spend, malformed))
        self.assertEqual(calls, [])

    def test_batch_extension_checks_the_prefix_once_and_keeps_links_private(self):
        p, q = e.position(), e.position()
        issue = e.Transaction(outputs=(e.Output(p),))
        update = e.Transaction((e.Input(p),), (e.Output(q),))
        spend = e.Transaction((e.Input(q),))
        prefix = e.Chunk.singleton(issue)
        chain = e.Blockchain(prefix)
        expected = e.Chunk.from_transactions((issue, update, spend))
        for start in (prefix, chain):
            with patch.object(e, "_scan", wraps=e._scan) as scan:
                result = start.extend(iter((update, spend)))
                self.assertEqual(scan.call_count, 1)
                self.assertEqual(len(scan.call_args.args[0]), 3)
            self.assertEqual(result if start is prefix else result.chunk, expected)
            self.assertEqual(start.extend([]), start)
            late = e.Transaction(outputs=(e.Output(e.position(), p),))
            with self.assertRaisesRegex(e.ValidationError, "lifetime"):
                start.extend((update, late))
            with self.assertRaisesRegex(e.ValidationError, "lifetime"):
                start.then(e.Chunk.from_transactions((update, late)))
            with self.assertRaises(e.ValidationError):
                start.extend((update, spend, spend))
            with self.assertRaises(TypeError):
                start.extend([None])
        with self.assertRaisesRegex(e.ValidationError, "unresolved"):
            chain.extend((spend,))
        self.assertEqual(prefix.utxos, issue.outputs)

    def test_an_independent_operation_rechecks_the_original_data(self):
        # A frozen record may contain a list. Never reuse an earlier decision
        # about a different payload snapshot across two public operations.
        p = e.position()
        datum = [7]
        issue = e.Transaction(outputs=(e.Output(p, datum, e.Val(lambda d, c: d == [7])),))
        spend = e.Transaction(inputs=(e.Input(p),))
        history = e.Chunk.from_transactions((issue, spend))
        chain = e.Blockchain(history)
        self.assertTrue(e.is_chunk(history))
        self.assertTrue(e.is_blockchain(chain))
        datum.clear()
        self.assertFalse(e.is_chunk(history))
        self.assertFalse(e.is_blockchain(chain))
        self.assertEqual(e.is_blockchain(chain), e.is_blockchain(history))
        with self.assertRaises(e.ValidationError):
            history.extend(())

    def test_one_scan_per_operation_even_for_split_and_blockchain_extension(self):
        rows = [e.Transaction()] * 3
        history = e.Chunk.from_transactions(rows)
        chain = e.Blockchain(history)
        for inspect in (
            lambda: e.reverse_txs_of(history),
            lambda: e.is_chunk(history), lambda: e.is_blockchain(history),
            lambda: e.is_blockchain(chain),
            lambda: history.boundary, lambda: history.split_at(1),
            lambda: history.uncons(), lambda: e.chunk_take_end(2, history),
            lambda: e.chunk_to_hd_hd_tl(history), lambda: history.append(rows[0]),
            lambda: chain.append(rows[0]), lambda: chain.then(history),
        ):
            with self.subTest(line=inspect.__code__.co_firstlineno):
                with patch.object(e, "_scan", wraps=e._scan) as scan:
                    inspect()
                    self.assertEqual(scan.call_count, 1)

    def test_one_opening_for_validation_or_projection(self):
        history = demo.example_ch21()
        with patch.object(Nom, "open", autospec=True, side_effect=Nom.open) as opened:
            self.assertTrue(e.is_chunk(history))
            opened.assert_called_once_with(history.transactions)
            for inspect in (lambda h: h.utxis, lambda h: h.utxos, e.Chunk.uncons):
                opened.reset_mock()
                inspect(history)
                opened.assert_called_once_with(history.transactions)

    def test_predicate_runs_once_per_link_and_operation(self):
        calls = []
        p = e.position()

        def check(datum, context):
            calls.append(context.focus.redeemer)
            return context.focus.redeemer == datum

        issue = e.Transaction(outputs=(e.Output(p, 7, e.Val(check)),))
        spend = e.Transaction((e.Input(p, 7),))
        history = e.Chunk.from_transactions((issue, spend, e.Transaction()))
        self.assertEqual(calls, [7])
        for operation in (lambda: history.split_at(2), lambda: history.boundary.open(),
                          lambda: e.Blockchain(e.Chunk.empty()).then(history)):
            calls.clear()
            operation()
            self.assertEqual(calls, [7])
