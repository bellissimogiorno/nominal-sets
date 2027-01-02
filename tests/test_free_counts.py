"""Count free uses of names in shared data and under binders."""

if __name__ == "__main__":
    from pathlib import Path
    from runpy import run_path
    helper = Path(__file__).resolve().with_name("_direct.py")
    if not helper.is_file():
        raise SystemExit(f"No tests ran. Incomplete source tree. Restore {helper}.")
    run = run_path(str(helper))["run"]
    raise SystemExit(run(__file__, __doc__))

from unittest import TestCase

from nominal_sets import (
    Abs, Name, Nom, closure, equivariant, filter_apart, free_counts, freshen, support, supported,
)


class FreeCounts(TestCase):
    def test_restarting_a_small_scan_keeps_first_use_order_and_exact_counts(self):
        x, y, z = Name(), Name(), Name()
        body = [x, [y, y], Abs(y, [y, z]), y]
        value = [z, Abs(x, body), Nom((z,), body)]
        self.assertEqual(freshen(value)._names, (z, y, x))
        self.assertEqual(free_counts(value), {z: 2, y: 6, x: 1})
        self.assertEqual(support(value), {x, y, z})

    def test_an_empty_branch_can_become_visible_after_leaving_its_parent(self):
        x, y, z = Name(), Name(), Name()
        body = [*range(24), x, y]
        hidden = Abs(y, [Abs(x, body), Abs(x, body)])
        # At the same depth the next enclosing binder hides a different name.
        visible = Abs(z, [Abs(x, body), Abs(x, body), Abs(y, body)])
        value = [z, hidden, visible]
        self.assertEqual(free_counts(value), {z: 1, y: 2, x: 1})
        self.assertEqual(freshen(value)._names, (z, y, x))

    def test_a_reused_declaration_must_also_hide_names_first_seen_later(self):
        names = tuple(Name() for _ in range(40))
        marker = Name()
        shared = [(i,) for i in range(24)]
        value = [marker, shared, [shared]]
        value.extend(Nom(names, (n, shared)) for n in names)
        value.extend([names[-1], names[0]])
        self.assertEqual(free_counts(value), {marker: 1, names[-1]: 1, names[0]: 1})
        self.assertEqual(freshen(value)._names, (marker, names[-1], names[0]))

    def test_callbacks_can_vary_in_which_possible_uses_are_visible(self):
        def opaque():
            self.fail("a support query called the function")

        x, y = Name(sort="term"), Name(sort="type")
        shared = [(i,) for i in range(24)]
        a = equivariant(opaque, sort="term")
        b = equivariant(opaque, sort="type")
        closed = [shared, [shared], Abs(y, a), Abs(x, b)]
        self.assertEqual(filter_apart([x, y], [closed]), [closed])
        for callback in (a, b):
            with self.assertRaisesRegex(TypeError, "opaque"):
                filter_apart([x, y], [[closed, callback]])
            self.assertEqual(filter_apart([x, y], [[closed, callback, x]]), [])

    def test_a_callback_can_exclude_a_sort_and_one_particular_name(self):
        def opaque():
            self.fail("a support query called the function")

        slot, binder = Name(), Name()
        template = Abs(slot, Abs(binder, slot))
        partial = equivariant(opaque, sort="type")
        x, f = template.instantiate(partial).open()
        y, g = template.instantiate(partial).open()
        shared = [(i,) for i in range(24)]
        query = [x, y, Name(sort="type")]
        closed = [shared, [shared], Abs(y, f), Abs(x, g)]
        self.assertEqual(filter_apart(query, [closed]), [closed])
        with self.assertRaisesRegex(TypeError, "opaque"):
            filter_apart(query, [[closed, Abs(x, f)]])

    def test_each_growing_prefix_can_have_a_later_consumer(self):
        x, a, b = Name(), Name(), Name()
        layers = []
        names = [Name() for _ in range(640)]
        branch = x
        for n in names:
            branch = (n, Abs(a, branch), Nom([b], branch))
            layers.append(branch)
        # We need every prefix again after the first traversal. A name
        # occurs 1 + 2 + ... times, starting where it was introduced.
        data = [branch, *layers[:-1]]
        expected = {n: (1 << (len(names) - i)) - 1 for i, n in enumerate(names)}
        expected[x] = (1 << (len(names) + 1)) - 2
        self.assertEqual(support(data), expected.keys())
        self.assertEqual(free_counts([data] * 3), {n: 3 * k for n, k in expected.items()})
        self.assertEqual(freshen(data)._names, (*reversed(names), x))

    def test_first_free_path_can_move_past_a_later_field(self):
        names = [Name() for _ in range(601)]
        unused = Name()
        tree = names[0]
        for before, after in zip(names, names[1:]):
            # The preceding name is now hidden on the left only.
            tree = (Abs(before, tree), after, Nom([unused], tree))
        expected = {n: 1 << max(0, 599 - i) for i, n in enumerate(names)}
        order = (*names[:-2], names[-1], names[-2])
        self.assertEqual(free_counts(tree), expected)
        self.assertEqual(tuple(free_counts(tree)), order)
        self.assertEqual(freshen(tree)._names, order)

    def test_many_simultaneous_shadows_with_long_edges(self):
        names = [Name("x") for _ in range(100)]
        unused = Name("x")
        layers = [names]
        ways_down = [1]
        for i, n in enumerate(names):
            # All names can still occur at the bottom. An edge to a much
            # earlier layer keeps several differently bound paths live.
            layers.append((n, Abs(n, layers[-1]), Abs(unused, layers[-1]), layers[i // 2]))
            ways_down.append(2 * ways_down[-1] + ways_down[i // 2])
        ways_in = [0] * len(names) + [1]
        expected = {}
        for i in reversed(range(len(names))):
            incoming = ways_in[i + 1]
            # One use here, plus every bottom use except those reached
            # via the one edge that binds this particular name.
            expected[names[i]] = incoming + ways_down[-1] - incoming * ways_down[i]
            ways_in[i] += 2 * incoming
            ways_in[i // 2] += incoming
        self.assertEqual(support(layers[-1]), set(names))
        self.assertEqual(list(free_counts(layers[-1]).items()), list(expected.items()))
        self.assertEqual(freshen(layers[-1])._names, tuple(expected))

    def test_a_second_declaration_does_not_remove_a_path_twice(self):
        names = [Name() for _ in range(150)]
        unused = Name()
        layers = [names]
        answers = [dict.fromkeys(names, 1)]
        for i, n in enumerate(names):
            left = Abs(n, Abs(n, layers[-1]))
            layers.append((n, left, Abs(unused, layers[-1]), layers[i // 2]))
            previous = answers[-1]
            earlier = answers[i // 2]
            # Exactly one branch hides n, even with both binders on it.
            row = {k: 2 * previous[k] + earlier[k] for k in names}
            row[n] = 1 + previous[n] + earlier[n]
            answers.append(row)
        tree = layers[-1]
        expected = {n: 3 * answers[-1][n] for n in reversed(names)}
        self.assertEqual(list(free_counts([tree] * 3).items()), list(expected.items()))
        self.assertEqual(freshen(tree)._names, tuple(expected))

    def test_shared_graph_still_checks_the_last_field_and_later_edits(self):
        x, a, b = Name(), Name(), Name()
        tree = x
        for _ in range(200):
            tree = (Name(), Abs(a, tree), Abs(b, tree))
        data = [tree]
        for invalid, error, message in ((data, ValueError, "cyclic"), (float("nan"), ValueError, "NaN"),
                                        (lambda: x, TypeError, "opaque"), ({x: x}, TypeError, "string")):
            data.append(invalid)
            for operation in (support, free_counts, freshen):
                self.assertRaisesRegex(error, message, operation, data)
            data.pop()
        data.append(b)
        self.assertEqual(free_counts(data)[x], 1 << 200)
        self.assertIs(freshen(data)._names[-1], b)

    def test_mixed_shared_rows_remain_live_across_calls(self):
        x, y, z = Name("x"), Name("x"), Name("x", sort="type")
        inner = [y, x, ("tag", z, None)]
        body = (x, y, inner)
        data = [Abs(x, body), Nom((y, z), body), Abs(x, body)]
        self.assertEqual(free_counts(data), {y: 4, z: 2, x: 2})
        self.assertEqual(freshen(data)._names, (y, z, x))
        inner[0] = z
        self.assertEqual(free_counts(data), {y: 2, z: 4, x: 2})
        self.assertEqual(support(data, sort="type"), {z})
        inner.append(body)
        self.assertRaisesRegex(ValueError, "cyclic", freshen, data)

    def test_repeated_wide_rows_and_nested_batches(self):
        x, y, z = Name(), Name(), Name()
        rows = [[x, y, z] * 300 for _ in range(40)]
        for batch in (rows[:2], rows):
            # Each batch occurs under two different declarations and
            # once without a binder. Revisiting a row must count all paths.
            branch = [Abs(x, batch), Nom((y, z), batch), batch]
            self.assertEqual(free_counts(branch), {n: 600 * len(batch) for n in (x, y, z)})
            self.assertEqual(freshen(branch)._names, (y, z, x))

    def test_growing_shared_branch_counts_all_scoped_paths(self):
        names = [Name() for _ in range(800)]
        tree = ()
        for name in names:
            tree = (tree, name, tree)
        first, last = names[0], names[-1]
        data = (Abs(first, tree), Nom([last], tree))
        expected = {n: (1 << i) * (1 if n in (first, last) else 2)
                    for i, n in enumerate(reversed(names))}
        self.assertEqual(free_counts(data), expected)

    def test_shadowing_and_shared_subtrees(self):
        x, y, z = Name("x"), Name("x"), Name("z")
        pair = {"fields": [x, y, z, x]}
        block = Abs(x, (Nom((x, y), pair), pair))
        tree = (block, pair, pair)
        self.assertEqual(free_counts(block), {z: 2, y: 1})
        self.assertEqual(free_counts(tree), {x: 4, y: 3, z: 4})
        self.assertEqual(free_counts(tree).keys(), support(tree))

    def test_ternary_branches_preserve_first_use_across_scopes(self):
        x, y, z = Name("id"), Name("id"), Name("id")
        a, b, c = [x, x, z], [y, z], [z]
        for children, expected, order in (
            ((a, a, a), {x: 6, z: 3}, (x, z)),
            ((a, a, b), {x: 4, z: 3, y: 1}, (x, z, y)),
            ((a, b, a), {x: 4, z: 3, y: 1}, (x, z, y)),
            ((a, b, b), {x: 2, z: 3, y: 2}, (x, z, y)),
            ((a, b, c), {x: 2, z: 3, y: 1}, (x, z, y)),
        ):
            self.assertEqual(free_counts(children), expected)
            self.assertEqual(freshen(children)._names, order)
            self.assertEqual(free_counts(Abs(z, children)), {n: expected[n] for n in order if n is not z})
            self.assertEqual(freshen(Nom((x, z), children))._names, (y,) if y in expected else ())

    def test_grouping_does_not_depend_on_the_first_two_items(self):
        from nominal_sets import _tree

        x, y, z = Name(), Name(), Name()
        pair = (x, y)
        other = (y, z)
        # Check the work directly. A timing limit would depend on the machine.
        for row in ([0] + [pair] * 2000, [pair, other] * 1000, [pair, pair, other, other] * 500):
            copies = sum(child is pair for child in row)
            for tally in (False, True):
                visits = [k for child, k in _tree._siblings(row, tally) if child is pair]
                self.assertEqual(visits, [copies if tally else 1])
            expected = {x: copies, y: 2000}
            if copies < 2000:
                expected[z] = 2000 - copies
            self.assertEqual(free_counts(row), expected)
            self.assertEqual(freshen(row)._names, tuple(expected))

    def test_repeated_fragment_across_a_wide_list_and_a_binder(self):
        x, y = Name(), Name()
        pair = [x, y]
        # The same pair occurs before, inside and after a scope. Distinct
        # intervening containers prevent relying on one group of neighbours.
        tree = [pair] * 50 + [[i] for i in range(100)] + [Abs(x, [pair] * 70)] + [pair] * 30
        self.assertEqual(free_counts(tree), {x: 80, y: 150})
        self.assertEqual(support(tree), {x, y})

    def test_only_exact_counts_multiply_paths_through_repeated_groups(self):
        x, y = Name("x"), Name("y")
        # Force distinct batches with many children between two uses.
        branch = [x, y, x]
        shared = [branch] * 13 + [Name() for _ in range(80)] + [branch] * 7
        tree = [Abs(y, shared)] * 9 + [Abs(x, shared)] * 4 + [shared] * 3
        counts = free_counts(tree)
        self.assertEqual((counts[x], counts[y]), (480, 140))
        self.assertTrue(all(counts[n] == 16 for n in shared[13:-7]))
        self.assertEqual(support(tree), counts.keys())

    def test_flat_and_nested_binder_bodies_preserve_first_free_use_and_counts(self):
        x, y, z = Name("id"), Name("id"), Name("other", sort="type")
        for sequence in (list, tuple):
            for size in (7, 8, 9, 15, 16, 17):
                with self.subTest(sequence=sequence, size=size):
                    flat = sequence([x, y, z, y] + [0] * (size - 4))
                    nested = sequence([x, y, (z, y)] + [0] * (size - 3))
                    for row in (flat, nested):
                        private = Nom((z,), row)
                        data = [Abs(x, row), private, private]
                        self.assertEqual(free_counts(data), {y: 6, z: 1, x: 2})
                        self.assertEqual(freshen(data)._names, (y, z, x))
                        self.assertEqual(freshen(data, sort="default")._names, (y, x))
                        self.assertEqual(support(freshen(data)), set())

    def test_a_short_body_still_validates_every_field(self):
        x = Name()
        for check in (freshen, support, free_counts):
            self.assertRaisesRegex(ValueError, "NaN", check, Abs(x, (x, float("nan"))))
            self.assertRaisesRegex(TypeError, "unsupported", check, Nom((x,), [x, set()]))
            cycle = [x]
            cycle.append(cycle)
            self.assertRaisesRegex(ValueError, "cyclic", check, Abs(x, cycle))

    def test_many_declarations_with_no_new_free_names(self):
        names = tuple(Name() for _ in range(128))
        self.assertFalse(support(Nom(names, 42)))
        # All of these keys already exist. A private occurrence must
        # restore the previous count even when no keys need removing.
        data = (names, Nom(names, names * 2))
        self.assertEqual(free_counts(data), dict.fromkeys(names, 1))

    def test_sort_selection_and_distinct_identities(self):
        x, y, a = Name("x"), Name("x"), Name("x", sort="type")
        term = (x, x, y, a, Abs(a, a))
        self.assertEqual(free_counts(term, sort="default"), {x: 2, y: 1})
        self.assertEqual(free_counts(term, sort="type"), {a: 1})
        self.assertEqual(free_counts(term, sort="unused"), {})
        self.assertRaises(ValueError, free_counts, (), sort="")
        self.assertRaises(TypeError, free_counts, (), sort=1)

    def test_functions_are_counted_by_their_representation(self):
        x, y = Name(), Name()
        fn = closure(lambda pair: pair[0], (x, x, Abs(x, x)))
        self.assertEqual(free_counts(fn), {x: 2})
        self.assertEqual(free_counts(Abs(x, fn).instantiate((y, y))), {y: 4})
        declared = supported(lambda: (x, x), x, x, y)
        self.assertEqual(free_counts(declared), {x: 1, y: 1})
        self.assertRaisesRegex(TypeError, "opaque function", free_counts, lambda: x)
        partial = equivariant(lambda: x, sort="type")
        self.assertEqual(free_counts(partial, sort="type"), {})
        self.assertRaisesRegex(TypeError, "opaque function", free_counts, partial)

    def test_flat_sequences_and_repeated_roots_keep_identity_and_weight(self):
        x, y, z = Name("x"), Name("x"), Name("x", sort="type")
        for sequence in (tuple, list):
            values = sequence([y, x, y, z, y])
            self.assertEqual(freshen(values)._names, (y, x, z))
            counts = free_counts(values)
            self.assertIs(type(counts), dict)
            self.assertEqual(counts, {x: 1, y: 3, z: 1})
            self.assertEqual(free_counts(values, sort="type"), {z: 1})
            row = Nom((x,), [x, y, y, z])
            batch = sequence([row] * 100)
            self.assertEqual(free_counts(batch), {y: 200, z: 100})
            self.assertEqual(freshen(batch)._names, (y, z))
            self.assertEqual(free_counts(batch, sort="type"), {z: 100})
            self.assertEqual(support(sequence([x] * 100)), {x})

    def test_shared_levels_multiply_the_entire_remaining_sequence(self):
        x, y = Name("x"), Name("x")
        data = (x, y, x)
        for _ in range(600):
            data = [(data, data, data)]
        self.assertEqual(free_counts(data), {x: 2 * 3**600, y: 3**600})
        self.assertEqual(freshen(data)._names, (x, y))
        cycle = []
        cycle.append((cycle, cycle))
        self.assertRaisesRegex(ValueError, "cyclic", free_counts, cycle)

    def test_equal_rows_can_have_different_name_contents(self):
        from dataclasses import dataclass, field

        @dataclass(frozen=True)
        class Row:
            data: Name = field(compare=False)

        x, y = Name(), Name()
        rows = [Row(x), Row(y)]
        self.assertEqual(rows[0], rows[1])
        self.assertEqual(free_counts(rows), {x: 1, y: 1})
        self.assertEqual(freshen(rows)._names, (x, y))
        cycle = []
        cycle.extend([cycle, cycle])
        for check in (freshen, support, free_counts):
            self.assertRaisesRegex(ValueError, "cyclic", check, cycle)
            self.assertRaisesRegex(ValueError, "NaN", check, [float("nan")] * 3)
            self.assertRaisesRegex(TypeError, "opaque function", check, [lambda: x] * 3)

    def test_long_declarations_and_short_bodies_respect_filters(self):
        names = tuple(Name() for _ in range(100))
        public = Name(sort="type")
        scope = Nom(names, [names[-1], public] * 4)
        self.assertEqual(free_counts(scope), {public: 4})
        self.assertEqual(support(scope, sort="default"), set())
        self.assertEqual(freshen(scope)._names, (public,))
        # The first item is filtered out. Only the next one needs a
        # declaration lookup. Falling back must count each use once.
        self.assertEqual(free_counts(scope, sort="type"), {public: 4})
        self.assertFalse(support(scope, sort="missing"))

    def test_deep_binders_and_cycles(self):
        x, y = Name(), Name()
        value = (x, y, x)
        for _ in range(2000):
            value = Abs(y, value)
        self.assertEqual(free_counts(value), {x: 2})
        cycle = []
        cycle.append(Abs(x, cycle))
        self.assertRaisesRegex(ValueError, "cyclic", free_counts, cycle)
