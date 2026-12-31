"""Observe functions by calling them on generated arguments.

Use a small pool so a caller often supplies a name that also occurs in
the closure. Non-involutive cycles distinguish the action on inputs from
the one on outputs. Semantic terms have a separate finite dictionary model.

Find test commands and coverage in ../../../docs/PROPERTIES.md
https://github.com/bellissimogiorno/nominal-sets/blob/main/docs/PROPERTIES.md

Explore closures in ../../../docs/FUNCTIONS.md
https://github.com/bellissimogiorno/nominal-sets/blob/main/docs/FUNCTIONS.md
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

from nominal_sets import (
    Abs, CaptureError, Name, Nom, OrbitMap, Permutation, abs_func_out, abs_to_nom,
    alpha_eq, closure, equivariant, filter_apart, fresh_for, nom_to_abs, substitute_many, support,
    supported, unify,
)
from nominal_sets.functions import substitute_context, substitute_term

from .strategies import atom_pool

_pool = atom_pool(4)
_a, _b, _c, _d = _pool
_atom = st.sampled_from(_pool)
_word = st.lists(_atom, max_size=6)
_order = st.permutations(_pool)
_number = st.integers(-20, 20)
_table = st.lists(_number, min_size=len(_pool), max_size=len(_pool))


def _permutation(order):
    return Permutation(dict(zip(_pool, order)))


class FunctionActions(TestCase):
    @given(_order, _atom, _atom, _word)
    @example([_b, _c, _a, _d], _a, _b, [_a, _b, _c])
    def test_conjugation(self, order, captured, first, rest):
        """Inverse inputs and forward outputs agree with a renamed lexical constant."""
        image = dict(zip(_pool, order))
        fn = lambda x, *, ys: (captured, x, [y == captured for y in ys], ys)
        moved = _permutation(order).apply(fn)
        self.assertEqual(moved(first, ys=rest),
                         (image[captured], first, [y == image[captured] for y in rest], rest))

    @given(_order, _order, _atom, _word)
    def test_action_composition(self, first, second, captured, args):
        """Two actions compose in execution order, also for functions nested in data."""
        p, q = _permutation(first), _permutation(second)
        value = {"call": lambda xs: [(x, captured, x == captured) for x in xs]}
        actual = q.apply(p.apply(value))["call"](args)
        self.assertEqual(actual, p.then(q).apply(value)["call"](args))
        self.assertEqual(p.inverse().apply(p.apply(value))["call"](args), value["call"](args))

    @given(_order, _order, _word, _atom)
    def test_sibling_callbacks_keep_independent_captures(self, first, second, names, probe):
        """Sharing a change of coordinates cannot equate distinct callbacks."""
        f, g = dict(zip(_pool, first)), dict(zip(_pool, second))

        def callback(position, name):
            return lambda x: (position, name, x, name is x)

        group = [callback(i, n) for i, n in enumerate(names)]
        once = _permutation(first).apply(group)
        twice = _permutation(second).apply(once)
        for actual, images in ((once, f), (twice, {n: g[f[n]] for n in names})):
            self.assertEqual([call(probe) for call in actual],
                             [(i, images[n], probe, images[n] is probe)
                              for i, n in enumerate(names)])

    @given(_order, _atom, _atom, _atom)
    def test_higher_order_inputs_and_results(self, order, x, y, probe):
        """A callback supplied by the caller stays in the caller's coordinates."""
        p = _permutation(order)
        make = lambda callback: lambda z: callback((x, z))
        combine = lambda pair: (y, pair)
        self.assertEqual(p.apply(make)(combine)(probe), (y, (p.apply(x), probe)))

    @given(_order, _atom, _atom)
    def test_one_equivariant_sort(self, order, captured, arg):
        """A promise about one sort leaves the action on another sort intact."""
        u, v = atom_pool(2, sort="fixed")
        fn = equivariant(lambda x, y: (captured, x, y), sort="fixed")
        move = _permutation(order).then(Permutation.swap(u, v))
        changed = move.apply(fn)
        self.assertEqual(support(changed, sort="fixed"), set())
        self.assertEqual(changed(arg, u), (move.apply(captured), arg, u))
        with self.assertRaises(TypeError):
            support(changed)


