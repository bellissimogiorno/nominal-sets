"""Check how Python callbacks remember names and avoid capturing private names."""

if __name__ == "__main__":
    from pathlib import Path
    from runpy import run_path
    helper = Path(__file__).resolve().with_name("_direct.py")
    if not helper.is_file():
        raise SystemExit(f"No tests ran. Incomplete source tree. Restore {helper}.")
    run = run_path(str(helper))["run"]
    raise SystemExit(run(__file__, __doc__))

from copy import deepcopy
from pickle import dumps, loads
from functools import partial
import unittest
from unittest.mock import patch

from nominal_sets import (
    Abs, CaptureError, Name, Nom, OrbitMap, Permutation, abs_func_out, abs_to_nom,
    alpha_eq, closure, equivariant, filter_apart, fresh_for, fuse, nom_to_abs,
    rewrite, substitute, substitute_many, support, supported, swap,
)
from nominal_sets.functions import substitute_context, substitute_term


_global = Name()


def _read_global():
    return _global


def _read_capture(value):
    return value


class OrdinaryCallables(unittest.TestCase):
    def test_insert_a_lambda_without_calling_or_inspecting_it(self):
        slot, other, local = Name(), Name(), Name()
        calls = []
        def fn(x):
            calls.append(x)
            return local, x
        packet = {"call": fn}
        first, second = Abs(slot, [slot, slot]).instantiate(packet)
        self.assertIs(first, packet)
        self.assertIs(first, second)
        body = Abs(local, (local, slot, other))
        applied = substitute_many(body, {slot: packet, other: 17})
        fresh, (bound, value, number) = applied.open()
        self.assertEqual((bound, number), (fresh, 17))
        self.assertEqual(calls, [])
        self.assertEqual(value["call"](fresh), (local, fresh))
        self.assertRaisesRegex(TypeError, "opaque", support, applied)
        self.assertRaisesRegex(TypeError, "opaque", Abs(local, fn).instantiate, 42)

    def test_unknown_support_does_not_bypass_validation_of_other_arguments(self):
        slot = Name()
        fn = lambda arg: arg
        loop = [fn]
        loop.append(loop)
        for bad, error in ((loop, ValueError), ([fn, float("nan")], ValueError),
                           ([fn, {3: 4}], TypeError)):
            self.assertRaises(error, Abs(slot, slot).instantiate, bad)
        self.assertRaisesRegex(TypeError, "variable", substitute_many, slot, {}, variable=slot)

    def test_function_is_never_probed_or_mutated(self):
        x, y = Name(), Name()
        seen = []

        def pair(a, /, *, self=x):
            seen.append(a)
            return a, self, x

        moved = swap(pair, x, y)
        self.assertFalse(seen)
        self.assertEqual(moved(x, self=x), (x, x, y))
        self.assertEqual(seen, [y])
        self.assertEqual(moved(y), (y, y, y))
        self.assertEqual(pair(y), (y, x, x))
        self.assertRaises(TypeError, moved, a=y)

    def test_callbacks_inside_data_and_returned_functions(self):
        x, y = Name(), Name()
        fn = lambda z: {"result": lambda arg: (x, z, arg)}
        moved = swap([fn], x, y)
        self.assertEqual(moved[0](x)["result"](y), (y, x, y))
        self.assertIs(swap(moved, x, y)[0], fn)

    def test_partial_and_bound_method(self):
        a, b = Name(), Name()
        pair = partial(lambda x, y: (x, y), a)
        self.assertEqual(swap(pair, a, b)(a), (b, a))
        # Lookup acts on names in the argument and the result.
        lookup = {a: (a, b)}.__getitem__
        self.assertEqual(swap(lookup, a, b)(b), (b, a))

    def test_composition_does_not_build_a_tower_of_wrappers(self):
        x, y, z = Name(), Name(), Name()
        cycle = Permutation.from_partial({x: y, y: z})
        fn = lambda a: (x, a)
        for _ in range(1501):
            fn = cycle.apply(fn)
        self.assertEqual(fn(x), (y, x))

    def test_long_renaming_preserves_old_callbacks_and_recognises_cancellation(self):
        names = tuple(Name("x") for _ in range(129))
        calls = []

        def probe(arg):
            calls.append(arg)
            return names[0], arg

        moved = probe
        for left, right in zip(names, names[1:]):
            moved = swap(moved, left, right)
            if right is names[64]:
                earlier = moved
        restored = moved
        for left, right in zip(reversed(names), reversed(names[:-1])):
            restored = swap(restored, left, right)
        self.assertIs(restored, probe)
        self.assertFalse(calls)
        self.assertEqual(moved(names[-1]), (names[-1], names[-1]))
        self.assertEqual(earlier(names[64]), (names[64], names[64]))
        self.assertEqual(calls, [names[0], names[0]])

    def test_extending_a_large_action_preserves_both_callback_versions(self):
        names = tuple(Name() for _ in range(16))

        def original():
            return names

        first = Permutation.from_swaps(zip(names[::2], names[1::2])).apply(original)
        extra, other = Name(), Name()
        second = swap(first, extra, other)
        # The last swap overlaps the small step and the older, larger map.
        third = swap(second, extra, names[0])
        expected = tuple(names[i ^ 1] for i in range(len(names)))
        self.assertEqual(third(), tuple(extra if n is names[0] else n for n in expected))
        self.assertEqual(second(), expected)
        self.assertEqual(first(), expected)

    def test_callbacks_share_the_forced_map_and_keep_argument_aliases(self):
        names = tuple(Name() for _ in range(32))
        a, b = names[:2]
        seen = []

        def probe(item, *, other):
            seen.append((item, other))
            return item, other

        callbacks = (probe, lambda: a)
        for left, right in zip(names[::2], names[1::2]):
            callbacks = swap(callbacks, left, right)
        pair, read = callbacks
        self.assertIs(pair.coordinates, read.coordinates)
        self.assertIs(read(), b)
        shared = [b]
        first, second = pair(shared, other=shared)
        self.assertIs(seen[0][0], seen[0][1])
        self.assertEqual(seen[0][0], [a])
        self.assertIs(first, second)
        self.assertEqual(first, shared)
        self.assertIs(pair.coordinates.forward, read.coordinates.forward)

    def test_uneven_cycles_can_be_undone_before_or_after_a_call(self):
        names = tuple(Name() for _ in range(1600))

        def original(arg):
            return names, arg

        fn = original
        expected = names
        for i, size in enumerate((1600, 301, 58, 11, 2)):
            group = names[i:i + size]
            cycle = Permutation(dict(zip(group, group[1:] + group[:1])))
            expected = tuple(cycle.mapping.get(n, n) for n in expected)
            fn = cycle.apply(fn)
        undo = Permutation(dict(zip(expected, names)))
        self.assertIs(undo.apply(fn), original)
        self.assertEqual(fn(names), (expected, names))
        self.assertIs(undo.apply(fn), original)

    def test_a_small_call_needs_neither_a_full_merge_nor_a_reverse_table(self):
        names = tuple(Name() for _ in range(512))
        first, last, extra = names[0], names[-1], Name()
        cycle = Permutation(dict(zip(names, names[1:] + names[:1])))
        seen = []

        def read(item, *, alias):
            self.assertIs(item, alias)
            seen.append(item)
            return last, item, alias

        moved = swap(cycle.apply(read), first, extra)
        steps = moved.coordinates._steps
        self.assertGreater(len(steps), 1)
        shared = [extra]
        with patch.object(Permutation, "inverse", side_effect=AssertionError):
            result, left, right = moved(shared, alias=shared)
        self.assertIs(result, extra)
        self.assertIs(left, right)
        self.assertIsNot(left, shared)
        self.assertEqual(seen, [[last]])
        self.assertEqual(left, shared)
        self.assertIs(moved.coordinates._steps, steps)

    def test_repeated_calls_and_wide_calls_share_one_combined_action(self):
        names = tuple(Name() for _ in range(256))
        a, b, c = names[:3]
        base = Permutation.from_swaps(zip(names[::2], names[1::2]))
        pair = (lambda n: n is a, lambda n: n)
        test, echo = swap(base.apply(pair), b, c)
        self.assertIs(test.coordinates, echo.coordinates)
        self.assertTrue(test(c))
        self.assertGreater(len(test.coordinates._steps), 1)
        for _ in names:
            self.assertTrue(test(c))
        self.assertEqual(len(echo.coordinates._steps), 1)
        self.assertEqual(echo(names), names)
        another = swap(base.apply(pair[1]), b, c)
        self.assertEqual(another(names), names)
        self.assertEqual(len(another.coordinates._steps), 1)

    def test_a_returned_function_can_capture_an_excluded_name(self):
        names = tuple(Name() for _ in range(128))
        slot, local = Name(), Name()
        factory = lambda value: lambda: (value, names[0])
        hidden, fn = Abs(slot, Abs(local, slot)).instantiate(factory).open()
        p = Permutation.from_swaps(zip(names[::2], names[1::2]))
        shifted = swap(p.apply(fn), names[1], names[2])
        self.assertTrue(fresh_for(hidden, shifted))
        result = shifted(hidden)
        self.assertEqual(result(), (hidden, names[2]))
        self.assertRaisesRegex(TypeError, "opaque", fresh_for, hidden, result)

    def test_interleaved_calls_preserve_old_branches_and_cancel(self):
        names = tuple(Name() for _ in range(1024))
        actions = [Permutation.swap(a, b) for a, b in zip(names[::2], names[1::2])]

        def original(value):
            return names[0], value

        fn = original
        saved = []
        for i, action in enumerate(actions):
            fn = action.apply(fn)
            self.assertEqual(fn(names[1]), (names[1], names[1]))
            if i % 31 == 0:
                saved.append(fn)
        for action in reversed(actions):
            fn = action.apply(fn)
            self.assertIs(fn(names[0])[1], names[0])
        self.assertIs(fn, original)
        for prior in saved:
            self.assertEqual(prior(names[0]), (names[1], names[0]))

    def test_reentrant_name_call_can_combine_pending_moves_before_return(self):
        names = [Name() for _ in range(64)]
        x, y, z = names[:3]
        cycle = Permutation(dict(zip(names, names[1:] + names[:1])))
        seen = []

        def original(arg):
            seen.append(arg)
            if arg is x:
                # Combining the pending moves inside the call must leave
                # the outer result in the same coordinates.
                for _ in range(12):
                    self.assertIs(cb(y), z)
                return y
            if arg is y:
                return x
            if arg is z:
                raise LookupError("original")
            return [x, arg]

        cb = Permutation.swap(y, z).apply(cycle.apply(original))
        self.assertGreater(len(cb.coordinates._steps), 1)
        with self.assertRaisesRegex(LookupError, "original"):
            cb(names[3])
        self.assertIs(cb(z), y)
        self.assertEqual(seen, [z, x] + [y] * 12)
        self.assertEqual(len(cb.coordinates._steps), 1)
        self.assertEqual(cb(names[4]), [z, names[4]])

    def test_two_reverse_lookups_share_answers_in_any_dictionary_order(self):
        names = [Name("x") for _ in range(257)]
        cycle = dict(zip(names, names[1:] + names[:1]))
        for order in (names, names[::-1], names[::2] + names[1::2]):
            p = Permutation({n: cycle[n] for n in order})
            receive = p.apply(lambda n: names.index(n))
            with patch.object(Permutation, "inverse", side_effect=AssertionError):
                for i in (193, 94, 94, 193, 94, 193):
                    self.assertEqual(receive(names[i]), i - 1)
            self.assertEqual(receive(names[0]), 256)
            self.assertEqual(p.inverse().apply(names), [names[-1], *names[:-1]])
            self.assertIs(p.inverse().inverse(), p)

    def test_partial_undo_preserves_an_independent_group_and_an_older_callback(self):
        names = [Name() for _ in range(66)]

        def swaps(start, stop):
            return Permutation.from_swaps(zip(names[start:stop:2], names[start+1:stop:2]))

        def observe(arg):
            return names.index(arg)

        actions = (swaps(0, 50), swaps(50, 52), swaps(52, 64), swaps(64, 66))
        cb = observe
        for action in actions:
            cb = action.apply(cb)
            self.assertEqual(cb(names[0]), 1)
        old = cb
        independent = old.coordinates._steps[0]
        undo = swaps(50, 56)
        cb = undo.apply(old)
        self.assertIs(cb.coordinates._steps[0], independent)
        for i, name in enumerate(names):
            self.assertEqual(cb(name), i if 50 <= i < 56 else i ^ 1)
            self.assertEqual(old(name), i ^ 1)
        cb = undo.apply(cb)
        for action in reversed(actions):
            cb = action.apply(cb)
        self.assertIs(cb, observe)

    def test_undo_both_groups_can_pack_a_new_independent_cycle(self):
        from nominal_sets.functions import _cancel_pair

        names = [Name() for _ in range(30)]

        def pairs(*starts):
            return Permutation.from_swaps((names[i], names[i + 1]) for i in starts)

        first = pairs(*range(0, 16, 2))
        second = pairs(*range(16, 28, 2))
        undo = pairs(0, 16)
        new = pairs(28)
        kept, changed, pending = _cancel_pair(first, second, (undo, new))
        self.assertIs(kept, first)
        self.assertEqual(pending, pairs(0))
        self.assertEqual(changed, pairs(18, 20, 22, 24, 26, 28))
        self.assertEqual(Permutation.compose((kept, changed, pending)),
                         Permutation.compose((first, second, undo, new)))
        # A cycle crossing the old group boundary cannot be packed.
        crossing = Permutation.swap(names[2], names[28])
        self.assertIsNone(_cancel_pair(first, second, (undo, crossing)))

    def test_overlapping_edits_can_join_two_groups_and_then_cancel(self):
        names = tuple(Name() for _ in range(260))

        def inspect(item):
            return names.index(item)

        actions = [Permutation.swap(a, b) for a, b in zip(names[::2], names[1::2])]
        actions.extend(Permutation.swap(names[i], names[j]) for i, j in
                       [(1, 220), (30, 192), (1, 192), (0, 30), (200, 30), (1, 220)])
        images = names
        cb = inspect
        for action in actions + actions[::-1]:
            cb = action.apply(cb)
            images = tuple(action.mapping.get(x, x) for x in images)
            self.assertEqual(cb(images[1]), 1)
            self.assertEqual(cb(images[192]), 192)
        self.assertIs(cb, inspect)

    def test_call_errors_reach_the_caller(self):
        x, y = Name(), Name()

        def fail(arg):
            raise LookupError(arg)

        with self.assertRaises(LookupError) as error:
            swap(fail, x, y)(x)
        self.assertEqual(error.exception.args, (y,))

    def test_unknown_support_does_not_mean_empty_support(self):
        x, y = Name(), Name()
        fn = lambda z: (x, z)
        for operation in (
            lambda: support(fn), lambda: support(swap(fn, x, y)),
            lambda: alpha_eq(fn, fn), lambda: Abs(x, fn).open_at(y),
            lambda: Abs(x, fn).instantiate(42), lambda: Nom((x,), fn).release(),
        ):
            self.assertRaisesRegex(TypeError, "supported.*closure", operation)
        self.assertIs(Nom.pure(fn).release(), fn)

    def test_two_independent_openings_preserve_internal_sharing(self):
        x = Name()
        scope = Nom((x,), [x, lambda arg: (x, arg)])
        (a,), left = scope.open()
        (b,), right = scope.open()
        self.assertNotEqual(a, b)
        self.assertEqual(left[1](b), (left[0], b))
        self.assertEqual(right[1](a), (right[0], a))

    def test_round_trip_needs_support_only_for_extra_locals(self):
        x, y = Name(), Name()
        fn = lambda a: (x, a)
        recovered = nom_to_abs(abs_to_nom(Abs(x, fn)))
        local, opened = recovered.open()
        self.assertEqual(opened(x), (local, x))
        self.assertRaises(TypeError, nom_to_abs, Nom((x, y), (x, fn)))

    def test_shadowed_substitution_still_renames_the_inner_function(self):
        x, y = Name(), Name()
        fn = lambda a: (x, a)
        self.assertIs(substitute_many(fn, {}), fn)
        body = (x, Abs(x, fn))
        public, inner = Abs(x, body).instantiate(x)
        local, opened = inner.open()
        self.assertIs(public, x)
        self.assertEqual(opened(x), (local, x))
        self.assertRaises(TypeError, substitute_many, body, {x: 42, y: 5})


