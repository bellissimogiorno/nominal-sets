"""Hypothesis checks for the assembly, graph and untyped lambda examples.

Run python -m nominal_sets.properties programs. Reuse assembly_cases()
for closed programs paired with their expected integer, graphs() for
scoped graph expressions, and terms() for arbitrary open lambda syntax.

Find test commands and coverage in ../../../docs/PROPERTIES.md
https://github.com/bellissimogiorno/nominal-sets/blob/main/docs/PROPERTIES.md

Compare the three languages in ../../../docs/PROGRAMS.md
https://github.com/bellissimogiorno/nominal-sets/blob/main/docs/PROGRAMS.md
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

from hypothesis import example, given, settings, strategies as st

from .. import Abs, Name, Nom, assembly as asm, graph as g, support, swap
from .. import untyped_lambda as lam
from .strategies import atom_pool

_pool = atom_pool(3)
_atom = st.sampled_from(_pool)
_depth = st.integers(1, 1500)


@st.composite
def assembly_cases(draw):
    """Build up to eight instructions while executing them in a register file.

    Each add can use any previously assigned register, including its own
    destination. A swap exchanges integer contents directly. Building the
    syntax backwards keeps the continuation of every add in scope.
    """
    values = {}
    code = []

    def operand():
        if values and draw(st.booleans()):
            register = draw(st.sampled_from(tuple(values)))
            return asm.Var(register), values[register]
        literal = draw(st.integers(-50, 50))
        return asm.Lit(literal), literal

    for _ in range(draw(st.integers(1, 8))):
        if len(values) >= 2 and draw(st.booleans()):
            register = st.sampled_from(tuple(values))
            left, right = draw(register), draw(register)
            values[left], values[right] = values[right], values[left]
            code.append((asm.Var(left), asm.Var(right)))
        else:
            target = draw(_atom)
            left, x = operand()
            right, y = operand()
            values[target] = x + y
            code.append((target, left, right))

    output = draw(st.sampled_from(tuple(values)))
    program = asm.Ret(asm.Var(output))
    for instruction in reversed(code):
        if len(instruction) == 2:
            program = asm.Swp(*instruction, program)
        else:
            target, left, right = instruction
            program = asm.Add(left, right, Abs(target, program))
    return program, values[output]


class AssemblyLaws(TestCase):
    @given(assembly_cases())
    def test_register_contents(self, case):
        """The evaluator agrees with direct updates to registers."""
        program, expected = case
        self.assertFalse(support(program))
        self.assertEqual(asm.evaluate(program), expected)

    @given(assembly_cases())
    def test_normalisation(self, case):
        """Removing swaps preserves the answer and leaves only adds and a return."""
        program, expected = case
        normal = asm.normalise(program)
        self.assertEqual(asm.evaluate(normal), expected)
        self.assertIs(asm.normalise(normal), normal)
        while isinstance(normal, asm.Add):
            _, normal = normal.continuation.open()
        self.assertIsInstance(normal, asm.Ret)

    # Keep the full swap sequence even when a runner pauses mid-example.
    @settings(deadline=None)
    @given(st.lists(st.tuples(_atom, _atom), max_size=6), st.integers(501, 600))
    def test_long_swaps_avoid_capture(self, extra, repeats):
        """Overlapping exchanges preserve a free register across a shadowing add."""
        x, y, z = _pool
        # x := y + 1, then return x + y. Both reads of y must stay free,
        # even when the exchanges send y back to the original x.
        body = asm.add(asm.Var(x), asm.Var(y), asm.Ret)
        program = asm.Add(asm.Var(y), asm.Lit(1), Abs(x, body))

        # Trace just the read of y backwards, without composing permutations.
        # Repeating a small block keeps even a long failing case easy to shrink.
        source = y
        for left, right in reversed([(x, y), (y, z), *extra] * repeats):
            program = asm.Swp(asm.Var(left), asm.Var(right), program)
            if source == left:
                source = right
            elif source == right:
                source = left

        free = asm.Var(source)
        expected = asm.add(free, asm.Lit(1), lambda local: asm.add(local, free, asm.Ret))
        self.assertEqual(asm.normalise(program), expected)
        # A swap alone must not report an error. The eventual read names
        # the original missing register, even after thousands of swaps.
        with self.assertRaises(NameError) as error:
            asm.evaluate(program)
        self.assertEqual(str(error.exception), f"unbound register {source!r}")

    @settings(max_examples=16, deadline=None)
    @given(_depth, st.integers(-10, 10))
    @example(1201, 3)
    def test_repeated_add_and_swap(self, depth, increment):
        """After each block the old y becomes x and the new sum becomes y."""
        x, y = map(asm.Var, _pool[:2])
        body = asm.Ret(x)
        a, b = 1, 2
        for _ in range(depth):
            rest = asm.Swp(x, y, body)
            body = asm.Add(x, asm.Lit(increment), Abs(x.name, rest))
            a, b = b, a + increment
        body = asm.Add(asm.Lit(2), asm.Lit(0), Abs(y.name, body))
        body = asm.Add(asm.Lit(1), asm.Lit(0), Abs(x.name, body))
        self.assertEqual(asm.evaluate(body), a)


def graphs():
    """Draw graphs over a shared pool, including repeated and hidden vertices."""
    return st.recursive(
        st.just(g.Empty()) | st.builds(g.Vertex, _atom),
        lambda sub: st.one_of(
            st.builds(g.Overlay, sub, sub),
            st.builds(g.Connect, sub, sub),
            st.builds(lambda x, body: g.Restrict(Nom((x,), body)), _atom, sub),
        ),
        max_leaves=7,
    )


def _network(graph):
    """Collect vertices and edges globally, returning visible names up the tree.

    Labels are bare names here, so ordinary ordered dictionaries can serve
    as ordered sets. Each restriction opens once and hides only the names
    seen by its parent. It never removes vertices from the global record.
    """
    locals_, vertices, edges = [], {}, {}

    def visit(node):
        if isinstance(node, g.Empty):
            return {}
        if isinstance(node, g.Vertex):
            vertices[node.value] = None
            return {node.value: None}
        if isinstance(node, g.Restrict):
            hidden, body = node.scope.open()
            locals_.extend(hidden)
            visible = visit(body)
            for name in hidden:
                visible.pop(name, None)
            return visible
        left, right = visit(node.left), visit(node.right)
        if isinstance(node, g.Connect):
            for source in left:
                for target in right:
                    edges[source, target] = None
        return left | right

    exposed = visit(graph)
    return tuple(exposed), Nom(locals_, g.Network(tuple(vertices), tuple(edges)))


class GraphLaws(TestCase):
    @settings(max_examples=16, deadline=None)
    @given(_depth, st.lists(_atom, min_size=1, max_size=5))
    @example(1200, [_pool[0], _pool[1]])
    def test_innermost_restriction_owns_the_endpoint(self, depth, block):
        """A private endpoint uses the closest declaration of the same name."""
        x, y, z = _pool
        graph = g.Connect(g.Vertex(x), g.Vertex(y))
        hidden = [block[i % len(block)] for i in range(depth)]
        for name in hidden:
            graph = g.Restrict(Nom((name,), graph))
        visible = tuple(n for n in (x, y) if n not in hidden)
        self.assertEqual(g.public_vertices(graph), visible)
        locals_, net = g.to_network(g.Connect(graph, g.Vertex(z))).open()
        # The fold opens outermost first. Building the syntax inside
        # out lists the declarations in the opposite order.
        bound = dict(zip(reversed(hidden), locals_))
        inside = (bound.get(x, x), bound.get(y, y))
        self.assertEqual(net.edges, (inside,) + tuple((n, z) for n in visible))

    @given(graphs())
    def test_directed_connections(self, graph):
        """Only exposed vertices participate in new connections at each level."""
        visible, expected = _network(graph)
        self.assertEqual(g.public_vertices(graph), visible)
        self.assertEqual(g.to_network(graph), expected)
        self.assertEqual(support(graph), set(visible))

    @given(graphs())
    def test_reuse_and_renaming(self, graph):
        """Copies share public vertices and keep private endpoints independent."""
        x, y, _ = _pool
        # Always include a live private vertex, even if the draw is empty.
        part = g.Restrict(Nom((x,), g.Connect(g.Vertex(x), graph)))
        copies = g.Connect(part, part)
        visible, expected = _network(copies)
        self.assertEqual(g.public_vertices(copies), visible)
        self.assertEqual(g.to_network(swap(copies, x, y)), swap(expected, x, y))


def terms():
    """Draw raw lambda syntax. Arbitrary subterms need never terminate."""
    return st.recursive(
        st.builds(lam.Var, _atom),
        lambda sub: st.builds(lam.App, sub, sub) | st.builds(lam.lam, _atom, sub),
        max_leaves=5,
    )


class LambdaLaws(TestCase):
    @settings(max_examples=16, deadline=None)
    @given(_depth, _atom)
    @example(1200, _pool[0])
    def test_deep_capture_avoidance(self, depth, probe):
        """One beta step keeps the free y separate from every nested binder."""
        x, y, _ = _pool
        fresh = Name()
        argument = lam.App(lam.Var(y), lam.Var(probe))
        body = lam.App(lam.Var(x), lam.Var(y))
        expected = lam.App(argument, lam.Var(fresh))
        for _ in range(depth):
            body = lam.lam(y, body)
            expected = lam.lam(fresh, expected)
        term = lam.App(lam.lam(x, body), argument)
        self.assertEqual(lam.whnf(term, max_steps=1), expected)

    @given(terms())
    def test_free_argument_stays_free(self, term):
        """In (λx.λy. x y) (y t), the first y of the argument stays free."""
        x, y, _ = _pool
        argument = lam.App(lam.Var(y), term)
        fn = lam.lam(x, lam.lam(y, lam.App(lam.Var(x), lam.Var(y))))
        result = lam.whnf(lam.App(fn, argument), max_steps=1)
        fresh = Name()
        self.assertEqual(result, lam.lam(fresh, lam.App(argument, lam.Var(fresh))))
        self.assertEqual(support(result), support(argument))

    @given(st.lists(terms(), min_size=1, max_size=5), st.data())
    def test_selector_budget(self, bodies, data):
        """Selecting one of n neutral arguments takes exactly n contractions."""
        index = data.draw(st.integers(0, len(bodies) - 1), label="selected position")
        parameters = atom_pool(len(bodies))
        expr = lam.Var(parameters[index])
        for name in reversed(parameters):
            expr = lam.lam(name, expr)
        # Use the last parameter also as a free head. A neutral head protects
        # arbitrary subterms from evaluation, including after selection.
        arguments = [lam.App(lam.Var(parameters[-1]), term) for term in bodies]
        for argument in arguments:
            expr = lam.App(expr, argument)
        with self.assertRaisesRegex(RuntimeError, "step limit"):
            lam.whnf(expr, max_steps=len(arguments) - 1)
        self.assertEqual(lam.whnf(expr, max_steps=len(arguments)), arguments[index])
