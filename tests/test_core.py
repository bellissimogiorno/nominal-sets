"""Check how names, renamings and private scopes work with Python values."""

if __name__ == "__main__":
    from pathlib import Path
    from runpy import run_path
    helper = Path(__file__).resolve().with_name("_direct.py")
    if not helper.is_file():
        raise SystemExit(f"No tests ran. Incomplete source tree. Restore {helper}.")
    run = run_path(str(helper))["run"]
    raise SystemExit(run(__file__, __doc__))

from collections import UserDict
from copy import copy, deepcopy
from dataclasses import dataclass
from itertools import permutations
from pickle import dumps, loads
import unittest

from nominal_sets import (
    Abs, CaptureError, Labelled, Name, Nom, OrbitMap, Permutation, alpha_key,
    fresh_for, orbit_key, substitute, substitute_many, support, swap, unify,
)


@dataclass(frozen=True, slots=True)
class Record:
    annotation: object
    body: object


@dataclass(frozen=True, slots=True)
class Var:
    name: Name


def variable(node):
    return node.name if isinstance(node, Var) else None


class NamesAndTerms(unittest.TestCase):
    def test_generic_constructors_with_explicit_type_arguments(self):
        from nominal_sets.graph import Network, Vertex

        name = Name()
        labelled = Labelled[int](name, 1)
        self.assertEqual(labelled, Labelled(name, 1))
        self.assertEqual(support(Vertex[Labelled[int]](labelled)), {name})
        self.assertEqual(Network[int]((1,), ()), Network((1,), ()))
        with self.assertRaises(AttributeError):
            labelled.label = 2

    def test_permutation_copies_preserve_the_relationship_between_names(self):
        a, b = Name(), Name()
        swap_ab = Permutation.swap(a, b)
        self.assertIs(deepcopy(swap_ab).apply(a), b)
        x, y, restored = loads(dumps((a, b, swap_ab)))
        self.assertIsNot(x, a)
        self.assertIsNot(y, b)
        self.assertIs(restored.apply(x), y)
        self.assertIs(restored.apply(y), x)
        with self.assertRaises(TypeError):
            restored.mapping[x] = x

    def test_build_fresh_abstraction(self):
        outside = Name("v", sort="term")
        identity = Abs.fresh(lambda a: (a, outside), hint="v", sort="term")
        self.assertEqual(support(identity), {outside})
        self.assertEqual(identity.instantiate(42), (42, outside))
        with self.assertRaises(CaptureError):
            identity.open_at(outside)

    def test_reject_record_that_regenerates_names(self):
        @dataclass(frozen=True)
        class Regenerates:
            name: Name

            def __post_init__(self):
                object.__setattr__(self, "name", Name())

        with self.assertRaises(TypeError):
            Permutation().apply(Regenerates(Name()))

    def test_single_name_checks_all_arguments_and_honours_the_recogniser(self):
        x, y = Name(), Name()
        with self.assertRaisesRegex(ValueError, "NaN"):
            substitute_many(x, {x: 1, y: float("nan")})
        with self.assertRaisesRegex(TypeError, "Name"):
            substitute_many(x, {x: 1, "y": 2})
        with self.assertRaises(CaptureError):
            Abs(x, x).instantiate(y, variable=lambda _: None)
        self.assertEqual(substitute(y, x, 1, variable=lambda _: x), 1)
        self.assertIs(substitute(x, x, y, variable=lambda _: None), x)
        self.assertIs(Abs(x, x).instantiate(y), y)

    def test_identity_survives_copy_but_not_freshening(self):
        x = Name("x", sort="term")
        self.assertNotEqual(x, Name("x", sort="term"))
        self.assertEqual(x.fresh().sort, x.sort)
        self.assertEqual(x.fresh().hint, x.hint)
        self.assertNotEqual(x.fresh(), x)
        self.assertIs(deepcopy(x), x)
        self.assertIs(copy(x), x)
        a, b = loads(dumps((x, x)))
        self.assertIs(a, b)
        self.assertIsNot(a, x)

    def test_validation(self):
        x, t = Name(), Name(sort="type")
        with self.assertRaises(ValueError):
            Name(sort="")
        with self.assertRaises(TypeError):
            Name(123)
        with self.assertRaises(TypeError):
            Abs("x", 1)
        with self.assertRaises(ValueError):
            Nom((x, x), x)
        with self.assertRaises(ValueError):
            Abs(x, x).open_at(t)
        with self.assertRaises(ValueError):
            swap(x, x, t)
        with self.assertRaises(TypeError):
            Permutation.swap(x, x).mapping[x] = x

    def test_dataclass_support_and_semantic_annotation(self):
        x, y, t = Name("x"), Name("y"), Name("t", sort="type")
        left = Abs(x, Record(t, (x, y)))
        right = Abs(x.fresh(), Record(t, (x, y)))
        self.assertTrue(fresh_for(x, left))
        self.assertFalse(fresh_for(x, right))
        self.assertEqual(support(left), {y, t})
        self.assertEqual(support(right), {x, y, t})
        self.assertNotEqual(left, Abs(x, Record("different", (x, y))))
        self.assertEqual(swap(left, x, y), Abs(y, Record(t, (y, x))))

    def test_hashable_keys_and_sorts(self):
        x, y, z = Name(), Name(), Name()
        left, right = Abs(x, [x, y]), Abs(z, [z, y])
        self.assertEqual({alpha_key(left), alpha_key(right)}, {alpha_key(right)})
        self.assertNotEqual(alpha_key(left), alpha_key(Abs(y, [y, x])))
        self.assertEqual(orbit_key(left), orbit_key(Abs(y, [y, x])))
        self.assertNotEqual(orbit_key(x), orbit_key(Name(sort="type")))
        self.assertNotEqual(alpha_key(True), alpha_key(1))
        with self.assertRaises(TypeError):
            hash(left)

    def test_records_are_keyed_and_sequences_ordered(self):
        a, b = Name(), Name()
        d = {"x": a, "y": b}
        other = {"y": a, "x": b}
        p = unify(d, other)
        self.assertEqual(p.apply(d), other)
        self.assertEqual(list(p.apply(d)), ["x", "y"])
        self.assertEqual(alpha_key(d), alpha_key(dict(reversed(list(d.items())))))
        self.assertIsNone(unify(d, {"x": a, "z": b}))
        self.assertIsNone(unify([1, 2], [2, 1]))

    def test_reject_unsupported_structures(self):
        @dataclass
        class Mutable:
            value: object

        for x in ({Name()}, {Name(): 0}, Mutable(1), object()):
            with self.assertRaises(TypeError):
                support(x)
        with self.assertRaises(ValueError):
            alpha_key(float("nan"))
        cycle = []
        cycle.append(cycle)
        with self.assertRaises(ValueError):
            support(cycle)
        with self.assertRaises(ValueError):
            Permutation().apply(cycle)
        a = Name()
        shared = [a]
        self.assertEqual(support((shared, shared)), {a})


