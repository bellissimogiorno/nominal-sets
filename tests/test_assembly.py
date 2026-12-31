"""Check that exchanging registers and renaming them give the same program result."""

if __name__ == "__main__":
    from pathlib import Path
    from runpy import run_path
    helper = Path(__file__).resolve().with_name("_direct.py")
    if not helper.is_file():
        raise SystemExit(f"No tests ran. Incomplete source tree. Restore {helper}.")
    run = run_path(str(helper))["run"]
    raise SystemExit(run(__file__, __doc__))

from itertools import product
import unittest

from examples.assembly import programs
from nominal_sets import Abs, Name, assembly as a, support


class AssemblyTests(unittest.TestCase):
    def test_operand_and_return_read_the_same_empty_registers(self):
        for read in (a.eval_operand, lambda operand: a.evaluate(a.Ret(operand))):
            self.assertEqual(read(a.Lit(-3)), -3)
            with self.assertRaisesRegex(NameError, "unbound register .*missing"):
                read(a.Var(Name("missing")))
            with self.assertRaisesRegex(TypeError, "operand"):
                read(0)

    def test_examples(self):
        direct, swapped = programs()
        self.assertFalse(support((direct, swapped)))
        self.assertEqual(a.evaluate(direct), 6)
        self.assertEqual(a.evaluate(swapped), 3)
        self.assertEqual(a.normalise(direct), direct)
        reduced = a.normalise(swapped)
        self.assertEqual(a.normalise(reduced), reduced)
        self.assertEqual(a.evaluate(reduced), 3)

    def test_long_swap_free_program_is_already_normal(self):
        program = a.Ret(a.Lit(0))
        for i in range(2000):
            program = a.Add(a.Lit(i), a.Lit(1), Abs(Name(), program))
        self.assertIs(a.normalise(program), program)

    def test_cancelling_exchanges_reuse_the_original_suffix(self):
        x, y = a.Var(Name("x")), a.Var(Name("y"))
        tail = a.Add(x, a.Lit(1), Abs(y.name, a.Ret(y)))
        self.assertIs(a.normalise(a.Swp(x, y, a.Swp(y, x, tail))), tail)
        self.assertIs(a.normalise(a.Swp(x, x, tail)), tail)

    def test_long_run_of_exchanges_does_not_recurse_through_the_tail(self):
        x, y, z = (a.Var(Name(label)) for label in "xyz")
        # Each pair rotates the register contents. Three rotations cancel.
        program = a.Ret(z)
        for _ in range(1000):
            program = a.Swp(x, y, a.Swp(y, z, program))
        self.assertEqual(a.normalise(program), a.Ret(x))
        # An earlier exchange must not traverse the long run either.
        inner = a.add(z, y, lambda _: program)
        result = a.normalise(a.Swp(x, y, inner))
        self.assertEqual(result, a.add(z, x, lambda _: a.Ret(y)))

    def test_swap_order_matches_a_register_machine(self):
        # A list of three integers gives the expected answer independently
        # of the normaliser’s renaming or the evaluator’s table of names.
        names = (Name("r"), Name("r"), Name("r"))
        registers = tuple(map(a.Var, names))
        exchanges = [(0, 1), (0, 2), (1, 2), (1, 1)]
        for swaps in product(exchanges, repeat=2):
            initial = (3, -2, 9)
            expected = list(initial)
            for i, j in swaps:
                expected[i], expected[j] = expected[j], expected[i]
            for index, register in enumerate(registers):
                with self.subTest(swaps=swaps, result=index):
                    tail = a.Ret(register)
                    for i, j in reversed(swaps):
                        tail = a.Swp(registers[i], registers[j], tail)
                    original = initial.index(expected[index])
                    self.assertEqual(a.normalise(tail), a.Ret(registers[original]))
                    for name, value in zip(names, initial):
                        tail = a.Add(a.Lit(value), a.Lit(0), Abs(name, tail))
                    self.assertEqual(a.evaluate(tail), expected[index])

    def test_shadowed_register_binds_only_in_the_continuation(self):
        x = a.Var(Name("x"))
        increment = a.Add(x, a.Lit(1), Abs(x.name, a.Ret(x)))
        self.assertEqual(support(increment), {x.name})
        with self.assertRaisesRegex(NameError, "unbound register"):
            a.evaluate(increment)
        full = a.Add(a.Lit(2), a.Lit(3), Abs(x.name, increment))
        self.assertEqual(a.evaluate(full), 6)

    def test_deep_shadowing_reads_before_rebinding(self):
        x = a.Var(Name("x"))
        program = a.Ret(x)
        for _ in range(1500):
            program = a.Add(x, a.Lit(1), Abs(x.name, program))
        program = a.Add(a.Lit(2), a.Lit(3), Abs(x.name, program))
        self.assertIs(a.normalise(program), program)
        self.assertEqual(a.evaluate(program), 1505)

    def test_swapped_free_register_is_checked_only_on_read(self):
        x, y = a.Var(Name("x")), a.Var(Name("y"))
        # x starts at 4. The swap moves that value to y. Rebinding x
        # now assigns a different register, leaving the 4 available.
        def program(rest):
            return a.Add(a.Lit(2), a.Lit(2), Abs(x.name, a.Swp(x, y, rest)))

        with self.assertRaisesRegex(NameError, "unbound register .*y"):
            a.evaluate(program(a.Ret(x)))
        tail = a.Add(y, a.Lit(5), Abs(x.name, a.Ret(y)))
        self.assertEqual(a.evaluate(program(tail)), 4)
        self.assertEqual(a.evaluate(a.normalise(program(tail))), 4)

    def test_swap_avoids_capture_under_another_add(self):
        x, y = a.Var(Name("x")), a.Var(Name("y"))
        tail = a.Add(a.Lit(1), a.Lit(2), Abs(x.name, a.Ret(y)))
        result = a.normalise(a.Swp(x, y, tail))
        self.assertEqual(support(result), {x.name})
        self.assertEqual(result, a.add(a.Lit(1), a.Lit(2), lambda _: a.Ret(x)))
        self.assertEqual(a.evaluate(a.Add(a.Lit(3), a.Lit(4), Abs(x.name, result))), 7)

    def test_invalid_instructions_have_specific_diagnostics(self):
        x = a.Var(Name())
        with self.assertRaisesRegex(TypeError, "integer"):
            a.Lit(True)
        with self.assertRaisesRegex(TypeError, "Name"):
            a.Var("x")
        with self.assertRaisesRegex(TypeError, "continuation"):
            a.Add(x, x, a.Ret(x))
        with self.assertRaisesRegex(TypeError, "register"):
            a.Swp(x, a.Lit(1), a.Ret(x))
        with self.assertRaisesRegex(ValueError, "sort"):
            a.Swp(x, a.Var(Name(sort="other")), a.Ret(x))
        with self.assertRaisesRegex(TypeError, "operand"):
            a.Ret(1)
        with self.assertRaisesRegex(TypeError, "operand"):
            a.Add(x, 2, Abs(x.name, a.Ret(x)))
        with self.assertRaisesRegex(TypeError, "continuation"):
            a.Add(x, x, Abs(x.name, x))
        with self.assertRaisesRegex(TypeError, "program"):
            a.Swp(x, x, x)
        with self.assertRaisesRegex(TypeError, "program"):
            a.evaluate(123)
