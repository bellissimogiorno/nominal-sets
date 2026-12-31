"""Check conversion between named variables and numbered slots under binders."""

if __name__ == "__main__":
    from pathlib import Path
    from runpy import run_path
    helper = Path(__file__).resolve().with_name("_direct.py")
    if not helper.is_file():
        raise SystemExit(f"No tests ran. Incomplete source tree. Restore {helper}.")
    run = run_path(str(helper))["run"]
    raise SystemExit(run(__file__, __doc__))

from dataclasses import dataclass
from unittest import TestCase

from nominal_sets import Abs, Name, Nom, alpha_eq
from nominal_sets.debruijn import Index, Scope, decode, encode, loose, strengthen, subst_under, weaken


@dataclass(frozen=True)
class Field:
    domain: object
    body: object


class DeBruijnTests(TestCase):
    def test_single_variables_use_the_same_context_as_embedded_ones(self):
        x, y = Name("x"), Name("y")
        context = [y, x]
        self.assertEqual(encode(x, context), Index(1))
        self.assertIs(decode(Index(1), context), x)
        self.assertEqual(decode([Index(1)], context), [x])
        with self.assertRaisesRegex(ValueError, "Unbound index 2"):
            decode(Index(2), context)
        with self.assertRaisesRegex(ValueError, "Duplicate context"):
            encode(x, [x, x])

    def test_only_a_scope_adds_a_slot(self):
        a, x, h = Name("a", "type"), Name("x", "term"), Name("x", "proof")
        value = Field(a, Abs(x, Field((a, x), Abs(h, {"z": [a, x, h], "a": 0}))))
        body = Scope({"z": [Index(2), Index(1), Index(0)], "a": 0}, "proof")
        expected = Field(Index(0), Scope(Field((Index(1), Index(0)), body), "term"))
        tree = encode(value, [a])
        self.assertEqual(tree, expected)
        record = {"z": a, "a": Abs(x, x)}
        self.assertEqual(list(encode(record, [a])), list(record))
        self.assertEqual(loose(tree), 1)
        self.assertEqual(decode(tree, [a]), value)

    def test_shadowing_restores_siblings_and_a_shared_node_has_two_meanings(self):
        x, y = Name("x"), Name("x")
        shared = (x, y)
        value = (Abs(x, (Abs(x, shared), shared)), shared)
        tree = (Scope((Scope((Index(0), Index(2))), (Index(0), Index(1)))),
                (Index(1), Index(0)))
        self.assertEqual(encode(value, [y, x]), tree)
        self.assertEqual(decode(tree, [y, x]), value)

    def test_weaken_and_strengthen_distinguish_internal_slots(self):
        tree = Scope((Index(0), Index(4), Scope(Index(1))))
        shifted = Scope((Index(0), Index(5), Scope(Index(1))))
        self.assertEqual(loose(tree), 4)
        self.assertEqual(weaken(tree), shifted)
        self.assertEqual(strengthen(shifted), tree)
        self.assertIsNone(strengthen(None))
        with self.assertRaises(ValueError):
            strengthen(Scope(Field(Index(1), "erased")))

    def test_substitution_skips_newer_slots_and_closes_older_slots(self):
        # Inside the body, #0 is local, #1 is a newer context entry,
        # #2 is the target, and #3 moves down when the target disappears.
        tree = Scope(tuple(Index(i) for i in range(4)), "proof")
        arg = Scope((Index(0), Index(1)), "term")
        lifted = Scope((Index(0), Index(3)), "term")
        expected = Scope((Index(0), Index(1), lifted, Index(2)), "proof")
        self.assertEqual(subst_under(tree, 1, arg), expected)
        self.assertEqual(subst_under(tree, 5, arg), tree)
        # A root index can also be newer than, equal to or older than the slot.
        newer = Index(0)
        self.assertIs(subst_under(newer, 1, arg), newer)
        self.assertIs(subst_under(Index(0), 0, arg), arg)
        self.assertEqual(subst_under(Index(2), 1, arg), Index(1))
        self.assertIsNone(subst_under(Index(0), 0, None))

    def test_reuse_untouched_fields_but_rebuild_the_changed_branch(self):
        x = Name()
        unchanged = Field(["constant"], 0)
        changed = {"slot": x}
        left, right = encode([(unchanged, changed)] * 2, [x])
        self.assertIs(left, right)
        self.assertIs(left[0], unchanged)
        self.assertEqual(left[1], {"slot": Index(0)})
        self.assertIs(changed["slot"], x)

    def test_shared_pairs_remain_compact_in_both_directions(self):
        x, y = Name(), Name()
        value = (x, y)
        for _ in range(1200):
            value = (value, value)
        source = Abs(x, value)
        tree = encode(source, [y])
        self.assertEqual(loose(tree), 1)
        self.assertTrue(alpha_eq(decode(strengthen(weaken(tree)), [y]), source))
        rewritten = subst_under(tree, 0, Index(1))
        self.assertEqual(loose(rewritten), 2)
        self.assertTrue(alpha_eq(decode(rewritten, [Name(), y]), source))

    def test_open_argument_is_lifted_once_per_cutoff(self):
        arg = [Index(0)]
        outer, deeper, sibling = subst_under(
            ([Index(1)] * 20, Scope(Index(2)), Scope(Index(2))), 1, arg)
        self.assertEqual(outer[0], [Index(1)])
        self.assertTrue(all(x is outer[0] for x in outer))
        self.assertIs(deeper.body, sibling.body)
        self.assertEqual(sibling.body, [Index(2)])
        self.assertEqual(arg, [Index(0)])

    def test_a_closed_argument_needs_no_lifting_at_any_depth(self):
        closed = Scope((Index(0), "constant"))
        roots, deeper = subst_under(([Index(1)] * 100, Scope(Index(2))), 1, closed)
        self.assertTrue(all(item is closed for item in roots))
        self.assertIs(deeper.body, closed)

    def test_reject_wrong_context_or_missing_name(self):
        x = Name("x")
        for translate in (encode, decode):
            with self.assertRaises(ValueError):
                translate("constant", [x, x])
            for invalid in ([x, "x"], {x}, "x"):
                with self.assertRaises(TypeError):
                    translate("constant", invalid)
        with self.assertRaises(ValueError):
            encode(x, [x.fresh()])
        with self.assertRaises(ValueError):
            decode([Scope(Index(0)), Index(0)])
        with self.assertRaises(ValueError):
            decode(Scope(Index(2)), [x])

    def test_reject_mixed_representations_and_nom(self):
        x = Name()
        for raw in (Index(0), Scope("constant")):
            with self.assertRaisesRegex(TypeError, "Name or Abs"):
                encode(Abs(x, [raw]))
        for node in (x, Abs(x, x)):
            for operation in (decode, loose, weaken, strengthen):
                with self.subTest(node=node, operation=operation):
                    with self.assertRaisesRegex(TypeError, "Index or Scope"):
                        operation(Scope([node]))
        for operation in (encode, decode, loose, weaken, strengthen):
            with self.assertRaisesRegex(TypeError, "Nom is unordered"):
                operation([Nom([x], x)])
        # Even an unused replacement must be valid indexed syntax.
        with self.assertRaises(TypeError):
            subst_under("closed", 0, x)

    def test_reject_invalid_slot_counts_and_sorts(self):
        for operation in (Index, lambda n: weaken(Index(0), n),
                          lambda n: subst_under(Index(0), n, "arg")):
            with self.assertRaises(ValueError):
                operation(-1)
            for value in (True, 1.5, "1"):
                with self.assertRaises(TypeError):
                    operation(value)
        with self.assertRaises(TypeError):
            Scope(0, None)
        with self.assertRaises(ValueError):
            Scope(0, "")

    def test_reject_unsupported_shapes_and_cycles(self):
        @dataclass
        class Mutable:
            body: object

        cycle = []
        cycle.append(Field(0, cycle))
        for operation in (encode, decode, loose, weaken, strengthen):
            with self.assertRaises(ValueError):
                operation(cycle)
            for unsupported in ({0: 1}, {1}, Mutable(0), lambda: 0):
                with self.assertRaises(TypeError):
                    operation(unsupported)
        with self.assertRaises(ValueError):
            subst_under(Index(0), 0, cycle)

    def test_deep_trees(self):
        depth = 1600
        x, y, z = Name(), Name(), Name()
        value, expected = (x, y), (x, z)
        for _ in range(depth):
            value, expected = Abs(x, value), Abs(x, expected)
        tree = encode(value, [y, z])
        self.assertEqual(loose(tree), 1)
        self.assertTrue(alpha_eq(decode(strengthen(weaken(tree)), [y, z]), value))
        result = subst_under(tree, 0, Index(0))
        self.assertTrue(alpha_eq(decode(result, [z]), expected))