class CapturedNames(TestCase):
    @given(_word, _atom, _atom, _order, _number)
    def test_partial_application_preserves_earlier_captures(self, xs, y, probe, order, value):
        """Capture groups move together and the final caller keeps its own names."""
        code = lambda first, second, arg: (first, second, arg)
        nested = closure(closure(code, xs), y)
        self.assertEqual(support(nested), set(xs) | {y})
        move = _permutation(order)
        expected = (move.apply(xs), move.apply(y), probe)
        self.assertEqual(move.apply(nested)(probe), expected)
        changed = Abs(y, nested).instantiate(value)
        self.assertEqual(changed(probe), ([value if a == y else a for a in xs], value, probe))

    @given(_atom, _atom, _atom, _order)
    def test_add_arguments_to_declared_code(self, x, y, probe, order):
        """The earlier declaration and the later argument are both dependencies."""
        code = supported(lambda arg, last: (x, arg, last), x)
        partial = closure(code, y)
        move = _permutation(order)
        self.assertEqual(support(partial), {x, y})
        self.assertEqual(move.apply(partial)(probe), (move.apply(x), move.apply(y), probe))

    @given(_word, _order, _word)
    def test_declared_and_explicit_environments_agree(self, values, order, probes):
        """Renaming a supported predicate agrees with rebuilding it on the image."""
        p = _permutation(order)
        declared = supported(lambda x: x in values, *values)
        explicit = closure(lambda xs, x: x in xs, values)
        image = dict(zip(_pool, order))
        moved = [image[x] for x in values]
        for fn in (declared, explicit):
            result = p.apply(fn)
            self.assertEqual(support(result), set(moved))
            for x in [*_pool, *probes]:
                self.assertEqual(result(x), x in moved)

    @given(_word, _atom, _atom, _number)
    def test_only_captures_are_substituted(self, xs, name, other, value):
        """Caller input is outside substitution, even when it aliases a capture."""
        fn = closure(lambda data, arg: (data, arg), {"xs": xs})
        replacements = {name: other, other: value}
        changed = substitute_many(fn, replacements)
        self.assertEqual(changed(name), ({"xs": [replacements.get(x, x) for x in xs]}, name))
        self.assertEqual(fn(name), ({"xs": xs}, name))

    @given(_atom, _atom, _word)
    def test_shadowing_in_the_environment(self, outer, inner, xs):
        """The inner binder shields its names and must avoid the incoming one."""
        fn = closure(lambda scope, y: (scope, y), Abs(inner, xs))
        changed = Abs(outer, fn).instantiate(inner)
        fresh = Name()
        wanted = [fresh if x == inner else inner if x == outer else x for x in xs]
        self.assertEqual(changed(outer), (Abs(fresh, wanted), outer))

    @given(_word, _order, _atom)
    def test_rule_returns_a_closure(self, names, order, probe):
        """Transport an answer into the query names, keeping its code fixed."""
        code = lambda captured, arg: (captured, arg)
        table = OrbitMap([(names, closure(code, names))])
        renamed = _permutation(order).apply(names)
        answer = table[renamed]
        self.assertEqual(answer(probe), (renamed, probe))
        self.assertEqual(table(renamed)(probe), answer(probe))
        source = closure(code, names)
        witness = unify(source, answer)
        self.assertIsNotNone(witness)
        self.assertTrue(alpha_eq(witness.apply(source), answer))


