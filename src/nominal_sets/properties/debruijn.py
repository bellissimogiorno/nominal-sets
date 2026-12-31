"""Compare de Bruijn operations against nominal substitution and free names.

Find test commands and coverage in ../../../docs/PROPERTIES.md
https://github.com/bellissimogiorno/nominal-sets/blob/main/docs/PROPERTIES.md

Try the conversion on open terms in ../../../docs/NO_LF.md
https://github.com/bellissimogiorno/nominal-sets/blob/main/docs/NO_LF.md
"""

if __name__ == "__main__":
    if __package__:
        from .__main__ import run_file
    else:
        from pathlib import Path
        from runpy import run_path
        run_file = run_path(str(Path(__file__).resolve().with_name("__main__.py")))["run_file"]
    raise SystemExit(run_file(__file__, __doc__))

from dataclasses import dataclass
from unittest import TestCase

from hypothesis import example, given, strategies as st

from nominal_sets import Abs, Name, alpha_eq, substitute, support
from nominal_sets.debruijn import Index, Scope, decode, encode, loose, strengthen, subst_under, weaken


@dataclass(frozen=True)
class _Fields:
    first: object
    second: object


# Reuse names as binders, even when they also occur freely in another branch.
# A proof and a term share the same index space despite their distinct sorts.
_context = tuple(Name("x", sort) for sort in ("term", "proof", "term", "term", "proof"))
_x, _p, _y, _z, _q = _context
_names = st.sampled_from(_context)
_constants = st.sampled_from((None, 0, "global"))


def _trees(leaves, binder):
    return st.recursive(
        leaves | _constants,
        lambda child: st.one_of(
            binder(child), st.builds(_Fields, child, child),
            st.tuples(child, child), st.lists(child, max_size=2),
            st.fixed_dictionaries({"body": child}),
        ),
        max_leaves=6,
    )


def _nominal(names):
    return _trees(st.sampled_from(names), lambda body: st.builds(Abs, _names, body))


_values = _nominal(_context)
_raw = _trees(
    st.builds(Index, st.integers(0, len(_context) - 1)),
    lambda body: st.builds(Scope, body, st.sampled_from(("term", "proof", "default"))),
)


class IndexLaws(TestCase):
    @given(_values)
    @example([Abs(_x, (Abs(_x, _x), _x)), _x])
    def test_alpha_round_trip(self, value):
        """Decoding restores free identities and each binder's lexical scope."""
        restored = decode(encode(value, _context), _context)
        self.assertTrue(alpha_eq(restored, value))

    @given(_raw)
    @example(Scope(Scope((Index(0), Index(1), Index(4)), "proof"), "term"))
    def test_index_round_trip(self, tree):
        """Decoding fresh binders and encoding them again preserves literal slots."""
        self.assertEqual(encode(decode(tree, _context), _context), tree)

    @given(_values)
    @example(Abs(_x, (_x, _q)))
    def test_minimal_context(self, value):
        """The farthest free name determines the smallest usable context prefix."""
        free = support(value)
        needed = max((i + 1 for i, name in enumerate(_context) if name in free), default=0)
        tree = encode(value, _context)
        self.assertEqual(loose(tree), needed)
        self.assertTrue(alpha_eq(decode(tree, _context[:needed]), value))
        if needed:
            with self.assertRaises(ValueError):
                decode(tree, _context[:needed - 1])

    @given(_values, _names, st.integers(0, 3))
    def test_shared_fragments_in_different_contexts(self, body, local, amount):
        """The same fragment can sit beside a binder and underneath it."""
        part = [body, local]
        value = (part, Abs(local, part), part)
        tree = encode(value, _context)
        self.assertTrue(alpha_eq(decode(tree, _context), value))
        self.assertEqual(tree[0], encode(part, _context))
        self.assertEqual(tree[1], encode(Abs(local, part), _context))
        extra = tuple(Name() for _ in range(amount))
        self.assertEqual(weaken(tree, amount), encode(value, extra + _context))

    @given(_values, st.integers(0, 4))
    def test_weaken(self, value, by):
        """Adding newer names to the context changes only escaping indices."""
        newer = tuple(name.fresh() for name in _context[:by])
        tree = encode(value, _context)
        self.assertEqual(weaken(tree, by), encode(value, newer + _context))

    @given(_values)
    @example(Abs(_x, (_x, _p)))
    @example(Abs(_p, _x))
    def test_strengthen(self, value):
        """Removing the nearest slot succeeds precisely when its name is absent."""
        tree = encode(value, _context)
        if _x in support(value):
            with self.assertRaises(ValueError):
                strengthen(tree)
        else:
            self.assertEqual(strengthen(tree), encode(value, _context[1:]))

    @given(_values, st.integers(0, 2), _nominal((_z, _q)))
    @example(Abs(_z, (_x, _p, _y, _z)), 1, Abs(_q, (_q, _z)))
    def test_substitution_at_depth(self, value, depth, argument):
        """Substitution lifts the argument past newer slots and internal binders."""
        # The argument can mention only older names. A local binder in value
        # may still have that very same identity and so must avoid capture.
        older = _context[depth + 1:]
        reduced = _context[:depth] + older
        expected = substitute(value, _context[depth], argument)
        actual = subst_under(encode(value, _context), depth, encode(argument, older))
        self.assertEqual(actual, encode(expected, reduced))