class StagedArguments(unittest.TestCase):
    def test_insertion_does_not_run_code_or_hide_an_exception(self):
        slot, x = Name(), Name()
        calls = []
        problem = RuntimeError("from the supplied callback")
        def handler(*, item=x):
            calls.append(item)
            raise problem
        first = Abs(slot, Abs(x, (slot, x))).instantiate(handler)
        run, number = first.instantiate(42)
        self.assertFalse(calls)
        with self.assertRaises(RuntimeError) as caught:
            run(item=number)
        self.assertIs(caught.exception, problem)
        self.assertEqual(calls, [42])
        self.assertIs(deepcopy(run), run)
        self.assertRaisesRegex(TypeError, "pickle", dumps, run)

    def test_nested_arguments_keep_their_captures(self):
        slot, x, y = Name(), Name(), Name()
        def save(first, arg):
            return first, arg
        packet = {"parts": [partial(save, x), {y: x}.__getitem__]}
        remaining = Abs(slot, Abs(x, Abs(y, (slot, x, y)))).instantiate(packet)
        record, first, second = remaining.instantiate(17).instantiate(23)
        pair, lookup = record["parts"]
        self.assertEqual((first, second, pair(y), lookup(y)), (17, 23, (x, y), x))
        self.assertIs(packet["parts"][0].args[0], x)
        self.assertRaisesRegex(TypeError, "opaque", Abs(x, record).instantiate, 0)

    def test_a_call_result_can_depend_on_the_previously_fresh_name(self):
        slot, x = Name(), Name()
        fn = lambda item: lambda: (x, item)
        local, callback = Abs(slot, Abs(x, slot)).instantiate(fn).open()
        self.assertTrue(fresh_for(local, callback))
        result = callback(local)
        self.assertEqual(result(), (x, local))
        self.assertRaisesRegex(TypeError, "opaque", Nom((local,), result).release)

    def test_unknown_captures_do_not_hide_a_visible_local(self):
        slot, x, y = Name(), Name(), Name()
        fn = lambda value: (x, value)
        for pair in ((fn, x), (x, fn)):
            self.assertFalse(fresh_for(x, pair))
            self.assertFalse(filter_apart((x, y), [pair]))
            self.assertRaises(CaptureError, Nom((x, y), pair).release)
            self.assertRaisesRegex(TypeError, "opaque", Nom((y,), pair).release)
        unused = Abs(slot, Nom((x, y), slot)).instantiate(fn)
        self.assertEqual(unused.release()(y), (x, y))
        self.assertRaisesRegex(TypeError, "opaque", unused.open_at, (x, y))

    def test_a_known_fresh_parameter_is_not_a_support_declaration(self):
        slot, x, other = Name(), Name(), Name()
        fn = lambda arg: (x, arg)
        filled = Abs(slot, Abs(x, slot)).instantiate(fn)
        local, call = filled.open()
        self.assertTrue(fresh_for(local, call))
        self.assertEqual(filter_apart([local], [call, local]), [call])
        self.assertEqual(substitute_many(call, {local: 3})(x), (x, x))
        self.assertRaisesRegex(TypeError, "opaque", substitute_many, call, {local: 3, other: 4})
        for check in (lambda: alpha_eq(call, call), lambda: support(call),
                      lambda: fresh_for(local, fn), lambda: filled.open_at(other)):
            self.assertRaisesRegex(TypeError, "opaque", check)

    def test_one_scope_shares_permutations_and_arguments(self):
        # A fresh map per function used to take space proportional to
        # the number of callbacks times the number of private names.
        names = tuple(Name() for _ in range(100))
        callbacks = [lambda arg, n=n: (n, arg) for n in names]
        slot = Name()
        scope = Abs(slot, Nom(names, (slot, slot))).instantiate(callbacks)
        first, second = scope.release()
        self.assertIs(first, second)
        locals_, (calls, _) = scope.open()
        self.assertEqual(len({f.coordinates for f in calls}), 1)
        inverse = calls[0].coordinates.forward.inverse()
        self.assertTrue(all(f.coordinates.forward.inverse() is inverse for f in calls))
        self.assertEqual([f(a) for f, a in zip(calls, locals_)], list(zip(names, locals_)))

    def test_callbacks_share_the_composite_renaming_on_a_second_opening(self):
        names = tuple(Name() for _ in range(100))
        callbacks = [lambda arg, n=n: (n, arg) for n in names]
        first, moved = Nom(names, callbacks).open()
        second, moved_twice = Nom(first, moved).open()
        self.assertEqual(len({f.coordinates for f in moved_twice}), 1)
        for original, renamed, callback in zip(names, second, moved_twice):
            self.assertEqual(callback(original), (renamed, original))

    def test_separate_slots_can_share_fresh_names_without_sharing_code(self):
        names = tuple(Name() for _ in range(50))
        slots = tuple(Name() for _ in names)
        arguments = {slot: lambda n=n: n for slot, n in zip(slots, names)}
        inserted = substitute_many(Nom(names, slots), arguments).release()
        self.assertEqual(len({f.coordinates for f in inserted}), 1)
        self.assertEqual(tuple(f() for f in inserted), names)

    def test_existing_and_incoming_copies_have_different_dependencies(self):
        x, slot = Name(), Name(sort="slot")
        fn = equivariant(lambda arg: (x, arg), sort=slot.sort)
        body = Abs(slot, Abs(x, (fn, slot)))
        local, (existing, inserted) = body.instantiate(fn).open()
        self.assertEqual(existing(local), (local, local))
        self.assertEqual(inserted(local), (x, local))
        self.assertTrue(fresh_for(local, inserted))
        self.assertRaisesRegex(TypeError, "opaque", fresh_for, local, existing)

    def test_many_stages_discard_obsolete_binder_names(self):
        slots = tuple(Name() for _ in range(50))
        template = slots
        for slot in reversed(slots):
            template = Abs(slot, template)
        for slot in slots:
            template = template.instantiate(lambda saved=slot: saved)
        self.assertEqual(tuple(f() for f in template), slots)
        self.assertFalse(any(f.coordinates.forward.mapping for f in template[:-1]))

    def test_opening_an_equivariant_sort_keeps_other_freshness_facts(self):
        slot, next_slot, private, captured = Name(), Name(), Name(), Name()
        x = Name(sort="term")
        callback = equivariant(lambda value: (captured, value), sort="term")
        body = Abs(x, (slot, next_slot))
        template = Abs(slot, Abs(private, Abs(next_slot, body)))
        outer, stage = template.instantiate(callback).open()
        # Filling the second slot must freshen x under the first callback.
        term, (result, identity) = stage.instantiate(lambda value: value).open()
        self.assertTrue(fresh_for(outer, result))
        self.assertFalse(support(result, sort="term"))
        self.assertEqual(result(term), (captured, term))
        self.assertIs(identity(term), term)

    def test_an_implied_sort_promise_preserves_explicit_environments(self):
        x, y = Name(), Name()
        term = Name(sort="term")
        explicit = equivariant(closure(lambda saved, arg: (saved, arg), x), sort="term")
        declared = equivariant(supported(lambda arg: (x, arg), x), sort="term")
        self.assertEqual(support(explicit), {x})
        self.assertEqual(support(declared), {x})
        self.assertEqual(Abs(x, explicit).instantiate(42)(term), (42, term))
        self.assertEqual(Abs(x, declared).instantiate(y)(term), (y, term))
        self.assertRaisesRegex(TypeError, "name replacements", Abs(x, declared).instantiate, 42)