class FunctionBinders(TestCase):
    @given(_atom, _atom, _word)
    def test_shared_application(self, x, y, xs):
        """Bind one parameter in two bodies while keeping their free uses distinct."""
        op = Abs(x, lambda value: (x, y, value))
        result = op.apply(Abs(y, xs))
        fresh = Name()
        expected = (fresh, fresh if y == x else y, [fresh if a == y else a for a in xs])
        self.assertEqual(result, Abs(fresh, expected))

    @given(_atom, _atom, _word)
    def test_abstract_function_round_trip(self, name, constant, xs):
        """Application recovers an operation that acts under an abstraction."""
        def transform(scope):
            return scope.map(lambda data: (constant, data))

        argument = Abs(name, xs)
        self.assertEqual(abs_func_out(transform).apply(argument), transform(argument))

    @given(_atom, _atom, _word)
    def test_call_under_private_names(self, x, y, args):
        """A private constant stays private and a caller's occurrence stays free."""
        scope = Nom((x,), lambda arg: (x, y, arg))
        result = scope.call(args)
        (fresh,), value = result.open()
        self.assertEqual(value, (fresh, fresh if y == x else y, args))
        self.assertEqual(support(result), set(args) | ({y} - {x}))

    @given(_atom, _atom, _word)
    @example(_a, _a, [_a, _b])
    def test_independent_application(self, x, y, args):
        """Two private scopes never share a local just because their tokens coincide."""
        function = Nom((x,), lambda arg: (x, arg))
        argument = Nom((y,), [y, *args])
        result = function.apply(argument)
        (left, right), pair = result.open()
        self.assertIsNot(left, right)
        expected = [right if n == y else n for n in args]
        self.assertEqual(pair, (left, [right, *expected]))
        self.assertEqual(result, function.bind(lambda fn: argument.map(fn)))


