"""Check how machines remember names across a sequence of inputs."""

if __name__ == "__main__":
    from pathlib import Path
    from runpy import run_path
    helper = Path(__file__).resolve().with_name("_direct.py")
    if not helper.is_file():
        raise SystemExit(f"No tests ran. Incomplete source tree. Restore {helper}.")
    run = run_path(str(helper))["run"]
    raise SystemExit(run(__file__, __doc__))

from itertools import product
import pickle
import unittest

from examples.automata import first_only, third_repeats
from nominal_sets import Name, OrbitMap, orbit_key
from nominal_sets.automata import Automaton, State


class AutomataTests(unittest.TestCase):
    def test_example_languages(self):
        # All equality patterns of up to four positions are represented.
        alphabet = tuple(Name() for _ in range(4))
        either, first = third_repeats(), first_only()
        for length in range(5):
            for word in product(alphabet, repeat=length):
                self.assertEqual(either.accepts(iter(word)), length == 3 and word[2] in word[:2])
                self.assertEqual(first.accepts(iter(word)), length == 3 and word[2] == word[0])
        x, y, z = either.distinguish(first)
        self.assertNotEqual(x, y)
        self.assertEqual(y, z)

    def test_words_must_keep_the_order_and_repetitions_of_events(self):
        a, b = Name(), Name()
        machine = third_repeats()
        self.assertTrue(machine.accepts(iter((a, b, b))))
        for bad in ({a, b, b}, {a: 1, b: 2}, frozenset(), "", b""):
            self.assertRaisesRegex(TypeError, "in order", machine.accepts, bad)

    def test_empty_language_and_empty_word_are_different(self):
        q = State("start")
        accept_empty, reject_all = Automaton(q, [], [q]), Automaton(q, [], [])
        self.assertEqual(accept_empty.shortest_word(), ())
        self.assertIsNone(reject_all.shortest_word())
        self.assertEqual(accept_empty.distinguish(reject_all), ())
        self.assertIsNone(accept_empty.run([Name()]))

    def test_acceptance_is_per_orbit(self):
        a, b, x, y = Name(), Name(), Name(), Name()
        q, one = State("start"), State("one", (a,))
        machine = Automaton(q, [
            (q, a, one),
            (one, a, State("two", (a, a))),
            (one, b, State("two", (a, b))),
        ], [State("two", (x, y))])
        self.assertFalse(machine.accepts([x, x]))
        self.assertTrue(machine.accepts([b, a]))
        self.assertEqual(machine.run([b, a]), State("two", (b, a)))
        x, y = machine.shortest_word()
        self.assertNotEqual(x, y)

    def test_rules_can_drop_reorder_and_repeat_input_names(self):
        a, b, c = Name(), Name(), Name()
        start = State("start")
        one = State("store", (a, a))
        two = State("store", (a, a, b))
        final = State("done", (c, b, c))
        machine = Automaton(start, [
            (start, a, one),
            (one, b, two),
            (two, c, final),
            (two, a, State("done", (b, b, b))),
        ], [final])
        x, y, z = Name(), Name(), Name()
        self.assertEqual(machine.run([x, y, z]), State("done", (z, y, z)))
        self.assertEqual(machine.run([x, y, x]), State("done", (y, y, y)))
        self.assertIsNone(machine.run([x, y, y]))
        self.assertTrue(machine.accepts([x, y, z]))
        self.assertFalse(machine.accepts([x, y, x]))

    def test_load_the_earlier_orbit_table_and_save_the_compiled_machine(self):
        # The previous representation stored acceptance by orbit key.
        a, b = Name(sort="id"), Name(sort="id")
        start = State("start")
        one = State("one", (a,))
        distinct = State("pair", (a, b))
        legacy = object.__new__(Automaton)
        legacy._sort = "id"
        legacy._initial = start
        legacy._rules = OrbitMap([((start, a), one), ((one, b), distinct)], default=None)
        legacy._accepting = {orbit_key(start), orbit_key(distinct)}
        machine = pickle.loads(pickle.dumps(legacy))
        for restored in (machine, pickle.loads(pickle.dumps(machine))):
            self.assertEqual(restored.shortest_word(), ())
            self.assertFalse(restored.accepts([a]))
            self.assertTrue(restored.accepts([b, a]))
            self.assertFalse(restored.accepts([a, a]))
            self.assertEqual(restored.run([b, a]), State("pair", (b, a)))
            self.assertRaisesRegex(ValueError, "sort", restored.run, [Name()])

    def test_product_remembers_sharing_between_registers(self):
        # After aa and ab, each machine alone is in the same orbit.
        # Only the joint state reveals that their remembered letters may differ.
        a, b = Name(), Name()
        start, yes = State("start"), State("yes")
        one, two = State("one", (a,)), State("two", (a,))

        def remember(second):
            return Automaton(start, [
                (start, a, one),
                (one, a, two),
                (one, b, State("two", (b,)) if second else two),
                (two, a, yes),
            ], [yes])

        first, second = remember(False), remember(True)
        word = first.distinguish(second)
        x, y, z = word
        self.assertNotEqual(x, y)
        self.assertNotEqual(first.accepts(word), second.accepts(word))
        self.assertIn(z, (x, y))

    def test_cycles_end_even_when_the_register_keeps_changing(self):
        a, b = Name(), Name()
        start, live = State("start"), State("remember", (a,))
        rules = [(start, a, live), (live, a, live), (live, b, State("remember", (b,)))]
        # A nonempty accepting set forces the search to explore the cycle.
        machine = Automaton(start, rules, [State("unreachable")])
        self.assertIsNone(machine.shortest_word())
        self.assertIsNone(machine.distinguish(Automaton(start, [], [])))

    def test_a_register_requires_a_real_name(self):
        class Pretend:
            __class__ = Name

        # isinstance alone would accept this object as a Name.
        self.assertRaisesRegex(TypeError, "register", State, "one", (Pretend(),))

    def test_invalid_rules_rejected_before_search(self):
        a, b = Name(), Name()
        q, live = State("start"), State("one", (a,))
        self.assertRaisesRegex(ValueError, "initial", Automaton, live, [], [])
        self.assertRaisesRegex(ValueError, "absent", Automaton, q, [(q, b, live)], [])
        self.assertRaisesRegex(ValueError, "duplicate", Automaton, q, [(q, a, q), (q, b, q)], [])
        self.assertRaises(TypeError, Automaton, q, [], [None])
        self.assertRaises(TypeError, State, 1)
        self.assertRaisesRegex(TypeError, "tuple", State, "one", [a])
        self.assertRaisesRegex(TypeError, "Name", State, "two", (a, "x"))
        self.assertRaises(TypeError, third_repeats().distinguish, None)

    def test_duplicate_orbit_stops_a_rule_stream_even_if_the_target_changes(self):
        q, a, b = State("start"), Name(), Name()

        def rules():
            yield q, a, State("one", (a,))
            yield State("one", (a,)), a, q
            yield State("one", (b,)), b, State("two", (b,))
            self.fail("a duplicate should be detected before reading another rule")

        self.assertRaisesRegex(ValueError, "duplicate", Automaton, q, rules(), [])
        self.assertRaisesRegex(TypeError, "State", Automaton, q, [(q, a, None)], [])

    def test_sorts_and_invalid_inputs_even_after_rejection(self):
        a = Name(sort="letter")
        machine = third_repeats(sort="letter")
        self.assertTrue(machine.accepts([a, a, a]))
        self.assertTrue(all(n.sort == "letter" for n in machine.shortest_word()))
        self.assertRaises(ValueError, machine.distinguish, third_repeats())
        self.assertRaises(ValueError, machine.accepts, [Name()])
        self.assertRaisesRegex(TypeError, "reuse", machine.accepts, [a, a, a, a, "bad"])
        self.assertRaises(ValueError, Automaton, State("start"), [], [State("bad", (a,))])
