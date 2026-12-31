"""Compare nominal binding with an independent de Bruijn substitution.

The generated syntax may be ill typed, but every index has a binder or a
slot in the external context. The evidence laws use typed programs.

The preservation example comes from Edward Kmett's No.
https://github.com/ekmett/no/blob/2a85f5034f6df69f534b0028106ecd1628b6190a/examples/linear-stlc.no#L12-L45

Find test commands and coverage in ../../../docs/PROPERTIES.md
https://github.com/bellissimogiorno/nominal-sets/blob/main/docs/PROPERTIES.md

Compare names with indices in ../../../docs/NO_LF.md
https://github.com/bellissimogiorno/nominal-sets/blob/main/docs/NO_LF.md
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

from collections import Counter
from unittest import TestCase

from hypothesis import example, given, settings, strategies as st

from nominal_sets import Abs, Name, free_counts, swap
from nominal_sets.no_lf import (
    BASE, App, Arrow, IApp, ILam, Index, Lam, Lit, TypingError,
    from_indices, reductions, to_indices, type_of,
)
from nominal_sets.no_preservation import OfApp, OfLam, OfLit, derive, preservation, verify

# Repeated hints cannot distinguish these variables. The first two can be
# exchanged and the last one tests that sort information survives translation.
_x, _y, _z = Name("x"), Name("x"), Name("x", sort="other")
_context = (_x, _y, _z)
_names = st.sampled_from(_context)
_domains = st.sampled_from((BASE, Arrow(BASE, BASE)))
_literals = st.builds(Lit, st.integers(0, 10))


@st.composite
def _indexed(draw, extra=0):
    """Generate trees in our context, optionally under a beta binder."""
    def go(scope, depth):
        rule = draw(st.sampled_from(("leaf", "lambda", "application"))) if depth else "leaf"
        if rule == "leaf":
            return draw(st.builds(Index, st.integers(0, scope - 1)) | _literals)
        if rule == "lambda":
            return ILam(draw(_domains), go(scope + 1, depth - 1), draw(_names).sort)
        return IApp(go(scope, depth - 1), go(scope, depth - 1))

    return go(len(_context) + extra, 4)


# Start also from names so that a nested binder can reuse the very same
# identity. Decoding an indexed term always creates distinct fresh binders.
_nominal = st.recursive(
    _names | _literals,
    lambda sub: st.builds(App, sub, sub) | st.builds(Lam, _domains, st.builds(Abs, _names, sub)),
    max_leaves=6,
)


def _external_slots(tree, depth=0):
    """Report the context slot of each occurrence outside the local binders."""
    if isinstance(tree, Index) and tree.index >= depth:
        yield tree.index - depth
    elif isinstance(tree, ILam):
        yield from _external_slots(tree.body, depth + 1)
    elif isinstance(tree, IApp):
        yield from _external_slots(tree.function, depth)
        yield from _external_slots(tree.argument, depth)


def _map_slots(tree, replace, depth=0):
    """Replace external references, leaving locally bound indices alone."""
    if isinstance(tree, Index) and tree.index >= depth:
        return replace(tree.index - depth, depth)
    if isinstance(tree, ILam):
        return ILam(tree.domain, _map_slots(tree.body, replace, depth + 1), tree.sort)
    if isinstance(tree, IApp):
        return IApp(_map_slots(tree.function, replace, depth),
                    _map_slots(tree.argument, replace, depth))
    return tree


def _beta(body, argument):
    """Remove the nearest binder, shifting indices in both directions."""
    def replace(slot, depth):
        if slot:
            # The removed binder lay between this occurrence and its target.
            return Index(depth + slot - 1)
        # The argument now sits under 'depth' extra binders. Only its
        # external references move, even when it contains lambdas itself.
        return _map_slots(argument, lambda i, local: Index(local + i + depth))

    return _map_slots(body, replace)


class BindingLaws(TestCase):
    @given(_indexed())
    @example(ILam(BASE, ILam(BASE, Index(1)), "other"))
    def test_indexed_round_trip(self, tree):
        """Re-encoding preserves every index, annotation and binder sort."""
        self.assertEqual(to_indices(from_indices(tree, _context), _context), tree)

    @given(_nominal)
    @example(App(Lam(BASE, Abs(_x, App(Lam(BASE, Abs(_x, _x)), _x))), _x))
    def test_nominal_round_trip(self, term):
        """A shadowed name regains its old meaning on leaving the scope."""
        self.assertEqual(from_indices(to_indices(term, _context), _context), term)

    @given(_nominal, _names)
    def test_equivariance(self, term, name):
        """Renaming a context together with a term leaves the indices fixed."""
        other = _y if name == _x else name.fresh()
        moved = swap(_context, name, other)
        tree = to_indices(term, _context)
        self.assertEqual(to_indices(swap(term, name, other), moved), tree)
        self.assertEqual(from_indices(tree, moved), swap(term, name, other))

    @given(_indexed())
    @example(IApp(Index(0), ILam(BASE, IApp(Index(0), Index(1)))))
    def test_free_counts(self, tree):
        """A repeated free name counts even at different binder depths."""
        expected = Counter(_context[i] for i in _external_slots(tree))
        term = from_indices(tree, _context)
        self.assertEqual(free_counts(term), dict(expected))
        for sort in ("default", "other"):
            selected = {x: n for x, n in expected.items() if x.sort == sort}
            self.assertEqual(free_counts(term, sort=sort), selected)

    @given(_indexed(extra=1), _indexed())
    @example(ILam(BASE, IApp(Index(1), Index(2))), ILam(BASE, IApp(Index(1), Index(0))))
    def test_instantiate_agrees_with_indices(self, body, argument):
        """Capture avoidance has the same effect as shifting open indices."""
        function = from_indices(ILam(BASE, body), _context)
        result = function.binding.instantiate(from_indices(argument, _context))
        self.assertEqual(to_indices(result, _context), _beta(body, argument))

    @given(_literals, st.lists(st.sampled_from(("direct", "call", "head")), min_size=1, max_size=6))
    @example(Lit(0), ["call"])
    @example(Lit(7), ["call", "head"])
    def test_linear_preservation(self, value, wrappers):
        """Each step preserves the base type, including No's example at zero."""
        expected = [value]
        identity = Lam(BASE, Abs(_x, _x))
        for wrapper in wrappers:
            term = expected[0]
            # The identity waits for its argument to become a value.
            expected = [App(identity, t) for t in expected] + [value]
            if wrapper == "call":
                # (λf. f t) (λx. x) first substitutes the identity for f.
                call = Lam(Arrow(BASE, BASE), Abs(_y, App(_y, term)))
                expected.insert(0, App(call, identity))
            elif wrapper == "head":
                # A reducible function must step before its argument.
                fn = Lam(Arrow(BASE, BASE), Abs(_y, _y))
                expected.insert(0, App(App(fn, identity), term))
        trace = list(reductions(expected[0]))
        self.assertEqual(trace, expected)
        for step in trace:
            self.assertEqual(type_of(step), BASE)


