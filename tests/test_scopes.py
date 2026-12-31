"""Check that private names stay private when a scope is opened or renamed."""

if __name__ == "__main__":
    from pathlib import Path
    from runpy import run_path
    helper = Path(__file__).resolve().with_name("_direct.py")
    if not helper.is_file():
        raise SystemExit(f"No tests ran. Incomplete source tree. Restore {helper}.")
    run = run_path(str(helper))["run"]
    raise SystemExit(run(__file__, __doc__))

from dataclasses import dataclass
from itertools import product
import unittest

from nominal_sets import Abs, Name, Nom, alpha_eq, support, swap, unify
from nominal_sets.debruijn import Index, Scope


@dataclass(frozen=True)
class Pair:
    left: object
    right: object


def list_shapes(size, prefix=(), distinct=0):
    """Number names by first occurrence and mark each one local or free."""
    if len(prefix) == size:
        for flags in product((False, True), repeat=distinct):
            yield prefix, flags
        return
    for i in range(distinct + 1):
        yield from list_shapes(size, prefix + (i,), max(distinct, i + 1))


def examples(size):
    for shape in list_shapes(size):
        indices, local = shape
        names = [Name() for _ in local]
        bound = tuple(n for n, flag in zip(names, local) if flag)
        yield shape, Nom(bound, [names[i] for i in indices])


