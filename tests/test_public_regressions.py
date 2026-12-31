"""Check that copying data preserves names, bindings and callbacks."""

if __name__ == "__main__":
    from pathlib import Path
    from runpy import run_path
    helper = Path(__file__).resolve().with_name("_direct.py")
    if not helper.is_file():
        raise SystemExit(f"No tests ran. Incomplete source tree. Restore {helper}.")
    run = run_path(str(helper))["run"]
    raise SystemExit(run(__file__, __doc__))

from copy import copy, deepcopy
from functools import partial
import unittest

from nominal_sets import Name, OrbitMap, alpha_eq, closure, swap
from nominal_sets.eutxo import Context, Input, Output, Val, ValFin, position


class CopyingConstants(unittest.TestCase):
    def test_copying_preserves_the_connection_between_a_callback_and_a_name(self):
        x, y = Name("x"), Name("y")
        callback = swap(lambda: x, x, y)
        packet = {"target": y, "read": callback, "history": [y]}
        self.assertIs(copy(callback), callback)
        clone = deepcopy(packet)
        self.assertIs(clone["read"], callback)
        self.assertIs(clone["read"](), clone["target"])
        self.assertIs(clone["history"][0], y)
        self.assertIsNot(clone["history"], packet["history"])

    def test_copied_closure_keeps_its_orbit_but_copies_its_captures(self):
        name = Name()
        fn = closure(partial(lambda data: data), [name])
        table = OrbitMap([(fn, name)])
        clone = deepcopy(fn)

        self.assertIsNot(clone(), fn())
        self.assertTrue(alpha_eq(clone, fn))
        self.assertIs(table[clone], name)
        self.assertIs(deepcopy(table)[fn], name)

    def test_copying_either_side_preserves_a_finite_validator_decision(self):
        predicate = partial(lambda result, datum, context: result, True)
        output = Output(position(), validator=Val(predicate))
        context = Context((Input(position()),), (output,))
        table = ValFin([(None, context, True)])

        self.assertTrue(table.validate(None, context))
        self.assertTrue(deepcopy(table).validate(None, context))
        self.assertTrue(table.validate(None, deepcopy(context)))
        self.assertEqual(deepcopy(table), table)