class ClosureScopes(TestCase):
    """Which names can a binder move when a function hides its environment?"""

    @given(_order, _word)
    @example([_a, _b, _c, _d], [_b, _c, _b])
    def test_incoming_function_keeps_its_own_environment(self, names, extra):
        """The same names in a template and an argument belong to different scopes."""
        slot, x, y, probe = names

        def pair(arg):
            return x, y, extra, arg

        body = Abs(x, Nom((y,), (x, y, slot)))
        result = Abs(slot, body).instantiate({"fn": pair})
        local, private = result.open()
        (hidden,), (first, second, record) = private.open()
        self.assertEqual((first, second), (local, hidden))
        for arg in (local, hidden, probe):
            self.assertEqual(record["fn"](arg), (x, y, extra, arg))
        with self.assertRaises(TypeError):
            support(result)

    @given(_atom, _word, _order)
    @example(_a, [_a, _b, _a], [_b, _c, _a, _d])
    def test_opaque_round_trip(self, x, captures, order):
        """Two openings of a recovered lambda give independent, consistent captures."""
        fn = lambda arg: lambda *, tag: (x, captures, arg, tag)
        moved = _permutation(order).apply(Abs(x, fn))
        recovered = nom_to_abs(abs_to_nom(moved))
        a, first = recovered.open()
        b, second = recovered.open()
        self.assertNotEqual(a, b)
        image = dict(zip(_pool, order))
        for local, call, other in ((a, first, b), (b, second, a)):
            expected = [local if n == x else image[n] for n in captures]
            self.assertNotIn(local, _pool)
            self.assertEqual(call(image[x])(tag=other), (local, expected, image[x], other))

    # Scheduling delays can exceed the time to check a closure by orders of magnitude.
    @settings(deadline=None)
    @given(_order, st.integers(1, 3), _word)
    @example([_a, _b, _c, _d], 1, [_a, _b])
    @example([_a, _b, _c, _d], 1, [_a, _c])
    def test_additional_locals_need_support(self, order, count, captures):
        """An extra local may be discarded only when it is known to be unused."""
        x, *rest = order
        others = rest[:count]
        names = [*others, x]  # The parameter need not be the first local.
        raw = lambda arg: (x, captures, arg)
        with self.assertRaises(TypeError):
            nom_to_abs(Nom(names, (x, raw)))
        declared = supported(raw, x, *captures)
        explicit = closure(lambda key, xs, arg: (key, xs, arg), x, captures)
        for fn in (declared, explicit):
            scope = Nom(names, (x, fn))
            if set(others).intersection(captures):
                with self.assertRaises(CaptureError):
                    nom_to_abs(scope)
            else:
                local, opened = nom_to_abs(scope).open()
                expected = [local if n == x else n for n in captures]
                self.assertEqual(opened(x), (local, expected, x))

    @given(_order, _word, st.integers(1, 3))
    def test_check_only_the_sorts_of_discarded_locals(self, order, captures, count):
        """Recover a private parameter even when support for its sort is unknown."""
        x, y, *_ = order
        terms = atom_pool(count, sort="term")
        fn = equivariant(lambda arg: (x, captures, arg), sort="term")
        local, opened = nom_to_abs(Nom((x, *terms), (x, fn))).open()
        expected = [local if n == x else n for n in captures]
        self.assertEqual(opened(terms), (local, expected, terms))
        # Dropping y as well would need support for the other sort.
        with self.assertRaises(TypeError):
            nom_to_abs(Nom((x, *terms, y), (x, fn)))

    @given(_atom, _word, _word)
    @example(_a, [_a, _b, _a], [_a])
    def test_shadowed_lambda(self, x, captures, incoming):
        """The same token is free in the replacement and bound inside the lambda."""
        fn = lambda arg: (x, captures, arg)
        body = (x, Abs(x, fn), x)
        before, inner, after = Abs(x, body).instantiate(incoming)
        local, opened = inner.open()
        expected = [local if n == x else n for n in captures]
        self.assertEqual((before, after), (incoming, incoming))
        self.assertEqual(opened(x), (local, expected, x))
        self.assertEqual(fn(x), (x, captures, x))

    @given(_order, _word)
    def test_nested_shadowing_restores_the_outer_capture(self, order, args):
        """Each target must be protected, and a shadow ends at its own binder."""
        x, y, z, _ = order
        fn = lambda arg: (x, y, arg)
        body = Nom((x, y), (Abs(x, fn), fn))
        # The incoming [x, y] forces both binders to freshen. The uses of x in fn
        # refer to different binders even though the callable is shared.
        changes = {x: [x, y], y: args}
        (a, b), (inner, outer) = substitute_many(body, changes).open()
        c, nested = inner.open()
        self.assertEqual(len({a, b, c}), 3)
        self.assertEqual(nested(args), (c, b, args))
        self.assertEqual(outer(args), (a, b, args))
        with self.assertRaises(TypeError):
            substitute_many(body, {**changes, z: args})

    @given(_order, _word, _atom)
    def test_one_sort_and_a_shadowed_target(self, order, captures, probe):
        """A promise for one sort can coexist with a binder protecting another."""
        x, y, *_ = order
        term = Name("x", sort="term")
        fn = equivariant(lambda arg: (x, captures, arg), sort=term.sort)
        body = Abs(x, (term, fn))
        changes = {term: x, x: probe}
        local, (inserted, opened) = substitute_many(body, changes).open()
        expected = [local if n == x else n for n in captures]
        self.assertIs(inserted, x)  # Simultaneous substitution stops at the inserted x.
        self.assertEqual(opened(probe), (local, expected, probe))
        self.assertFalse(support(opened, sort=term.sort))
        with self.assertRaises(TypeError):
            substitute_many(body, {**changes, y: probe})

    @given(_word, st.lists(_atom, min_size=len(_pool), max_size=len(_pool)), _atom)
    @example([_a, _b, _a], [_b, _b, _c, _d], _a)
    @example([_a, _a], [_b, _b, _c, _d], _a)
    def test_merging_dependencies(self, captures, images, probe):
        """Only collisions between distinct declared dependencies prevent renaming."""
        changes = dict(zip(_pool, images))
        expected = [changes[n] for n in captures]
        explicit = closure(lambda xs, arg: (xs, arg), captures)
        declared = supported(lambda arg: (captures, arg), *captures)
        self.assertEqual(substitute_many(explicit, changes)(probe), (expected, probe))
        if len(set(expected)) < len(set(captures)):
            with self.assertRaises(ValueError):
                substitute_many(declared, changes)
        else:
            renamed = substitute_many(declared, changes)
            self.assertEqual(renamed(probe), (expected, probe))
            self.assertEqual(support(renamed), set(expected))

    @given(_atom, _word, _number)
    def test_data_substitution_requires_explicit_captures(self, x, names, number):
        """Replacing a capture with a tree needs the actual data, even with support."""
        tree = {"values": [number, x, *names]}
        raw = lambda arg: (x, arg)
        for fn in (raw, supported(raw, x)):
            with self.assertRaises(TypeError):
                Abs(x, fn).instantiate(tree)
        explicit = closure(lambda captured, arg: (captured, arg), x)
        result = Abs(x, explicit).instantiate(tree)
        self.assertEqual(result(x), (tree, x))
        self.assertEqual(support(result), {x, *names})