class Contracts(unittest.TestCase):
    def test_nested_renamings_act_on_results_from_inside_out(self):
        a, b, c = Name(), Name(), Name()
        inner = swap(lambda saved, arg: (a, saved, arg), a, c)
        packed = closure(inner, c)
        outer = swap(equivariant(packed, sort="other"), b, c)
        # The hidden a moves twice, the explicit capture c only once.
        # The caller's argument makes the round trip unchanged.
        self.assertEqual(outer(a), (b, b, a))

    def test_capture_order_survives_regrouping_and_rewriting(self):
        x, y, z = Name(), Name(), Name()

        def collect(*args):
            return args

        for fn in (closure(collect, x, y), closure(closure(collect, x), y)):
            self.assertEqual(fn(z), (x, y, z))
            # A rule on containers can change the captures to lists.
            changed = rewrite(fn, (tuple, list), list)
            self.assertEqual(changed(z), (x, y, z))

    def test_pickling_cannot_detach_a_function_from_its_globals(self):
        target = Name()
        for fn, expected in ((supported(_read_global, _global), _global),
                             (swap(_read_global, _global, target), target)):
            self.assertIs(deepcopy(fn)(), expected)
            self.assertRaisesRegex(TypeError, "pickle", dumps, fn)
        fresh, restored = loads(dumps((_global, closure(_read_capture, _global))))
        self.assertIsNot(fresh, _global)
        self.assertIs(restored(), fresh)
        self.assertEqual(support(restored), {fresh})


    def test_one_sort_is_enough_for_a_local_freshness_check(self):
        x, y = Name("x"), Name("y")
        t = Name("t", "type")
        f = equivariant(lambda z: (t, z), sort="default")
        self.assertIs(swap(f, x, y), f)
        self.assertIs(Abs(x, f).open_at(y), f)
        self.assertIs(Nom((x,), f).open_at([y]), f)
        self.assertIs(Nom((x,), f).release(), f)
        self.assertEqual(filter_apart([x], [f, x]), [f])
        self.assertIs(Nom((x,), [f]).distribute()[0].release(), f)
        self.assertRaises(TypeError, support, f, sort="type")

    def test_substitution_respects_the_declared_sort_and_avoids_capture(self):
        x, t = Name(sort="term"), Name(sort="type")
        fn = equivariant(lambda a: (t, a), sort="term")
        self.assertIs(Abs(x, fn).instantiate(42), fn)
        self.assertRaises(TypeError, Abs(t, fn).instantiate, 42)

        # The inserted t stays free. The t originally captured by fn
        # follows the freshly renamed inner type parameter.
        result = Abs(x, Abs(t, (x, fn))).instantiate(t)
        local, (public, opened) = result.open()
        self.assertIs(public, t)
        self.assertEqual(opened(t), (local, t))
        self.assertFalse(support(opened, sort="term"))

    def test_orbit_tables_require_comparable_results(self):
        n = Name()
        fn = equivariant(lambda x: x, sort=n.sort)
        for table in (OrbitMap(sort=n.sort), OrbitMap(sort=n.sort, default=None)):
            with self.assertRaises(TypeError):
                table[n] = fn
            self.assertEqual(len(table), 0)
            table[n] = equivariant(lambda x: x)
            self.assertEqual(table, table)
            self.assertIs(table(n)(n), n)

    def test_declared_dependencies_can_move_but_cannot_merge(self):
        x, y, z = Name(), Name(), Name()
        fn = supported(lambda a: (a, x, y), x, x, y)
        self.assertEqual(support(fn), {x, y})
        self.assertEqual(Abs(x, fn).instantiate(z)(x), (x, z, y))
        self.assertRaises(CaptureError, Abs(x, fn).open_at, y)
        self.assertRaisesRegex(ValueError, "merge", substitute, fn, x, y)
        self.assertRaisesRegex(TypeError, "closure", Abs(x, fn).instantiate, 42)
        self.assertRaisesRegex(ValueError, "dependency sort", substitute, fn, x, Name(sort="type"))

    def test_rewrite_cannot_add_or_drop_declared_dependencies(self):
        x, y, z = Name(), Name(), Name()
        fn = supported(lambda: (x, y), x, y)
        for names in ((x,), (x, y, z)):
            with self.assertRaisesRegex(ValueError, "number of declared dependencies"):
                rewrite(fn, tuple, lambda _: names)

    def test_supported_resolves_a_renaming_once_and_keeps_calls_lazy(self):
        x, y, z = Name(), Name(), Name()
        seen = []

        def pair(arg):
            seen.append(arg)
            return x, arg

        moved = swap(supported(pair, x), x, y)
        self.assertEqual(seen, [])
        with patch.object(Permutation, "from_partial", wraps=Permutation.from_partial) as resolve:
            for arg in (x, x, y):
                self.assertEqual(moved(arg), (y, arg))
            self.assertEqual(resolve.call_count, 1)
        self.assertEqual(seen, [y, y, x])
        self.assertEqual(support(moved), {y})
        self.assertEqual(swap(moved, y, z)(x), (z, x))
        self.assertEqual(moved(z), (y, z))

    def test_explicit_captures_allow_merging_and_substitution(self):
        x, y = Name(), Name()
        fn = closure(lambda a, b, arg: (a, b, arg), x, y)
        self.assertEqual(Abs(x, fn).instantiate(y)(x), (y, y, x))
        self.assertEqual(Abs(x, fn).instantiate(42)("hello"), (42, y, "hello"))
        self.assertEqual(rewrite(fn, Name, lambda _: x)(y), (x, x, y))

    def test_code_identity_and_structural_environment(self):
        x, y = Name(), Name()
        code = lambda capture, probe: (capture, probe)
        left = Abs(x, closure(code, x))
        right = Abs(y, closure(code, y))
        self.assertEqual(left, right)
        self.assertNotEqual(left, Abs(y, closure(lambda a, b: (a, b), y)))

    def test_fusion_with_a_raw_function_and_higher_order_application(self):
        x, y = Name(), Name()
        bound = Abs(y, lambda arg: (y, arg))
        n, (value, fn) = fuse(Abs(x, x), bound).open()
        self.assertEqual(fn(x), (value, x))
        self.assertIs(value, n)
        op = Abs(x, lambda function: function(x))
        self.assertEqual(op.apply(bound), Abs(x, (x, x)))
        self.assertRaises(ValueError, op.apply, Abs(Name(sort="type"), x))

    def test_invalid_promises_and_transforms(self):
        for build in (closure, supported, equivariant, abs_func_out):
            self.assertRaises(TypeError, build, 3)
        self.assertRaises(ValueError, equivariant, lambda n: n, sort="")
        self.assertRaises(TypeError, supported, lambda n: n, 3)
        x = Name()
        self.assertRaisesRegex(TypeError, "Nom argument", Nom.pure(lambda y: y).apply, x)
        with self.assertRaisesRegex(TypeError, "return an Abs"):
            abs_func_out(lambda a: a.open()[1]).apply(Abs(x, x))

    def test_lifting_an_ordinary_partial_still_checks_the_result(self):
        x = Name()
        pair = Abs(x, partial(lambda saved, arg: (saved, arg), x))
        lifted = abs_func_out(pair.apply)
        self.assertEqual(lifted.apply(Abs(x, x)), Abs(x, (x, x)))
        # Opening the result at a particular name requires known support.
        # Mistaking the ordinary partial for a previous lift skips this check.
        self.assertRaisesRegex(TypeError, "opaque", lifted.apply, Abs(x, lambda arg: arg))