class SubstitutionTests(unittest.TestCase):
    def test_recogniser_cannot_change_replacements_during_the_walk(self):
        x, y = Name("x"), Name("y")
        replacements = {x: "first", y: "second"}

        def variable(node):
            replacements.clear()
            return node if isinstance(node, Name) else None

        result = substitute_many((y, x, y), replacements, variable=variable)
        self.assertEqual(replacements, {})
        self.assertEqual(result, ("second", "first", "second"))


    def test_single_and_simultaneous(self):
        x, y, z = Name("x"), Name("y"), Name("z")
        self.assertEqual(substitute((x, y), x, (x, y)), ((x, y), y))
        self.assertEqual(substitute_many((x, y), {x: y, y: z}), (y, z))
        self.assertEqual(substitute_many((x, y), {x: y, y: x}), (y, x))
        self.assertEqual(substitute((x, y), x, None), (None, y))

    def test_nested_binders_that_shadow_the_target(self):
        x, y, z = Name(), Name(), Name()
        term = Abs(y, (x, Abs(x, (x, y)), y))
        self.assertEqual(substitute(term, x, y), Abs(z, (y, Abs(x, (x, z)), z)))
        self.assertEqual(support(substitute(term, x, y)), {y})
        self.assertEqual(Abs(x, Abs(x, x)).instantiate(y), Abs(x, x))

    def test_capture_inside_a_group(self):
        a, b, c, d, x = (Name() for _ in range(5))
        term = Nom((a, b), [(x, a), (b, x)])
        new = substitute_many(term, {x: (a, b), a: x})
        self.assertEqual(new, Nom((c, d), [((a, b), c), (d, (a, b))]))
        self.assertEqual(support(new), {a, b})
        self.assertEqual(support(term), {x})

    def test_wrap_data_and_use_a_variable_callback(self):
        x, y, z = Name(), Name(), Name()
        result = Abs(x, Abs(y, (Var(x), Var(y)))).instantiate(Var(y), variable=variable)
        self.assertEqual(result, Abs(z, (Var(y), Var(z))))
        with self.assertRaises(TypeError):
            substitute(Var(x), x, 1, variable=lambda _: "x")

    def test_instantiate_rejects_incomplete_recognisers(self):
        x, y, z = Name(), Name(), Name()
        left = Abs(x, (Var(x), x))
        right = Abs(y, (Var(y), y))
        self.assertEqual(left, right)
        for abstraction in (left, right, Abs(x, x), Abs(x, (Abs(x, x), x))):
            with self.subTest(abstraction=abstraction):
                with self.assertRaisesRegex(CaptureError, "recogniser"):
                    abstraction.instantiate(Var(z), variable=variable)

        # A recogniser that covers both kinds of use can remove this binder.
        def both(node):
            return node if isinstance(node, Name) else variable(node)

        self.assertEqual(left.instantiate(Var(z), variable=both), (Var(z), Var(z)))
        # Free substitution can still intentionally target just the wrappers.
        self.assertEqual(substitute((Var(x), x), x, Var(z), variable=variable),
                         (Var(z), x))

    def test_instantiate_skips_shadowed_and_unused_parameters(self):
        x, y = Name(), Name()
        nested = (Abs(x, (x, Var(x))), Nom((x,), [x, Var(x)]))
        body = (nested, Var(x))
        result = Abs(x, body).instantiate(Var(y), variable=variable)
        self.assertEqual(result, (nested, Var(y)))
        self.assertEqual(Abs(x, Var(y)).instantiate(0, variable=variable), Var(y))

    def test_instantiate_permits_original_name_in_argument(self):
        x, y = Name(), Name()
        replacement = (x, Var(x), y)
        body = (Var(x), Abs(x, x), Abs(y, Var(x)))
        result = Abs(x, body).instantiate(replacement, variable=variable)
        self.assertEqual(result, (replacement, Abs(x, x), Abs(Name(), replacement)))
        self.assertEqual(support(result), {x, y})
        # The original name in the argument cannot excuse a missed use.
        with self.assertRaises(CaptureError):
            Abs(x, (Var(x), x)).instantiate(replacement, variable=variable)

    def test_map_avoids_capturing_a_name_from_a_closure(self):
        x, y = Name(), Name()
        self.assertEqual(Abs(x, x).map(lambda a: (x, a)), Abs(y, (x, y)))
        self.assertEqual(Nom((x,), x).map(lambda a: (x, a)), Nom((y,), (x, y)))

    def test_mapping_and_composition_of_scopes(self):
        m = Nom.fresh()
        self.assertEqual(m, m)
        self.assertEqual(m.map(lambda a: a), m)
        self.assertEqual(m.bind(Nom.pure), m)
        self.assertTrue(m.map(lambda a: (a, a)).map(lambda t: t[0] == t[1]).release())
        shared = m.map(lambda a: (a, a))
        independent = m.bind(lambda a: m.map(lambda b: (a, b)))
        self.assertNotEqual(shared, independent)
        self.assertTrue(independent.map(lambda t: t[0] != t[1]).release())
        with self.assertRaises(CaptureError):
            m.release()
        with self.assertRaises(TypeError):
            m.bind(lambda x: x)