class FunctionArguments(TestCase):
    """Check insertion by observing calls, using plain Python as a reference."""

    @given(_order, _word, _atom, _number)
    def test_stages_agree_with_simultaneous_substitution(self, order, extra, probe, value):
        """Only the written use of x is a slot. The callback remembers both names."""
        slot, x, *_ = order
        fn = lambda arg: (slot, x, extra, arg)
        # Both the dictionary and its supplied handler can be shared. A
        # second use must see the same transformed objects in this scope.
        packet = {"handler": slot}
        body = (x, packet, packet, slot)
        staged = Abs(slot, Abs(x, body)).instantiate(fn).instantiate(value)
        simultaneous = substitute_many(body, {slot: fn, x: value})
        for number, packet, repeated, direct in (staged, simultaneous):
            self.assertIs(repeated, packet)
            self.assertIs(direct, packet["handler"])
            self.assertEqual((number, packet["handler"](probe)), (value, (slot, x, extra, probe)))

    @given(_word, _atom, _number)
    @example([_a, _b, _a, _a], _a, 42)
    def test_repeated_and_shadowed_parameters(self, names, probe, start):
        """Even two declarations of the same token get independent arguments."""
        slot = Name("callback")
        tree = slot
        for n in reversed(names):
            tree = Abs(n, (n, Nom((), tree)))
        result = Abs(slot, tree).instantiate(lambda arg: (names, arg))
        for i in range(len(names)):
            number, inner = result.instantiate(start + i)
            self.assertEqual(number, start + i)
            result = inner.release()
        self.assertEqual(result(probe), (names, probe))

    @given(_order, _atom, _word)
    def test_private_names_and_visible_dependencies(self, order, probe, extra):
        """Drop unused locals, retain visibly used ones and refuse unknown ones."""
        slot, x, *_ = order
        y = Name("x", sort="type")
        fn = lambda v: (x, y, extra, v)
        scope = Abs(slot, Nom((y, x), [slot, (slot, y)])).instantiate(fn)
        self.assertFalse(scope.is_trivial())
        with self.assertRaises(CaptureError):
            scope.release()
        unused, used = scope.distribute()
        self.assertEqual(unused.release()(probe), fn(probe))
        (local,), (call, reference) = used.open()
        self.assertIs(local, reference)
        self.assertEqual(call(local), fn(local))
        with self.assertRaises(TypeError):
            Nom((x,), call).release()

        # A visible use settles the yes/no question even when the
        # callback may use another local. Distribution needs both answers.
        names = x, y
        mixed = (fn, x)
        self.assertFalse(Nom(names, mixed).is_trivial())
        self.assertEqual(filter_apart(names, [mixed, Abs(x, x)]), [Abs(x, x)])
        with self.assertRaises(TypeError):
            Nom(names, [mixed]).distribute()

    @given(_order, _atom, st.booleans())
    def test_move_freshness_with_a_cycle(self, order, probe, reverse):
        """A moved dependency must never inherit the old exemption at its destination."""
        slot, x, y, _ = order
        name, fn = Abs(slot, Abs(x, slot)).instantiate(lambda arg: (x, arg)).open()
        cycle = Permutation.from_partial({name: y, y: x})
        if reverse:
            cycle = cycle.inverse()
        moved = cycle.apply(fn)
        unused, captured = cycle.apply((name, x))
        self.assertTrue(fresh_for(unused, moved))
        self.assertEqual(Abs(unused, moved).instantiate(0)(probe), (captured, probe))
        with self.assertRaises(TypeError):
            Abs(captured, moved).instantiate(0)
        restored = cycle.inverse().apply(moved)
        self.assertTrue(fresh_for(name, restored))
        with self.assertRaises(TypeError):
            support(restored)

    @given(_order, _word, _number)
    def test_evidence_is_local_to_the_insertion(self, order, probes, value):
        """One Python object can occur both as supplied data and as bound code."""
        slot, x, *_ = order
        same = lambda arg: (slot, x, arg)
        body = (Abs(x, (slot, x)), Abs(slot, same))
        incoming, original = Abs(slot, body).instantiate(same)
        call, number = incoming.instantiate(value)
        self.assertEqual((call(probes), number), (same(probes), value))
        local, bound = original.open()
        self.assertEqual(bound(probes), (local, x, probes))
        with self.assertRaises(TypeError):
            original.instantiate(value)

    @given(_atom, _word, _number, st.booleans())
    def test_freshening_preserves_shadowing_of_existing_code(self, x, probes, value, raw):
        """The inner x protects the lambda even after a prior substitution."""
        fn = lambda arg: (x, probes, arg)
        argument = fn if raw else [x]
        template = Abs(x, Abs(x, Abs(x, fn)))
        inner = template.instantiate(argument).instantiate(value)
        local, opened = inner.open()
        expected = [local if name == x else name for name in probes]
        self.assertEqual(opened(x), (local, expected, x))
        with self.assertRaises(TypeError):
            inner.instantiate(value)

        # When this same function arrives from outside, both scopes
        # must stay fresh even after opening the inner one independently.
        slot = Name("handler")
        outer, scope = Abs(slot, Abs(x, Nom((x,), slot))).instantiate(fn).open()
        (private,), incoming = scope.open()
        self.assertIsNot(outer, private)
        self.assertTrue(fresh_for(outer, incoming))
        self.assertTrue(fresh_for(private, incoming))
        self.assertEqual(incoming(private), (x, probes, private))

    @given(_atom, _order, _word, _number)
    def test_sort_promises_compose_after_movement(self, x, order, probes, value):
        """Declaring a second independent sort keeps the first and the recorded action."""
        a, b = Name(sort="term"), Name(sort="type")
        first = equivariant(lambda arg: (x, arg), sort=a.sort)
        moved = _permutation(order).apply(first)
        both = equivariant(moved, sort=b.sort)
        for n in (a, b):
            self.assertFalse(support(both, sort=n.sort))
        public = Nom((a, b), both).release()
        call = substitute_many(public, {a: value, b: probes})
        self.assertEqual(call(probes), (dict(zip(_pool, order))[x], probes))
        with self.assertRaises(TypeError):
            support(call, sort=x.sort)

    @given(_order, _atom, _word, _order)
    def test_higher_order_calls_inside_an_explicit_environment(self, names, probe, args, order):
        """A second callback and a returned lambda each have their own captures."""
        slot, x, y, extra = names
        first = lambda arg, *, k: lambda v: k((x, y, arg, v))
        second = lambda value: (extra, value)
        body = closure(lambda fn, k, arg: fn(arg, k=k), slot, x)
        template = Abs(slot, Abs(x, Nom((y,), body)))
        staged = template.instantiate(first).instantiate(second).release()
        call = _permutation(order).apply(staged)
        image = dict(zip(_pool, order))
        self.assertEqual(call(args)(probe), (image[extra], (image[x], image[y], args, probe)))

    @given(_order, _word, _number)
    def test_a_recogniser_never_rewrites_an_argument(self, names, probes, value):
        """Matching a wrapped variable must leave a supplied closure's fields alone."""
        slot, x, *_ = names
        def variable(node):
            return node["var"] if type(node) is dict and "var" in node else None

        fn = closure(lambda saved, call, arg: (saved, call(arg)),
                     {"var": slot}, lambda arg: (x, arg))
        tree = Abs(slot, Abs(x, ({"var": slot}, {"var": x})))
        remaining = tree.instantiate(fn, variable=variable)
        # The second pass sees the supplied record. Its var is still slot.
        call, number = remaining.instantiate(value, variable=variable)
        self.assertEqual((call(probes), number), (({"var": slot}, (x, probes)), value))

    @settings(max_examples=8, deadline=None)
    @given(st.integers(1050, 1600), _word, _atom)
    def test_deep_incoming_callback(self, depth, captures, probe):
        """Recording freshness inside a deeply nested argument stays stack safe."""
        slot, x = _a, _b
        argument = lambda arg: (x, captures, arg)
        for _ in range(depth):
            argument = [argument]
        template = Abs(slot, Abs(x, Nom((x,), slot)))
        result = template.instantiate(argument).instantiate(7).release()
        for _ in range(depth):
            result, = result
        self.assertEqual(result(probe), (x, captures, probe))


