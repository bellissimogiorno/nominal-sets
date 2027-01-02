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
        self.assertRaises(CaptureError, identity.open_at, outside)

    def test_reject_record_that_regenerates_names(self):
        @dataclass(frozen=True)
        class Regenerates:
            name: Name

            def __post_init__(self):
                object.__setattr__(self, "name", Name())

        self.assertRaises(TypeError, Permutation().apply, Regenerates(Name()))

    def test_single_name_checks_all_arguments_and_honours_the_recogniser(self):
        x, y = Name(), Name()
        self.assertRaisesRegex(ValueError, "NaN", substitute_many, x, {x: 1, y: float("nan")})
        self.assertRaisesRegex(TypeError, "Name", substitute_many, x, {x: 1, "y": 2})
        self.assertRaises(CaptureError, Abs(x, x).instantiate, y, variable=lambda _: None)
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
        self.assertRaises(ValueError, Name, sort="")
        self.assertRaises(TypeError, Name, 123)
        self.assertRaises(TypeError, Abs, "x", 1)
        self.assertRaises(ValueError, Nom, (x, x), x)
        self.assertRaises(ValueError, Abs(x, x).open_at, t)
        self.assertRaises(ValueError, swap, x, x, t)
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
        self.assertRaises(TypeError, hash, left)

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
            self.assertRaises(TypeError, support, x)
        self.assertRaises(ValueError, alpha_key, float("nan"))
        cycle = []
        cycle.append(cycle)
        self.assertRaises(ValueError, support, cycle)
        self.assertRaises(ValueError, Permutation().apply, cycle)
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
        self.assertRaises(TypeError, substitute, Var(x), x, 1, variable=lambda _: "x")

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
        self.assertRaises(CaptureError, Abs(x, (Var(x), x)).instantiate, replacement, variable=variable)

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
        self.assertRaises(CaptureError, m.release)
        self.assertRaises(TypeError, m.bind, lambda x: x)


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

    def test_fixed_points_reserve_their_target_in_partial_maps(self):
        x, y = Name(), Name()
        for pairs in ({x: x, y: x}, {y: x, x: x}):
            self.assertRaisesRegex(ValueError, "two inputs", Permutation.from_partial, pairs)
        self.assertEqual(Permutation.swap(x, x).mapping, {})
        self.assertEqual(Permutation.from_partial({x: x}).mapping, {})

    def test_permutation_factories_respect_subclass_constructors(self):
        class Custom(Permutation):
            def __init__(self, mapping):
                super().__init__(mapping)
                self.supplied = mapping

        x, y, z = Name(), Name(), Name()
        self.assertEqual(Custom.swap(x, x).supplied, {x: x})
        p = Custom.from_partial({x: y, z: z})
        self.assertEqual(p.supplied, {x: y, y: x, z: z})
        self.assertEqual(p.mapping, {x: y, y: x})

    def test_batches_consume_ordered_edits_once(self):
        x, y, z = Name("x"), Name("x"), Name("x")
        a, b = Name(sort="type"), Name(sort="type")
        pairs = [(x, y), (a, b), (x, x), (y, z), (b, a)]
        batch = Permutation.from_swaps(iter(pairs))
        steps = (Permutation.swap(*pair) for pair in pairs)
        self.assertEqual(batch, Permutation.compose(steps))
        self.assertEqual(batch.mapping, {x: z, y: x, z: y})
        self.assertEqual(batch.apply((x, y, z, a, b)), (z, x, y, a, b))
        self.assertEqual(Permutation.from_swaps(reversed(pairs)), batch.inverse())

    def test_one_edit_uses_the_same_validation_as_a_stream(self):
        a, b = Name(), Name()
        action = Permutation.swap(a, b)
        for sequence in list, tuple, iter:
            self.assertEqual(Permutation.from_swaps(sequence([[a, b]])), action)
            self.assertEqual(Permutation.compose(sequence([action])), action)
            self.assertRaises(TypeError, Permutation.compose, sequence([None]))
            self.assertRaises(TypeError, Permutation.from_swaps, sequence([(a,)]))
            self.assertRaises(ValueError, Permutation.from_swaps, sequence([(a, Name(sort="type"))]))

    def test_composition_matches_pointwise_action_for_overlapping_cycles(self):
        names = tuple(Name() for _ in range(4))
        actions = [Permutation(dict(zip(names, order))) for order in permutations(names)]
        for p in actions:
            for q in actions:
                images = tuple(q.apply(p.apply(n)) for n in names)
                expected = Permutation(dict(zip(names, images)))
                self.assertEqual(p.then(q), expected)
                self.assertEqual(Permutation.compose([p, q]), expected)
                self.assertEqual(Permutation.compose([p, q, expected.inverse()]), Permutation())

    def test_cancelled_batch_still_checks_and_snapshots_the_input(self):
        x, y = Name(), Name()
        for batch in (Permutation.compose([]), Permutation.from_swaps([]),
                      Permutation.from_swaps([(x, y), (y, x)])):
            self.assertEqual(batch.mapping, {})
            shared = [x]
            result = batch.apply((shared, shared))
            shared.clear()
            self.assertIs(result[0], result[1])
            self.assertEqual(result[0], [x])
            shared.append(shared)
            self.assertRaises(ValueError, batch.apply, shared)

    def test_batch_observes_data_at_apply_and_transports_callbacks_lazily(self):
        x, y, z = Name(), Name(), Name()
        calls = []

        def ask(argument):
            calls.append(argument)
            return x, argument

        rows = [x]
        batch = Permutation.from_swaps([(x, y), (y, z)])
        rows.append(y)
        moved, fn = batch.apply((rows, ask))
        self.assertEqual(moved, [z, x])
        self.assertFalse(calls)
        self.assertEqual(fn(z), (z, z))
        self.assertEqual(calls, [x])

    def test_batch_inputs_preserve_order_and_validate_each_step(self):
        x, y, t = Name(), Name(), Name(sort="type")
        p = Permutation.swap(x, y)
        for malformed in ({(x, y)}, {x: y}, "", [x], [(x,)], [{x: y, y: x}], [(x, "y")]):
            self.assertRaises(TypeError, Permutation.from_swaps, malformed)
        for malformed in ({p}, {p: x}, "", [p, (x, y)]):
            self.assertRaises(TypeError, Permutation.compose, malformed)
        self.assertRaises(ValueError, Permutation.from_swaps, [(x, t), (t, x)])

    def test_batch_factories_validate_subclasses_and_call_their_constructors(self):
        x, y = Name(), Name()

        class Custom(Permutation):
            def __init__(self, mapping):
                super().__init__(mapping)
                self.supplied = mapping

        class Broken(Permutation):
            def __init__(self):
                object.__setattr__(self, "mapping", {x: y})

        p = Custom.from_swaps([(x, y)])
        self.assertEqual(p.supplied, {x: y, y: x})
        self.assertEqual(Custom.compose([p, p]).supplied, {})
        self.assertRaises(ValueError, Permutation.compose, [Broken()])
        self.assertRaises(ValueError, p.then, Broken())
        self.assertEqual(p.inverse().apply(y), x)
        self.assertEqual(p.without_block([]).apply(x), y)

    def test_a_partial_subclass_map_cannot_escape_as_a_permutation(self):
        x, y = Name(), Name()

        class Partial(Permutation):
            def __init__(self):
                object.__setattr__(self, "mapping", {x: y})

        bad = Partial()
        for value in (x, (x,), 1, lambda: x):
            self.assertRaises(ValueError, bad.apply, value)
        self.assertRaises(ValueError, bad.inverse)
        self.assertRaises(ValueError, bad.without_block, ())

    def test_cached_inverse_works_after_either_direction_is_released(self):
        import gc
        from weakref import ref

        x, y, z = Name(), Name(), Name()
        p = Permutation({x: y, y: z, z: x})
        back = p.inverse()
        self.assertIs(p.inverse(), back)
        self.assertIs(back.inverse(), p)
        previous = ref(p)
        del p
        gc.collect()
        self.assertIsNone(previous())
        self.assertEqual(back.apply((x, y, z)), (z, x, y))
        self.assertEqual(back.inverse().apply((x, y, z)), (y, z, x))
        self.assertIs(back.inverse().inverse(), back)
        self.assertIs(back.inverse(), back.inverse())

    def test_bound_inverse_survives_alternating_ownership(self):
        import gc
        from weakref import ref

        row = tuple(Name() for _ in range(17))
        shifted = row[1:] + row[:1]
        action = Permutation(dict(zip(row, shifted)))
        for turn in range(8):
            previous = ref(action)
            reverse = action.inverse().inverse
            del action
            gc.collect()
            self.assertIsNone(previous())
            restored = reverse()
            self.assertIs(reverse(), restored)
            action = restored.inverse()
            self.assertIs(action.inverse(), restored)
            self.assertEqual(action.apply(shifted if turn % 2 == 0 else row),
                             row if turn % 2 == 0 else shifted)
            del reverse, restored

    def test_inverse_revalidates_subclasses_after_a_successful_call(self):
        class Custom(Permutation):
            def __getattr__(self, name):
                return None

            def undo(self):
                return super().inverse()

        x, y, z = Name(), Name(), Name()
        action = Custom({x: y, y: z, z: x})
        self.assertEqual(action.undo().apply(y), x)
        object.__setattr__(action, "mapping", {x: y})
        self.assertRaises(ValueError, action.inverse)
        self.assertRaises(ValueError, action.undo)
        self.assertRaises(ValueError, Permutation.inverse, action)

    def test_nested_inversion_during_a_point_lookup_keeps_the_complete_index(self):
        from unittest.mock import patch
        from operator import indexOf

        row = tuple(Name() for _ in range(21))
        shifted = row[1:] + row[:1]
        for earlier in range(2):
            action = Permutation(dict(zip(row, shifted)))
            callback = action.apply(lambda x: row.index(x))
            if earlier:
                self.assertEqual(callback(shifted[1]), 1)
            saved = []

            def during_scan(values, name):
                saved.append(action.inverse())
                return indexOf(values, name)

            with patch("nominal_sets._core.indexOf", during_scan):
                self.assertEqual(callback(shifted[3]), 3)
            self.assertEqual(len(saved), 1)
            self.assertIs(action.inverse(), saved[0])
            self.assertIs(saved[0].inverse(), action)

    def test_inverse_with_swaps_on_both_sides_of_a_long_cycle(self):
        a, b, c, d, e, f, g, h = (Name() for _ in range(8))
        before = a, b, c, d, e, f, g, h
        after = b, a, d, e, f, c, h, g
        p = Permutation(dict(zip(before, after)))
        probe = p.apply(lambda n: n is f)
        self.assertTrue(probe(c))
        self.assertTrue(probe(c))
        self.assertFalse(probe(d))
        self.assertEqual(p.inverse().apply(after), before)
        self.assertIs(p.inverse().inverse(), p)
        self.assertTrue(probe(c))

    def test_inverse_reuses_a_group_of_independent_swaps(self):
        pairs = [(Name(), Name()) for _ in range(50)]
        p = Permutation.from_swaps(pairs)
        self.assertIs(p.inverse(), p)
        self.assertEqual(p.apply([a for a, _ in pairs]), [b for _, b in pairs])

    def test_uniform_action_on_a_tagged_row_and_its_nested_extensions(self):
        a, b = Name(), Name()
        p = Permutation.swap(a, b)
        row = [a, 0, b, "a", None, True]
        for build in list, tuple:
            before = build(row)
            after = p.apply(before)
            self.assertEqual(after, build([b, 0, a, "a", None, True]))
            self.assertIsNot(before, after)
        nested = p.apply([a, 0, row, row])
        self.assertIs(nested[2], nested[3])
        self.assertEqual(nested[2][0], b)
        self.assertRaises(ValueError, p.apply, [a, 0, float("nan")])
        self.assertRaises(TypeError, p.apply, [a, 0, {a: b}])

    def test_two_saved_predecessors_survive_explicit_inversion_and_copying(self):
        row = tuple(Name() for _ in range(512))
        p = Permutation(dict(zip(row, row[1:] + row[:1])))
        lookup = p.apply(lambda n: row.index(n))
        self.assertEqual(lookup(row[83]), 82)
        self.assertEqual(lookup(row[469]), 468)
        for candidate in (copy(p), p):
            self.assertEqual(candidate.inverse().apply(row[1:] + row[:1]), row)
            self.assertIs(candidate.inverse().inverse(), candidate)
        rebuilt, names = loads(dumps((p, row)))
        self.assertEqual(rebuilt.inverse().apply(names[1:] + names[:1]), names)

    def test_partial_maps_and_inverses(self):
        a, b, c, d = (Name() for _ in range(4))
        self.assertRaises(ValueError, Permutation, {a: b})
        self.assertRaises(ValueError, Permutation.from_partial, {a: b, c: b})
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
