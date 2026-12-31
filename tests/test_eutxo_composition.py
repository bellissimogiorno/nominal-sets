"""Check when transaction histories can be joined without losing private links."""

if __name__ == "__main__":
    from pathlib import Path
    from runpy import run_path
    helper = Path(__file__).resolve().with_name("_direct.py")
    if not helper.is_file():
        raise SystemExit(f"No tests ran. Incomplete source tree. Restore {helper}.")
    run = run_path(str(helper))["run"]
    raise SystemExit(run(__file__, __doc__))

import unittest

from nominal_sets import CaptureError, Nom, alpha_eq, support, swap
from nominal_sets import eutxo as e


def transfer(source, destination):
    return e.Transaction((e.Input(source),), (e.Output(destination),))


def closed_pair(p):
    return e.Chunk.from_transactions((
        e.Transaction(outputs=(e.Output(p),)),
        e.Transaction(inputs=(e.Input(p),)),
    ))


class CompositionTests(unittest.TestCase):
    def setUp(self):
        self.start, self.a, self.b, self.end = map(e.position, ("start", "a", "b", "end"))
        self.txs = (
            transfer(self.start, self.a),
            transfer(self.a, self.b),
            transfer(self.b, self.end),
        )
        self.whole = e.Chunk.from_transactions(self.txs)

    def test_time_order_and_partial_monoid_identity(self):
        empty = e.Chunk.empty()
        self.assertEqual(len(empty), 0)
        self.assertIsNone(empty.uncons())
        self.assertIsNone(e.chunk_tail(empty))
        self.assertTrue(e.is_prefix_chunk(Nom.pure(empty), self.whole))
        self.assertEqual(empty.then(self.whole), self.whole)
        self.assertEqual(self.whole.then(empty), self.whole)
        local, (last, middle, first) = self.whole.transactions.open()
        self.assertEqual(first.inputs[0].position, self.start)
        self.assertEqual(last.outputs[0].position, self.end)
        self.assertEqual(first.outputs[0].position, middle.inputs[0].position)
        self.assertEqual(middle.outputs[0].position, last.inputs[0].position)
        self.assertEqual(set(local), {middle.inputs[0].position, middle.outputs[0].position})

    def test_associativity_and_append_agree_for_linked_fragments(self):
        x, y, z = map(e.Chunk.singleton, self.txs)
        self.assertEqual(x.then(y).then(z), x.then(y.then(z)))
        self.assertEqual(x.then(y.then(z)), self.whole)
        self.assertEqual(x.append(self.txs[1]).append(self.txs[2]), self.whole)
        with self.assertRaises(e.ValidationError):
            y.then(x)
        self.assertEqual(support(self.whole), {self.start, self.end})
        self.assertEqual(self.whole.utxis, (e.Input(self.start),))
        self.assertEqual(self.whole.utxos, (e.Output(self.end),))
        self.assertTrue(e.is_chunk(self.whole))
        self.assertFalse(e.is_blockchain(self.whole))

    def test_alpha_equality_fixes_public_positions(self):
        fresh = e.position("a")
        renamed = e.Chunk.from_transactions((
            transfer(self.start, fresh), transfer(fresh, self.b), self.txs[2],
        ))
        self.assertEqual(self.whole, renamed)
        self.assertTrue(alpha_eq(self.whole, renamed))
        changed = swap(self.whole, self.start, e.position("start"))
        self.assertNotEqual(self.whole, changed)
        self.assertFalse(e.same_boundary(self.whole, changed))

    def test_reusing_a_fragment_freshens_its_private_links(self):
        c = closed_pair(self.a)
        double = c.then(c)
        self.assertTrue(e.is_blockchain(double))
        self.assertFalse(support(double))
        _, (spend2, issue2, spend1, issue1) = double.transactions.open()
        link1, link2 = issue1.outputs[0].position, issue2.outputs[0].position
        self.assertEqual(link1, spend1.inputs[0].position)
        self.assertEqual(link2, spend2.inputs[0].position)
        self.assertNotEqual(link1, link2)

    def test_old_private_name_cannot_satisfy_a_new_input(self):
        c = closed_pair(self.a)
        pending = e.Input(self.a)
        extended = c.append(e.Transaction(inputs=(pending,)))
        self.assertEqual(extended.utxis, (pending,))
        self.assertFalse(e.is_blockchain(extended))
        self.assertEqual(support(extended), {self.a})
        self.assertTrue(e.is_blockchain(c))

    def test_split_rejoin_and_prefix_at_every_cut(self):
        for n in range(len(self.whole) + 1):
            with self.subTest(n=n):
                split = self.whole.split_at(n)
                self.assertIsInstance(split, Nom)
                _, (older, newer) = split.open()
                self.assertEqual((len(older), len(newer)), (n, len(self.whole) - n))
                self.assertTrue(e.is_chunk(older))
                self.assertTrue(e.is_chunk(newer))
                self.assertTrue(e.is_prefix_chunk(split.map(lambda parts: parts[0]), self.whole))
                self.assertEqual(older.then(newer), self.whole)
                self.assertEqual(split.map(lambda parts: parts[0].then(parts[1])).release(),
                                 self.whole)

    def test_cuts_preserve_unused_locals_and_their_order(self):
        # In this three-row history a is spent in row two, b in row three.
        # The unused declaration must survive both cuts in its original slot.
        idle = e.position("idle")
        whole = e.Chunk(Nom((self.b, idle, self.a), self.txs[::-1]))
        names, (older, newer) = whole.split_at(1).open()
        self.assertEqual([n.hint for n in names], ["idle", "a"])
        self.assertIs(older.utxos[0].position, names[1])
        self.assertEqual(older.then(newer), whole)
        names, (last, older) = whole.uncons().open()
        self.assertEqual([n.hint for n in names], ["b", "idle"])
        self.assertIs(last.inputs[0].position, names[0])
        self.assertEqual(older.append(last), whole)

    def test_two_crossing_links_in_one_shared_scope(self):
        issue = e.Transaction(outputs=(e.Output(self.a), e.Output(self.b)))
        spend = e.Transaction(inputs=(e.Input(self.b), e.Input(self.a)))
        whole = e.Chunk.from_transactions((issue, spend))
        cut = whole.split_at(1)
        with self.assertRaises(CaptureError):
            cut.release()
        _, (older, newer) = cut.open()
        p, q = (o.position for o in older.utxos)
        self.assertNotEqual(p, q)
        self.assertEqual(tuple(i.position for i in newer.utxis), (q, p))
        self.assertFalse(support(cut))
        self.assertEqual(older.then(newer), whole)
        # Two separate openings cannot recover the shared connections.
        _, (_, other_newer) = cut.open()
        self.assertFalse(e.is_blockchain(older.then(other_newer)))

    def test_tail_requires_the_scope_of_the_exposed_connection(self):
        tail = e.chunk_tail(self.whole)
        self.assertTrue(e.is_prefix_chunk(tail, self.whole))
        wrong_start = swap(tail, self.start, e.position("start"))
        self.assertFalse(e.is_prefix_chunk(wrong_start, self.whole))
        _, opened = tail.open()
        self.assertFalse(e.is_prefix_chunk(Nom.pure(opened), self.whole))
        _, (head, older) = self.whole.uncons().open()
        self.assertEqual(older.append(head), self.whole)
        self.assertFalse(e.is_prefix_chunk(Nom.pure(self.whole), older))

    def test_a_validator_can_distinguish_equal_boundaries(self):
        # The same two endpoints can belong to one transaction or two.
        direct = e.Chunk.singleton(transfer(self.start, self.end))
        separate = e.Chunk.from_transactions((
            e.Transaction(inputs=(e.Input(self.start),)),
            e.Transaction(outputs=(e.Output(self.end),)),
        ))
        self.assertTrue(e.same_boundary(direct, separate))
        self.assertNotEqual(direct.utxcs, separate.utxcs)
        rule = e.Val(lambda datum, ctx: len(ctx.outputs) == 1)
        funding = e.Chunk.singleton(e.Transaction(outputs=(
            e.Output(self.start, validator=rule),
        )))
        self.assertTrue(e.is_blockchain(funding.then(direct)))
        with self.assertRaises(e.ValidationError):
            funding.then(separate)

    def test_boundary_equivalence_is_weaker_than_structural_equality(self):
        direct = e.Chunk.singleton(transfer(self.start, self.end))
        self.assertTrue(e.same_boundary(direct, self.whole))
        self.assertNotEqual(direct, self.whole)
        # Comparing only zipped pairs would ignore unmatched trailing entries.
        empty = e.Chunk.empty()
        for extra in (e.Transaction(inputs=(e.Input(self.a),)),
                      e.Transaction(outputs=(e.Output(self.a),))):
            chunk = e.Chunk.singleton(extra)
            self.assertFalse(e.same_boundary(empty, chunk))
            self.assertFalse(e.same_boundary(chunk, empty))
