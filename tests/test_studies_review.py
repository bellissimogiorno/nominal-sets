"""Check edge cases in the examples, including private data and spending rules."""

if __name__ == "__main__":
    from pathlib import Path
    from runpy import run_path
    helper = Path(__file__).resolve().with_name("_direct.py")
    if not helper.is_file():
        raise SystemExit(f"No tests ran. Incomplete source tree. Restore {helper}.")
    run = run_path(str(helper))["run"]
    raise SystemExit(run(__file__, __doc__))

from unittest import TestCase

from nominal_sets import Abs, Name, Nom, closure, supported
from nominal_sets import eutxo as e, graph as g, system_f as f


class ValidatorScopes(TestCase):
    def test_a_constant_validator_cannot_hide_a_declared_dependency(self):
        p = e.position()
        # Testing against the original p could succeed at construction
        # and fail once a later check opens the link at a fresh position.
        for predicate in (closure(lambda key, d, c: key == c.position, p),
                          supported(lambda d, c: p == c.position, p)):
            with self.assertRaisesRegex(ValueError, "datum or redeemer"):
                e.Val(predicate)

    def test_datum_and_position_travel_together(self):
        p = e.position()
        # A closure is fine when the capture itself has no free names.
        rule = e.Val(closure(lambda identity, d, c: identity.instantiate(d) == c.position,
                             Abs(p, p)))
        issue = e.Transaction(outputs=(e.Output(p, p, rule),))
        spend = e.Transaction(inputs=(e.Input(p),))
        history = e.Chunk.from_transactions([issue, spend])
        self.assertTrue(e.is_blockchain(history))
        self.assertEqual(history.then(e.Chunk.empty()), history)

    def test_mutating_a_capture_cannot_smuggle_in_a_private_position(self):
        p = e.position()
        keys = []
        rule = e.Val(closure(lambda ks, d, c: not ks or c.position in ks, keys))
        issue = e.Transaction(outputs=(e.Output(p, validator=rule),))
        spend = e.Transaction(inputs=(e.Input(p),))
        funding = e.Chunk.singleton(issue)
        history = funding.append(spend)
        keys.append(p)
        self.assertFalse(e.is_chunk(funding))
        self.assertFalse(e.is_chunk(history))
        with self.assertRaisesRegex(e.ValidationError, "empty support"):
            rule.validate(None, e.tx_point(spend, p))
        keys[:] = [keys]
        self.assertFalse(e.is_chunk(funding))
        self.assertFalse(e.is_chunk(history))


class GraphOperands(TestCase):
    def test_a_bare_label_is_not_a_graph(self):
        x = Name()
        for combine in (g.Overlay, g.Connect):
            with self.assertRaisesRegex(TypeError, "Vertex"):
                combine(x, g.Empty())
            with self.assertRaisesRegex(TypeError, "Vertex"):
                combine(g.Vertex(x), x)
        with self.assertRaisesRegex(TypeError, "Vertex"):
            g.Restrict(Nom((x,), x))
        self.assertEqual(g.public_vertices(g.Restrict(Nom((x,), g.Vertex(x)))), ())


class SystemFInspection(TestCase):
    def test_immediate_redex_requires_a_binder(self):
        for term in (f.App(f.Lam(f.nat, None), f.zero),
                     f.TApp(f.TLam(None), f.nat)):
            with self.assertRaisesRegex(f.TypingError, "abstraction"):
                f.is_normal(term)

    def test_check_shared_arrows_without_expanding_them(self):
        # The expanded tree would have 2**1200 leaves. The two roots
        # are distinct, with alpha-equivalent quantified types at the leaves.
        left = f.tall("A", lambda a: a)
        right = f.tall("B", lambda b: b)
        for _ in range(1200):
            left, right = f.Arrow(left, left), f.Arrow(right, right)
        x = f.var("x", left)
        f.check(x, right)
        poly = f.tlam("A", lambda _: x)
        f.check(poly, f.tall("B", lambda _: right))
        with self.assertRaisesRegex(f.TypingError, "…") as failure:
            f.check(x, f.nat)
        self.assertLess(len(str(failure.exception)), 600)

    def test_the_same_node_can_be_bound_in_only_one_branch(self):
        a, b = f.tvar("A"), f.tvar("A")
        common = f.Arrow(a, a)
        closed = f.All(Abs(a.name, common))
        open_type = f.All(Abs(b.name, common))
        # This checks both orders of traversal. A hit in a different
        # scope must not mask the free occurrence in the other branch.
        for typ, other in ((f.Arrow(common, closed), f.Arrow(common, open_type)),
                           (f.Arrow(closed, common), f.Arrow(open_type, common))):
            self.assertFalse(f.typeable(f.TLam(Abs(a.name, f.var("x", typ)))))
            with self.assertRaises(f.TypingError):
                f.check(f.var("x", typ), other)

    def test_pretty_still_renders_the_full_expression(self):
        a = f.tvar("a")
        typ = a
        for _ in range(400):
            typ = f.Arrow(a, typ)
        self.assertEqual(f.pretty(typ), "a → " * 400 + "a")
