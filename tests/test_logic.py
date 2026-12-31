"""Check queries about names, including sets with infinitely many answers."""

if __name__ == "__main__":
    from pathlib import Path
    from runpy import run_path
    helper = Path(__file__).resolve().with_name("_direct.py")
    if not helper.is_file():
        raise SystemExit(f"No tests ran. Incomplete source tree. Restore {helper}.")
    run = run_path(str(helper))["run"]
    raise SystemExit(run(__file__, __doc__))

import unittest

from nominal_sets import Name, closure, equivariant, supported
from nominal_sets import logic as q


class LogicTests(unittest.TestCase):
    def test_empty_and_universal(self):
        for value in (True, False):
            query = equivariant(lambda x: value)
            result = q.answers(query)
            self.assertEqual(result, q.Answers("default", value, frozenset()))
            self.assertEqual(Name() in result, value)
            self.assertEqual(result.witness() is not None, value)
            self.assertEqual(q.for_fresh(query), value)
            self.assertEqual(q.exists(query), value)
            self.assertEqual(q.forall(query), value)

    def test_same_hint_and_other_sorts(self):
        a = Name("guest", sort="handle")
        b = Name("guest", sort="room")
        predicate = closure(lambda taken, x: x not in taken, (a, b))
        result = q.answers(predicate, sort="handle")
        self.assertEqual(result.exceptions, {a})
        self.assertIn(a.fresh(), result)
        self.assertNotIn(a, result)
        self.assertNotIn(b.fresh(), result)
        self.assertNotIn("guest", result)
        self.assertEqual(result.witness().sort, "handle")

    def test_one_probe_per_relevant_identity_and_one_fresh(self):
        a, b, unused = Name(), Name(), Name(sort="other")
        seen = []

        def probe(x):
            seen.append(x)
            return x != a

        predicate = supported(probe, a, b, unused)
        result = q.answers(predicate)
        self.assertEqual(len(seen), 3)
        self.assertEqual(len(set(seen)), 3)
        self.assertEqual(set(seen) & {a, b, unused}, {a, b})
        self.assertEqual(result.exceptions, {a})
        for operation in (q.for_fresh, q.exists):
            seen.clear()
            self.assertTrue(operation(predicate))
            self.assertEqual(len(seen), 1)
            self.assertNotIn(seen[0], {a, b, unused})

    def test_invalid_predicates_and_sorts(self):
        for operation in (q.exists, q.forall, q.for_fresh, q.answers):
            with self.subTest(operation=operation):
                # A raw Python predicate gives no information about support.
                with self.assertRaisesRegex(TypeError, "supported"):
                    operation(lambda x: True)
                with self.assertRaisesRegex(TypeError, "predicate"):
                    operation(3)
                with self.assertRaisesRegex(TypeError, "bool"):
                    operation(equivariant(lambda x: 1))
                with self.assertRaises(TypeError):
                    operation(equivariant(lambda x: True), sort=None)
                with self.assertRaises(ValueError):
                    operation(equivariant(lambda x: True), sort="")

        a = Name(sort="account")
        query = equivariant(lambda x: x == a, sort="role")
        self.assertFalse(q.exists(query, sort="role"))
        with self.assertRaisesRegex(TypeError, "supported"):
            q.exists(query, sort="account")

    def test_explicit_answers_check_their_invariants(self):
        with self.assertRaisesRegex(TypeError, "frozenset"):
            q.Answers("default", False, {Name()})
        with self.assertRaisesRegex(TypeError, "Name"):
            q.Answers("default", False, frozenset({"x"}))
        with self.assertRaisesRegex(TypeError, "sort"):
            q.Answers("other", False, frozenset({Name()}))
        with self.assertRaises(TypeError):
            q.Answers("default", 1, frozenset())

    def test_predicate_errors_are_visible(self):
        def faulty(x):
            raise RuntimeError("incomplete predicate")

        with self.assertRaisesRegex(RuntimeError, "incomplete predicate"):
            q.exists(equivariant(faulty))