class PermutationTests(unittest.TestCase):
    def test_completing_a_permutation_leaves_the_input_mapping_unchanged(self):
        x, y, z = Name(), Name(), Name()
        for container in (dict, UserDict):
            with self.subTest(container=container):
                edges = container({x: y, y: z})
                cycle = Permutation.from_partial(edges)
                self.assertEqual(edges, {x: y, y: z})
                edges[z] = x
                direct = Permutation(edges)
                edges.clear()
                self.assertEqual(direct, cycle)
                self.assertEqual(direct.apply((x, y, z)), (y, z, x))

    def test_partial_maps_and_inverses(self):
        a, b, c, d = (Name() for _ in range(4))
        with self.assertRaises(ValueError):
            Permutation({a: b})
        with self.assertRaises(ValueError):
            Permutation.from_partial({a: b, c: b})
        p = Permutation.from_partial({a: b, b: c, d: d})
        self.assertEqual(p.apply((a, b, c, d)), (b, c, a, d))
        self.assertEqual(p.then(p.inverse()), Permutation())
        self.assertEqual(p, Permutation({a: b, b: c, c: a}))

    def test_equivariance_for_all_permutations_of_four_names(self):
        names = tuple(Name() for _ in range(4))
        a, b, c, d = names
        x = Record(a, Abs(b, Nom((d,), [b, c, a, c, d])))
        y = (b, d)
        q = Permutation.swap(a, c)
        for order in permutations(names):
            p = Permutation(dict(zip(names, order)))
            self.assertEqual(p.inverse().apply(p.apply(x)), x)
            self.assertEqual(p.then(q).apply(x), q.apply(p.apply(x)))
            self.assertEqual(support(p.apply(x)), {p.apply(n) for n in support(x)})
            self.assertEqual(p.apply(substitute(x, a, y)),
                             substitute(p.apply(x), p.apply(a), p.apply(y)))
            witness = unify(x, p.apply(x))
            self.assertEqual(witness.apply(x), p.apply(x))