# Composition reduces to a function, with a body that still contains
# applications. Applying that result later tests a second level of proof
# substitution, including the evidence saved under the remaining binder.
_fn = Arrow(BASE, BASE)
_f, _g = Name("f"), Name("g")
_identity = Lam(BASE, Abs(_x, _x))
_body = Lam(BASE, Abs(_x, App(_f, App(_g, _x))))
_compose = Lam(_fn, Abs(_f, Lam(_fn, Abs(_g, _body))))


def _composition(f, g):
    """Build the term for applying the composition operator to f and g."""
    return App(App(_compose, f), g)


_pair = _composition(_identity, _identity)
_functions = st.recursive(
    st.just(_identity),
    lambda sub: st.builds(_composition, sub, sub),
    max_leaves=4,
)


class EvidenceLaws(TestCase):
    @given(st.lists(st.booleans(), min_size=2, max_size=6), st.booleans())
    def test_renaming_open_hypotheses(self, wrapped, move_inputs):
        """Each hypothesis goes with its variable even when the types agree."""
        names = [Name("f") for _ in wrapped]
        hs = [Name("h", sort="proof") for _ in names]
        context = {x: (_fn, h) for x, h in zip(names, hs)}
        term = _x
        for fn, wrap in zip(names, wrapped):
            term = App(fn, term)
            if wrap:
                term = App(_identity, term)
        term = Lam(BASE, Abs(_x, term))
        proof = derive(term, context)
        self.assertEqual(free_counts(proof), {h: 1 for h in hs})
        moved = swap(proof, hs[0], hs[-1])
        with self.assertRaises(TypingError):
            verify(term, moved, context)
        # Exchange proof names independently of the term names.
        if move_inputs:
            term, names = swap((term, names), names[0], names[-1])
        hs = swap(hs, hs[0], hs[-1])
        new_context = {x: (_fn, h) for x, h in zip(names, hs)}
        self.assertEqual(derive(term, new_context), moved)
        self.assertEqual(verify(term, moved, new_context), _fn)

    @given(_functions, st.booleans())
    def test_open_substitution_protects_both_binders(self, fn, first):
        """Supplying a value and its proof keeps two outer references free."""
        hf, hx = Name("h", sort="proof"), Name("h", sort="proof")
        # Reuse the actual inner x and hx as the free function and its
        # proof in the argument. Each substitution must avoid capture.
        subject = Lam(_fn, Abs(_f, Lam(BASE, Abs(_x, App(_f, _x)))))
        inner = OfLam(Abs(_x, Abs(hx, OfApp(hf, hx))))
        evidence = OfLam(Abs(_f, Abs(hf, inner)))
        verify(subject, evidence)
        context = {_x: (_fn, hx)}
        body = App(fn, App(_x, _y)) if first else App(_x, App(fn, _y))
        value = Lam(BASE, Abs(_y, body))
        dv = derive(value, context)
        result = subject.binding.instantiate(value)
        proof = evidence.binding.instantiate(value).instantiate(dv)
        self.assertEqual(free_counts(result), {_x: 1})
        self.assertEqual(free_counts(proof), {hx: 1})
        self.assertEqual(verify(result, proof, context), _fn)

    # One input can require many proof checks. Bound the generated tree
    # above and always exercise the four-leaf case, even on slow machines.
    @settings(deadline=None)
    @example(_composition(_pair, _pair), Lit(0))
    @given(_functions, st.none() | _literals)
    def test_evidence_at_every_step(self, fn, argument):
        """Check proof transport for compositions returning functions and literals."""
        term = fn if argument is None else App(fn, argument)
        expected = _fn if argument is None else BASE
        trace = preservation(term, derive(term))
        for step, (subject, proof) in zip(reductions(term), trace, strict=True):
            self.assertEqual(subject, step)
            self.assertEqual(verify(subject, proof), expected)
        if argument is not None:
            self.assertEqual(proof, OfLit(argument.value))