class ScopeTests(unittest.TestCase):
    def assert_match(self, left, right):
        for source, target in ((left, right), (right, left)):
            p = unify(source, target)
            self.assertIsNotNone(p)
            self.assertTrue(alpha_eq(p.apply(source), target))
            self.assertEqual({p.apply(n) for n in support(source)}, support(target))

    def assert_no_match(self, left, right):
        self.assertIsNone(unify(left, right))
        self.assertIsNone(unify(right, left))
        self.assertFalse(alpha_eq(left, right))

    def test_scoped_lists_exhaustively(self):
        # For one scope, permutation equivalence is exactly agreement on
        # repeated references and the local/free bit of each distinct name.
        # Generate both sides independently so all their free names differ.
        comparisons = 0
        for size in range(5):
            for (a, x), (b, y) in product(examples(size), examples(size)):
                comparisons += 1
                p = unify(x, y)
                self.assertEqual(p is not None, a == b, (a, b))
                if p is not None:
                    self.assertTrue(alpha_eq(p.apply(x), y), (a, b))
                    self.assertEqual(alpha_eq(x, y), all(a[1]), a)
        self.assertEqual(comparisons, 9361)

    def test_scope_order_and_vacuous_names(self):
        a, b, c, d, e = (Name() for _ in range(5))
        left = Nom((a, b, e), (a, b, a))
        right = Nom((d, c), (c, d, c))
        self.assertEqual(left, right)
        self.assert_match(left, right)
        self.assert_no_match(left, Nom((d, c), (c, d, d)))

    def test_independent_openings_preserve_internal_sharing(self):
        x, y, z = Name(), Name(), Name()
        term = Nom((x, y), [x, y, z, x])
        first, body = term.open()
        second, _ = term.open()
        self.assertTrue(set(first).isdisjoint(second))
        self.assertEqual(set(first), set(body) - {z})
        self.assertEqual(body[0], body[3])
        self.assertNotEqual(body[0], body[1])
        self.assertEqual(body[2], z)
        self.assertEqual(support(term), frozenset({z}))
        self.assertEqual(Nom(first, body), term)

    def test_open_at_avoids_capture(self):
        x, y, z = Name("x"), Name("y"), Name("z")
        term = Abs(x, (x, y, Abs(z, (x, z))))
        with self.assertRaises(ValueError):
            term.open_at(y)
        # z is bound inside the body. Opening at z must keep the two
        # occurrences in the innermost pair distinct.
        w = Name("w")
        self.assertTrue(alpha_eq(term.open_at(z), (z, y, Abs(w, (z, w)))))
        fresh, body = term.open()
        self.assertNotIn(fresh, (x, y, z))
        self.assertEqual(Abs(fresh, body), term)

    def test_shadowing_is_lexical(self):
        x, y, z = Name("x"), Name("y"), Name("z")
        left = Abs(x, (x, Abs(x, x), x))
        right = Abs(y, (y, Abs(z, z), y))
        self.assertEqual(left, right)
        self.assert_match(left, right)
        self.assert_no_match(left, Abs(y, (y, Abs(z, y), y)))

    def test_special_forms_reject_subclasses_before_fields_can_be_lost(self):
        for base in (Name, Abs, Nom, Index, Scope):
            with self.subTest(base=base), self.assertRaisesRegex(TypeError, "frozen dataclass"):
                class Tagged(base):
                    note: Name

        class Mixin:
            def __init_subclass__(cls):
                pass  # Does not forward the hook to the next base.

        with self.assertRaisesRegex(TypeError, "Abs"):
            class Mixed(Mixin, Abs):
                pass

    def test_positional_patterns_cannot_expose_stored_names(self):
        x = Name()
        for term in (Abs(x, x), Nom([x], x)):
            with self.subTest(term=term), self.assertRaises(TypeError):
                match term:
                    case Abs(_, _) | Nom(_, _):
                        self.fail("A positional pattern bypassed open()")

    def test_same_name_can_be_free_outside_its_scope(self):
        x, y, z = Name(), Name(), Name()
        left = Pair(Abs(x, x), x)
        right = Pair(Abs(y, y), z)
        self.assertEqual(support(left), frozenset({x}))
        self.assertFalse(alpha_eq(left, right))
        self.assert_match(left, right)
        self.assert_no_match(left, Pair(Abs(y, z), z))

    def test_support_traverses_shared_records_with_their_local_scopes(self):
        a, b, c = Name(), Name(), Name(sort="type")
        shared = {"z": (a, c), "a": [b, c], "ignored": None}
        body = Pair(Nom((a, b), shared), Abs(b, shared))
        self.assertEqual(support(body), {a, c})
        self.assertEqual(support(Abs(a, body)), {c})
        self.assertEqual(support(Nom((c, a), body)), set())
        self.assertEqual(support((body, shared)), {a, b, c})

    def test_support_validates_every_branch(self):
        x = Name()
        with self.assertRaises(ValueError):
            support(Abs(x, (x, x, {"bad": float("nan")})))
        with self.assertRaises(TypeError):
            support(Nom((x,), {"ok": x, 1: None}))
        cycle = {}
        cycle["loop"] = Abs(x, cycle)
        with self.assertRaises(ValueError):
            support(cycle)

    def test_nested_scope_depth_matters(self):
        a, b, x, y = (Name() for _ in range(4))
        left = Nom((a,), Abs(b, (a, b)))
        self.assert_match(left, Nom((x,), Abs(y, (x, y))))
        self.assert_no_match(left, Nom((x,), Abs(y, (y, x))))

    def test_renaming_into_a_binder_keeps_the_result_free(self):
        x, y, z = Name(), Name(), Name()
        left = Abs(x, (x, y))
        right = Abs(z, (z, x))
        self.assert_match(left, right)
        self.assertEqual(swap(left, x, y), right)

    def test_free_mapping_is_injective_across_sibling_scopes(self):
        a, b, c, d = (Name() for _ in range(4))
        x = Pair(Abs(a, (a, c)), Abs(b, (b, c)))
        y = Pair(Abs(a, (a, d)), Abs(b, (b, d)))
        self.assert_match(x, y)
        self.assert_no_match(x, Pair(x.left, y.right))

    def test_permutation_does_not_collapse_the_end_of_a_chain(self):
        a, b, c = Name(), Name(), Name()
        p = unify((a, b), (b, c))
        self.assertIsNotNone(p)
        self.assertEqual(p.apply((a, b)), (b, c))
        self.assertEqual(len(set(p.apply((a, b, c)))), 3)
        self.assert_no_match((a, b), (a, a))

    def test_sorts_and_non_name_leaves(self):
        x, y = Name("x", sort="term"), Name("x", sort="type")
        self.assert_no_match(x, y)
        self.assert_no_match(Abs(x, x), Abs(y, y))
        self.assert_no_match(Nom((x,), x), Nom((y,), y))
        self.assert_no_match(Abs(x, (x, 1)), Abs(x, (x, 2)))
        self.assert_no_match([x], (x,))
