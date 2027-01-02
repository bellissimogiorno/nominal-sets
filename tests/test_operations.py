"""Check public operations against rules adapted from the Haskell package."""

if __name__ == "__main__":
    from pathlib import Path
    from runpy import run_path
    helper = Path(__file__).resolve().with_name("_direct.py")
    if not helper.is_file():
        raise SystemExit(f"No tests ran. Incomplete source tree. Restore {helper}.")
    run = run_path(str(helper))["run"]
    raise SystemExit(run(__file__, __doc__))

from dataclasses import dataclass
import unittest
from unittest.mock import patch

from nominal_sets import (
    Abs, CaptureError, Name, Nom, _tree, abs_to_nom, apart, freshen, fuse,
    nom_to_abs, rewrite, substitute, support, swap, unfuse,
)


class BindingOperations(unittest.TestCase):
    def test_recogniser_can_select_a_sequence_or_its_scalar_child(self):
        x, y = Name(), Name()
        marker = ("variable", x)
        source = [marker, [[1, marker]], Abs(x, [1, marker])]

        def variable(node):
            return x if node is marker or type(node) is int else None

        result = substitute(source, x, y, variable=variable)
        self.assertEqual(result, [y, [[y, y]], Abs(x, [1, marker])])

    def test_abs_restores_a_shadowed_nom_slot(self):
        x, y, z, a, b, c = (Name() for _ in range(6))
        original = Nom((x, y), (y, Abs(x, (x, y)), x, y))
        # y has already claimed slot zero before x enters the inner scope.
        self.assertEqual(original, Nom((b, a), (a, Abs(c, (c, a)), b, a)))
        self.assertNotEqual(original, Nom((b, a), (a, Abs(c, (b, a)), b, a)))
        self.assertEqual(swap(original, x, z)._names, (z, y))

    def test_substitution_restores_a_fresh_outer_spelling(self):
        x, y, a, b = (Name() for _ in range(4))
        shared = [x, y]
        original = Abs(x, (Abs(x, shared), shared))
        result = substitute(original, y, x)
        inner, outer = result.open_at(a)
        self.assertEqual(inner.open_at(b), [b, x])
        self.assertEqual(outer, [a, x])
        self.assertEqual(shared, [x, y])

    def test_a_rule_accidentally_introduces_a_cycle(self):
        original = []
        def append_self(items):
            # Guard the test itself against an unbounded traversal.
            if items:
                self.fail("the walker followed a back edge")
            items.append(items)
            return NotImplemented
        self.assertRaisesRegex(ValueError, "cyclic", rewrite, original, list, append_self)
        self.assertEqual(original, [])

    def test_failed_rule_uses_just_the_prepared_copy(self):
        @dataclass(frozen=True)
        class Item:
            values: list

        tree = Abs.fresh(lambda x: Item([x, 1]))
        with patch.object(_tree, "_rebuild_record", wraps=_tree._rebuild_record) as rebuild:
            result = rewrite(tree, int, lambda _: NotImplemented)
        self.assertEqual(rebuild.call_count, 1)
        self.assertEqual(result, tree)
        self.assertIsNot(result._body.values, tree._body.values)

    def test_fusion_does_not_capture_either_free_name(self):
        x, y, z = Name(), Name(), Name()
        left, right = Abs(x, [x, y]), Abs(y, [x, y])
        together = fuse(left, right)
        self.assertEqual(together.open_at(z), ([z, y], [x, z]))
        self.assertEqual(unfuse(together), (left, right))

    def test_fusion_requires_matching_sorts_even_for_constants(self):
        with self.assertRaisesRegex(ValueError, "sort"):
            fuse(Abs(Name(sort="type"), 0), Abs(Name(sort="term"), 1))

    def test_conversions_check_pair_shape(self):
        x = Name()
        for body in ([x, 1], (x,), (x, 1, 2), 0):
            with self.subTest(body=body), self.assertRaisesRegex(TypeError, "pair"):
                unfuse(Abs(x, body))
            with self.subTest(body=body), self.assertRaisesRegex(TypeError, "pair"):
                nom_to_abs(Nom((x,), body))
        self.assertRaisesRegex(TypeError, "Name", nom_to_abs, Nom((x,), (42, x)))

    def test_conversions_identify_the_expected_binder_before_opening(self):
        x = Name()
        pair = (x, x)
        for wrong in (pair, Nom((x,), pair)):
            self.assertRaisesRegex(TypeError, "expects an Abs", abs_to_nom, wrong)
            self.assertRaisesRegex(TypeError, "expects an Abs", unfuse, wrong)
        for wrong in (pair, Abs(x, pair)):
            self.assertRaisesRegex(TypeError, "expects a Nom", nom_to_abs, wrong)

    def test_conversion_cannot_change_which_names_are_public(self):
        x, y = Name(), Name()
        self.assertRaises(CaptureError, nom_to_abs, Nom.pure((x, x)))
        self.assertRaises(CaptureError, nom_to_abs, Nom((x, y), (x, (y, x))))
        scope = Nom((y, x), (x, (Abs(y, y), x)))
        self.assertEqual(abs_to_nom(nom_to_abs(scope)), scope)

    def test_freshening_visits_canonical_fields_and_skips_shadowed_names(self):
        x, y = Name(sort="type"), Name(sort="term")
        original = {"z": y, "a": [Abs(y, (y, x)), x]}
        # A key for the entire value would retain a tuple per occurrence.
        # The freshening pass only needs to keep the distinct names.
        with patch.object(_tree, "_describe", side_effect=AssertionError("unexpected structural key")):
            scope = freshen(original)
        (a, b), copy = scope.open()
        self.assertTrue(apart(original, copy))
        self.assertEqual((a.sort, b.sort), ("type", "term"))
        self.assertEqual(copy, {"z": b, "a": [Abs(y, (y, a)), a]})
        self.assertEqual(support(scope), set())
        self.assertEqual(freshen(42).release(), 42)


@dataclass(frozen=True)
class Tagged:
    tag: int
    payload: object


class ScalarRewrite(unittest.TestCase):
    def test_exact_scalar_types_and_binding(self):
        x = Name("x")
        value = Nom((x,), Tagged(3, {"x": [True, 3, Abs(x, (x, "x"))]}))
        result = rewrite(value, int, lambda n: n + 1)
        self.assertEqual(result, Nom((x,), Tagged(4, {"x": [True, 4, Abs(x, (x, "x"))]})))
        (local,), tagged = rewrite(value, str, str.upper).open()
        self.assertEqual(local.hint, "x")
        self.assertEqual(tagged, Tagged(3, {"x": [True, 3, Abs(x, (x, "X"))]}))

    def test_rewrite_cannot_inject_names_or_change_types(self):
        x = Name()
        for value in (x, True, 1.0, [1]):
            with self.subTest(value=value), self.assertRaisesRegex(TypeError, "type"):
                rewrite(Abs(x, 1), int, lambda _: value)
        self.assertRaisesRegex(TypeError, "type", rewrite, (), (), lambda _: x)
        self.assertRaisesRegex(TypeError, "callable", rewrite, (), int, None)
        self.assertRaisesRegex(ValueError, "NaN", rewrite, 1.0, float, lambda _: float("nan"))

    def test_rewrite_rejects_cycles_but_allows_shared_subtrees(self):
        shared = [2]
        self.assertEqual(rewrite((shared, shared), int, lambda n: n * 2), ([4], [4]))
        self.assertEqual(shared, [2])
        shared.append(shared)
        self.assertRaisesRegex(ValueError, "cyclic", rewrite, shared, int, lambda n: 0)
