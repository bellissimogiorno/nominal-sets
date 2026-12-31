"""Check nested functions, rules for renaming data and common first-use mistakes."""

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

from nominal_sets import (
    Abs, CaptureError, Labelled, Name, Nom, OrbitMap, Permutation, alpha_eq,
    closure, equivariant, free_counts, substitute, substitute_many, support, supported, swap,
)


class PartialApplications(TestCase):
    def test_callable_records_are_data_but_their_classes_are_code(self):
        @dataclass(frozen=True)
        class Pair:
            first: object

            def __call__(self, second):
                return self.first, second

        x, y, z = Name(), Name(), Name()
        build = closure(Pair, x)
        self.assertEqual(support(build), {x})
        fn = closure(build(), y)
        self.assertEqual(support(fn), {x, y})
        self.assertTrue(alpha_eq(swap(fn, x, z), closure(Pair(z), y)))
        self.assertEqual(Abs(x, fn).instantiate(42)(), (42, y))

    def test_nested_closure_keeps_both_environments(self):
        x, y, z = Name(), Name(), Name()
        code = lambda a, b, *, value: (a, b, value)
        fn = closure(closure(code, [x]), y)

        self.assertEqual(support(fn), {x, y})
        self.assertEqual(swap(fn, x, z)(value=x), ([z], y, x))
        self.assertEqual(Abs(x, fn).instantiate(42)(value=x), ([42], y, x))
        self.assertTrue(alpha_eq(Abs(x, fn), Abs(z, closure(closure(code, [z]), y))))
        with self.assertRaises(CaptureError):
            Nom((x,), fn).release()
        with self.assertRaisesRegex(ValueError, "free name"):
            OrbitMap([(y, fn)])

    def test_declared_support_remains_visible_and_injective(self):
        x, y, z = Name(), Name(), Name()
        pair = supported(lambda data, arg: (x, y, data, arg), x, y)
        fn = closure(pair, x)
        self.assertEqual(free_counts(fn), {x: 2, y: 1})
        self.assertEqual(substitute(fn, x, z)(x), (z, y, z, x))
        self.assertTrue(alpha_eq(swap(fn, x, z), closure(swap(pair, x, z), z)))
        with self.assertRaisesRegex(ValueError, "merge"):
            substitute(fn, x, y)
        with self.assertRaisesRegex(TypeError, "closure"):
            Abs(x, fn).instantiate(0)

    def test_conjugation_stops_at_the_correct_capture_group(self):
        x, y = Name(), Name()
        z = Name(sort="other")
        code = equivariant(lambda a, b, arg: (x, a, b, arg), sort="other")
        fn = closure(swap(closure(code, x), x, y), z)
        # The caller's x is public. The inner capture and code both moved to y.
        self.assertEqual(fn(x), (y, y, z, x))
        self.assertEqual(support(fn, sort="other"), {z})
        with self.assertRaisesRegex(TypeError, "opaque"):
            support(fn)
        fresh, opened = Abs(y, fn).open()
        self.assertEqual(opened(y), (fresh, fresh, z, y))

    def test_captures_at_both_ends_of_a_long_chain(self):
        x = Name()
        fn = closure(lambda *args: args, x)
        for i in range(1500):
            fn = closure(fn, i)
        fn = closure(fn, x)
        self.assertEqual(free_counts(fn), {x: 2})
        self.assertEqual(Abs(x, fn).instantiate(7)(x), (7, *range(1500), 7, x))


class OrbitRules(TestCase):
    def test_read_mapping_values_even_for_keys_that_look_like_pairs(self):
        x, y = Name(), Name()
        table = OrbitMap({(x, x): 42, "ab": 7, "other": False})
        self.assertEqual(table[y, y], 42)
        self.assertEqual(table["ab"], 7)
        self.assertIs(table["other"], False)
        self.assertNotIn(x, table)
        self.assertEqual(OrbitMap(table.items()), table)
        with self.assertRaisesRegex(TypeError, "table.items"):
            OrbitMap(table)

    def test_mapping_and_pairs_both_check_result_support(self):
        x, y = Name(), Name()
        with self.assertRaisesRegex(ValueError, "absent"):
            OrbitMap({(x, x): y})


class InputMistakes(TestCase):
    def test_diagnostics_explain_how_to_supply_a_name(self):
        x = Name()
        with self.assertRaisesRegex(TypeError, "reuse"):
            Abs("x", x)
        with self.assertRaisesRegex(TypeError, "name field"):
            substitute(x, Labelled(x, []), 0)
        with self.assertRaisesRegex(TypeError, "collection"):
            Nom(x, x)
        with self.assertRaisesRegex(TypeError, "pairs"):
            support({x: 0})
        with self.assertRaisesRegex(ValueError, "from_partial"):
            Permutation({x: Name()})

    def test_wrong_target_is_identified_before_hashing_it(self):
        x = Name()
        with self.assertRaisesRegex(TypeError, "Name, got list"):
            Permutation.from_partial({x: []})
        with self.assertRaisesRegex(TypeError, "Name, got list"):
            Permutation.swap(x, [])

    def test_repeated_sources_are_not_silently_overwritten(self):
        x, y = Name(), Name()
        pairs = [(x, y), (x, x)]
        for constructor in (Permutation, Permutation.from_partial):
            with self.assertRaisesRegex(TypeError, "mapping"):
                constructor(pairs)
        for changes in (pairs, None):
            with self.assertRaisesRegex(TypeError, "mapping"):
                substitute_many(x, changes)
