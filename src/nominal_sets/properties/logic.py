"""Check that a finite search answers questions about infinitely many names.

Two additional names suffice for the binary model below. They let the model
distinguish two equal unseen names from two distinct unseen names.

Find test commands and coverage in ../../../docs/PROPERTIES.md
https://github.com/bellissimogiorno/nominal-sets/blob/main/docs/PROPERTIES.md

Follow the finite search in ../../../docs/LOGIC.md
https://github.com/bellissimogiorno/nominal-sets/blob/main/docs/LOGIC.md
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

from unittest import TestCase

from hypothesis import example, given, strategies as st

from nominal_sets import Name, closure, supported, swap
from nominal_sets import logic as q

from .strategies import atom_pool

_accounts = atom_pool(4, sort="account")
_roles = atom_pool(2, sort="role")
_pool = _accounts + _roles
_marked = st.lists(st.sampled_from(_pool), max_size=8)
_sort = st.sampled_from(("account", "role", "other"))


def _predicate(marked, default):
    return closure(lambda names, fallback, x: fallback != (x in names), tuple(marked), default)


class QuantifierLaws(TestCase):
    @given(_marked, st.booleans(), _sort)
    def test_answers_and_witnesses(self, marked, default, sort):
        """Every exceptional name is accounted for, including mixed sorts and duplicates."""
        predicate = _predicate(marked, default)
        result = q.answers(predicate, sort=sort)
        wanted = {x for x in marked if x.sort == sort}
        self.assertEqual(result.exceptions, wanted)
        self.assertEqual(result.cofinite, default)
        for x in (*_pool, Name(sort=sort)):
            self.assertEqual(x in result, x.sort == sort and predicate(x))
        witness = result.witness()
        self.assertEqual(witness is not None, default or bool(wanted))
        self.assertEqual(bool(result), witness is not None)
        if witness is not None:
            self.assertIn(witness, result)
            self.assertTrue(predicate(witness))
        self.assertEqual(q.exists(predicate, sort=sort), witness is not None)
        self.assertEqual(q.forall(predicate, sort=sort), default and not wanted)
        self.assertEqual(q.for_fresh(predicate, sort=sort), default)

    @given(_marked, st.booleans(), _sort)
    def test_complement_and_redundant_support(self, marked, default, sort):
        """Negating the query reverses the default and keeps the same exceptions."""
        predicate = _predicate(marked, default)
        # Supplying all the names is sound, even if the query ignores most.
        negated = supported(lambda x: not predicate(x), *_pool)
        result = q.answers(predicate, sort=sort)
        complement = q.answers(negated, sort=sort)
        self.assertEqual(complement.exceptions, result.exceptions)
        self.assertEqual(complement.cofinite, not result.cofinite)
        self.assertEqual(q.forall(negated, sort=sort), not q.exists(predicate, sort=sort))

    @given(_marked, st.booleans(), st.sampled_from(_accounts), st.sampled_from(_accounts))
    def test_renaming_transports_answers(self, marked, default, a, b):
        """Swapping two names transports exactly the matching exceptions."""
        predicate = _predicate(marked, default)
        original = q.answers(predicate, sort="account")
        moved = q.answers(swap(predicate, a, b), sort="account")
        image = {a: b, b: a}
        self.assertEqual(moved.cofinite, original.cofinite)
        self.assertEqual(moved.exceptions, {image.get(x, x) for x in original.exceptions})

    @given(st.integers(0, 3), st.sets(st.tuples(st.booleans(), st.booleans(), st.booleans())))
    @example(0, {(False, False, False)})
    def test_nested_quantifiers(self, size, rows):
        """Both quantifier orders agree with direct enumeration of equality patterns."""
        special = atom_pool(size)
        domain = (*special, Name(), Name())

        def relation(x, y):
            return (x in special, y in special, x == y) in rows

        # An inner query can single out the current outer argument, even
        # when it was the fresh representative of the outer query.
        def some_y(x):
            return q.exists(supported(lambda y: relation(x, y), *special, x))

        def every_x(y):
            return q.forall(supported(lambda x: relation(x, y), *special, y))

        self.assertEqual(q.forall(supported(some_y, *special)),
                         all(any(relation(x, y) for y in domain) for x in domain))
        self.assertEqual(q.exists(supported(every_x, *special)),
                         any(all(relation(x, y) for x in domain) for y in domain))
