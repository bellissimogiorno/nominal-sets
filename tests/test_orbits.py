"""Check that rules work consistently when the names in their inputs change.

https://github.com/bellissimogiorno/nominal/blob/master/src/Language/Nominal/Equivar.hs

See ../docs/CORE.md#rules-that-work-for-any-fresh-names
https://github.com/bellissimogiorno/nominal-sets/blob/main/docs/CORE.md#rules-that-work-for-any-fresh-names
"""

if __name__ == "__main__":
    from pathlib import Path
    from runpy import run_path
    helper = Path(__file__).resolve().with_name("_direct.py")
    if not helper.is_file():
        raise SystemExit(f"No tests ran. Incomplete source tree. Restore {helper}.")
    run = run_path(str(helper))["run"]
    raise SystemExit(run(__file__, __doc__))

from itertools import islice
import unittest

from nominal_sets import Abs, Name, Nom, OrbitMap, orbit_representatives


class Representatives(unittest.TestCase):
    def test_keep_first_of_each_orbit_lazily(self):
        a, b = Name(), Name()
        loop, edge = [a, a], [a, b]

        def values():
            yield loop
            yield [b, b]
            yield edge
            yield [b, a]

        representatives = orbit_representatives(values())
        self.assertIs(next(representatives), loop)
        self.assertIs(next(representatives), edge)
        with self.assertRaises(StopIteration):
            next(representatives)

    def test_binding_distinguishes_orbits_and_vacuous_locals_do_not(self):
        a, b = Name(), Name()
        private = Nom((a,), a)
        public = Nom.pure(a)
        values = [private, Nom((b,), b), public, Nom((a,), b)]
        self.assertEqual(list(orbit_representatives(values)), [private, public])

    def test_selecting_one_sort_keeps_other_names_fixed(self):
        x, y = Name(sort="term"), Name(sort="term")
        a, b = Name(sort="type"), Name(sort="type")
        values = [(x, a), (y, a), (x, b), (y, b)]
        self.assertEqual(list(orbit_representatives(values)), [(x, a)])
        self.assertEqual(list(orbit_representatives(values, sort="term")), [(x, a), (x, b)])

    def test_invalid_sort_is_rejected_even_without_rules(self):
        for sort, error in (("", ValueError), (0, TypeError)):
            with self.subTest(sort=sort):
                self.assertRaises(error, OrbitMap, sort=sort)
                with self.assertRaises(error):
                    list(orbit_representatives([], sort=sort))