class Contexts(unittest.TestCase):
    def test_a_binder_restores_an_unresolved_freshness_question(self):
        x = Name()
        # The inner occurrence cannot settle what the earlier callback uses.
        values = [lambda: x, Abs(x, x)]
        self.assertRaisesRegex(TypeError, "opaque function", fresh_for, x, values)
        self.assertFalse(fresh_for(x, [*values, x]))

    def test_updates_keep_their_keyword_arguments_and_use_the_previous_lookup(self):
        x = Name()
        increment = lambda lookup: lookup(x) + 1
        updated = substitute_context(lambda key: 2, x, increment)
        term = substitute_term(lambda lookup: lookup(x), x, increment)
        self.assertEqual(updated(key=x), 3)
        self.assertEqual(term(context=updated), 4)
        # The computation is lazy, but both entry points validate all three
        # pieces of an update before returning a callable.
        for build in (substitute_context, substitute_term):
            for args in ((None, x, increment), (term, "x", increment), (term, x, None)):
                with self.subTest(build=build, args=args), self.assertRaises(TypeError):
                    build(*args)

    def test_updated_lookup_is_lazy_and_reads_the_old_context(self):
        x, y = Name(), Name()
        values = {x: 1, y: 2}
        calls = []

        def increment(lookup):
            calls.append(x)
            return 1 + lookup(x)

        lookup = substitute_context(values.__getitem__, x, increment)
        self.assertEqual(lookup(y), 2)
        self.assertEqual(calls, [])
        self.assertEqual(lookup(x), 2)
        self.assertEqual(calls, [x])
        self.assertEqual(values[x], 1)

    def test_semantic_substitution_commutes_with_renaming(self):
        x, y = Name(), Name()
        term = lambda lookup: lookup(x) - lookup(y)
        arg = lambda lookup: lookup(x) + 1
        lookup = {x: 10, y: 20}.__getitem__
        left = swap(substitute_term(term, x, arg), x, y)
        right = substitute_term(swap(term, x, y), y, swap(arg, x, y))
        self.assertEqual(left(lookup), 11)
        self.assertEqual(right(lookup), 11)