class OrbitMapTests(unittest.TestCase):
    def test_mutating_the_input_cannot_introduce_new_names(self):
        a, b = Name(), Name()
        result = [a]
        rules = OrbitMap([(a, result)])
        result.append(b)
        self.assertEqual(rules[b], [b])
        rules[b].clear()
        self.assertEqual(rules[a], [a])

    def test_transport_and_overwrite(self):
        a, b, c, d = (Name() for _ in range(4))
        table = OrbitMap([((a, a), "same"), ((a, b), (b, a))])
        self.assertEqual(table[c, c], "same")
        self.assertEqual(table[c, d], (d, c))
        table[b, c] = b
        self.assertEqual(table[d, a], d)
        self.assertEqual(len(table), 2)
        self.assertIn((a, b), table)
        self.assertNotIn((a,), table)
        with self.assertRaises(KeyError):
            _ = table[a]

    def test_bound_names_in_outputs_and_keys(self):
        a, b, c = Name(), Name(), Name()
        table = OrbitMap()
        with self.assertRaises(ValueError):
            table[(a, b)] = c
        table[Abs(a, (a, b))] = Abs(c, (b, c))
        self.assertEqual(table[Abs(c, (c, a))], Abs(b, (a, b)))
        self.assertNotIn(Abs(c, (c, c)), table)