class TotalOrbitMaps(unittest.TestCase):
    def test_sequence_rules_keep_fixed_sorts_and_copy_mutable_answers(self):
        from nominal_sets import Permutation, orbit_key

        x, y, z = Name("x"), Name("x"), Name("x", sort="type")
        for seq in (tuple, list):
            key, query = seq((x, z, y, x)), seq((y, z, x, y))
            self.assertEqual(orbit_key(key, sort="default"), (
                ("variable", "default", 0), ("variable", "default", 1),
                (seq, (0, z, 1, 0))))
            rule = OrbitMap([(key, [y, z, y, x])], sort="default")
            answer = rule[query]
            self.assertEqual(answer, [x, z, x, y])
            answer.clear()
            self.assertEqual(rule[query], [x, z, x, y])
            swapped = Permutation.from_partial({x: y, y: x}).apply(key)
            self.assertEqual(swapped, query)
            self.assertIs(type(swapped), seq)

    def test_never_unpack_strings_or_dictionary_keys_as_rules(self):
        x, y = Name(), Name()
        for bad in (["ab"], [{"x": True, "y": False}], {("a", 1)}, [[x]],
                    frozenset([(x, True), (y, False)]), [b"xy"]):
            with self.subTest(bad=bad), self.assertRaisesRegex(TypeError, "pair"):
                OrbitMap(bad)
        mapping = {x: True, y: False}
        for pairs in (mapping, mapping.items(), iter([[x, True], [y, False]])):
            self.assertIs(OrbitMap(pairs)[x], False)

    def test_iteration_visits_only_explicit_keys_and_returns_copies(self):
        x, y = Name(), Name()
        for table in (OrbitMap(), OrbitMap(default=False)):
            # Bound iteration in case Python falls back to table[0], table[1],
            # ... again. A map with a default would never stop.
            self.assertEqual(list(islice(table, 1)), [])
            table[[x]] = True
            table["other"] = True
            table[[y]] = True
            keys = list(islice(table, 3))
            self.assertEqual(keys, [[y], "other"])
            keys[0].clear()
            backwards = list(islice(reversed(table), 3))
            self.assertEqual(backwards, ["other", [y]])
            backwards[1].clear()
            self.assertEqual(list(table.items()), [([y], True), ("other", True)])

    def test_single_rule_can_compare_all_atom_pairs(self):
        a, b, c = Name(), Name(), Name()
        equal = OrbitMap([((a, a), True)], default=False)
        self.assertTrue(equal[c, c])
        self.assertFalse(equal[b, c])
        self.assertIn((b, b), equal)
        self.assertNotIn((b, c), equal)
        equal[c, c] = False
        self.assertEqual(len(equal), 0)
        self.assertFalse(equal[a, a])

    def test_none_is_a_real_fallback_and_partial_lookup_still_raises(self):
        partial = OrbitMap()
        total = OrbitMap(default=None)
        self.assertFalse(hasattr(partial, "default"))
        self.assertIsNone(total.default)
        self.assertIsNone(total["missing"])
        with self.assertRaises(KeyError):
            _ = partial["missing"]
        self.assertNotEqual(partial, total)
        partial["missing"] = None
        self.assertIn("missing", partial)

    def test_default_and_results_must_be_equivariant(self):
        x, y = Name(), Name()
        self.assertRaisesRegex(ValueError, "default", OrbitMap, default=Abs(x, y))
        fallback = Abs(x, x)
        table = OrbitMap([(x, x)], default=fallback)
        self.assertEqual(table["missing"], fallback)
        with self.assertRaisesRegex(ValueError, "free name"):
            table[x] = y
        self.assertIs(table[y], y)
        table[y] = Abs(y, y)
        self.assertNotIn(x, table)
        self.assertEqual(table[x], fallback)

    def test_default_compares_by_nominal_structure_including_scalar_types(self):
        table = OrbitMap([("x", 0), ("y", False)], default=False)
        self.assertEqual(list(table.items()), [("x", 0)])
        self.assertIs(type(table["x"]), int)
        self.assertIs(table["y"], False)
        self.assertNotEqual(OrbitMap(default=False), OrbitMap(default=0))

    def test_moving_one_sort_leaves_constants_intact(self):
        x, y = Name(sort="term"), Name(sort="term")
        a, b = Name(sort="type"), Name(sort="type")
        table = OrbitMap(default=a, sort="term")
        table[x, a] = (x, b)
        self.assertEqual(table[y, a], (y, b))
        self.assertIs(table[y, b], a)
        with self.assertRaises(ValueError):
            table[x, b] = y
        self.assertRaises(ValueError, OrbitMap, default=x, sort="term")

    def test_no_mutable_alias_to_a_rule_or_its_default(self):
        x, y = Name(), Name()
        key, result, default = [x], {"answer": [x]}, {"answer": []}
        table = OrbitMap([(key, result)], default=default)
        key.clear()
        result["answer"].clear()
        default["answer"].append(y)
        snapshot_key, snapshot_value = next(table.items())
        snapshot_key.clear()
        snapshot_value["answer"].append(y)
        table.default["answer"].append(x)
        table[[]]["answer"].append(x)
        self.assertEqual(list(table.items()), [([x], {"answer": [x]})])
        self.assertEqual(table[[y]], {"answer": [y]})
        self.assertEqual(table.default, {"answer": []})

    def test_last_representative_wins_and_items_round_trip(self):
        x, y, z = Name(), Name(), Name()
        table = OrbitMap([(x, [x]), ("k", [0]), (z, [z, z])], default=[])
        self.assertEqual(list(table.items()), [(z, [z, z]), ("k", [0])])
        self.assertEqual(table[y], [y, y])
        self.assertEqual(OrbitMap(table.items(), default=table.default), table)

    def test_rule_indexes_distinct_names_in_key_order_and_rejects_a_bad_update(self):
        x, y, z, a, b, c = (Name() for _ in range(6))
        table = OrbitMap()
        key = {"last": z, "first": (x, y, x)}
        table[key] = [z, x, z]
        # A new rule for this orbit must not introduce an unrelated name.
        with self.assertRaisesRegex(ValueError, "absent from its key"):
            table[key] = [x, a]
        self.assertEqual(table[{"first": (a, b, a), "last": c}], [c, a, c])

    def test_result_can_hide_the_name_supplied_by_another_slot(self):
        x, y, z = Name(), Name(), Name()
        # The answer uses just the last input. The queried last name
        # already occurs bound in the stored result.
        table = OrbitMap([((x, y, z), Abs(x, (x, z)))])
        self.assertEqual(table[y, z, x], Abs(z, (z, x)))
        self.assertEqual(table, OrbitMap([((y, z, x), Abs(z, (z, x)))]))
        self.assertNotEqual(table, OrbitMap([((y, z, x), Abs(z, (z, y)))]))

    def test_a_single_result_can_be_a_slot_or_a_fixed_name(self):
        x, y = Name(), Name()
        tag = Name(sort="tag")
        table = OrbitMap([((x, x, y), y), ((x, y, y), tag)], sort="default")
        self.assertIs(table[y, y, x], x)
        self.assertIs(table[y, x, x], tag)

    def test_comparing_rules_never_calls_a_record_constructor(self):
        from dataclasses import dataclass
        builds = []

        @dataclass(frozen=True)
        class Answer:
            value: Name

            def __post_init__(self):
                builds.append(self.value)

        x, y = Name(), Name()
        left = OrbitMap([(x, Answer(x))])
        right = OrbitMap([(y, Answer(y))])
        builds.clear()
        self.assertEqual(left, right)
        self.assertEqual(builds, [])

    def test_equality_transports_outputs_to_the_same_representative(self):
        a, b, c = Name(), Name(), Name()
        first = OrbitMap([((a, b), a), ((b, b), b)])
        second = OrbitMap([((c, c), c), ((c, a), c)])
        self.assertEqual(first, second)
        second[c, a] = a
        self.assertNotEqual(first, second)
        self.assertNotEqual(OrbitMap(sort="term"), OrbitMap(sort="type"))
        self.assertNotEqual(OrbitMap(), {})