class SemanticSubstitution(TestCase):
    @given(_table, _atom, _atom, _number)
    def test_context_update(self, values, target, read, increment):
        """The replacement may read the old value of the variable it updates."""
        environment = dict(zip(_pool, values))
        replacement = lambda ctx: ctx(target) + ctx(read) + increment
        lookup = substitute_context(environment.__getitem__, target, replacement)
        expected = environment.copy()
        expected[target] += environment[read] + increment
        self.assertEqual([lookup(n) for n in _pool], list(expected.values()))

    @given(_table, _atom, _atom, _word)
    def test_semantic_term(self, values, target, source, uses):
        """Evaluation after substitution agrees with direct replacement of occurrences."""
        lookup = dict(zip(_pool, values)).__getitem__
        term = lambda env: [env(x) for x in uses]
        result = substitute_term(term, target, lambda env: env(source))
        self.assertEqual(result(lookup), [lookup(source if x == target else x) for x in uses])

    @given(_table, _atom, _atom, _atom, _word)
    def test_order_of_updates(self, values, first, second, source, uses):
        """The second substitution also acts on the term inserted by the first."""
        lookup = dict(zip(_pool, values)).__getitem__
        term = lambda env: tuple(env(x) for x in uses)
        updated = substitute_term(term, first, lambda env: env(source))
        updated = substitute_term(updated, second, lambda env: 2 * env(second))
        names = [source if x == first else x for x in uses]
        self.assertEqual(updated(lookup),
                         tuple(lookup(x) * (2 if x == second else 1) for x in names))


class DeepFunctions(TestCase):
    """Library-generated function layers can grow independently of the user's code."""

    @settings(max_examples=12, deadline=None)
    @given(st.integers(1000, 1600), _atom, _atom, _order)
    def test_wrapped_calls(self, depth, x, arg, order):
        """Many support declarations, actions and partial applications still call once."""
        calls = []

        def pair(*, value):
            calls.append(value)
            return x, value

        fn = supported(pair, x)
        for _ in range(depth):
            fn = supported(equivariant(fn, sort="other"), x)
        moved = _permutation(order).apply(fn)
        self.assertEqual(moved(value=arg), (dict(zip(_pool, order))[x], arg))
        self.assertEqual(len(calls), 1)

        # Each explicit closure prepends its capture before calling the next.
        collect = lambda *args: args
        for i in range(depth):
            collect = closure(collect, i)
        self.assertEqual(collect(arg), (*range(depth), arg))

    @settings(max_examples=12, deadline=None)
    @given(st.integers(1000, 1600), _word, _atom)
    def test_captured_lambda_under_scopes(self, depth, names, probe):
        """A captured name follows a shadowing binder through the entire argument tree."""
        x = _a
        fn = lambda arg: (x, names, arg)
        body = fn
        for _ in range(depth):
            body = [body]
        local, opened = Abs(x, Abs(x, body)).instantiate(x).open()
        for _ in range(depth):
            opened, = opened
        expected = [local if n == x else n for n in names]
        self.assertEqual(opened(probe), (local, expected, probe))

    @settings(max_examples=12, deadline=None)
    @given(st.integers(1000, 1800), _number, _number)
    def test_lazy_updates(self, depth, initial, increment):
        """Skipped updates stay lazy. A hit sees precisely the previous context."""
        def unused(_):
            raise AssertionError("a skipped replacement was evaluated")

        base = lambda name: initial
        get = lambda env: env(_a)
        change = lambda env: env(_a) + increment
        lookup = substitute_context(base, _a, change)
        term = substitute_term(get, _a, change)
        for _ in range(depth):
            # Support declarations deliberately interrupt the update chains.
            lookup = supported(substitute_context(lookup, _b, unused), _a, _b)
            term = supported(substitute_term(term, _b, unused), _a, _b)
        self.assertEqual(lookup(key=_c), initial)
        self.assertEqual(lookup(_a), initial + increment)
        self.assertEqual(term(base), initial + increment)
