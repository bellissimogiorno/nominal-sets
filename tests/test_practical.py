"""Check common mistakes when filling templates made from Python data."""

if __name__ == "__main__":
    from pathlib import Path
    from runpy import run_path
    helper = Path(__file__).resolve().with_name("_direct.py")
    if not helper.is_file():
        raise SystemExit(f"No tests ran. Incomplete source tree. Restore {helper}.")
    run = run_path(str(helper))["run"]
    raise SystemExit(run(__file__, __doc__))

from copy import deepcopy
import unittest

from nominal_sets import Abs, Name, Nom, closure, support, supported


class TemplateUse(unittest.TestCase):
    def test_replace_a_remembered_name_with_data(self):
        x = Name("x")
        pair = lambda y: (x, y)
        for fn in (pair, supported(pair, x)):
            with self.assertRaisesRegex(TypeError, r"closure\(lambda saved, y:"):
                Abs(x, fn).instantiate(7)
        explicit = closure(lambda saved, y: (saved, y), x)
        self.assertEqual(Abs(x, explicit).instantiate(7)("hello"), (7, "hello"))

    def test_copy_individual_slots_for_independent_edits(self):
        x = Name("stop")
        stop = {"notes": []}
        stops = Abs(x, [x, x]).instantiate(stop)
        self.assertIs(stops[0], stop)
        self.assertIs(stops[1], stop)
        independent = [deepcopy(item) for item in stops]
        independent[0]["notes"].append("collect parcel")
        self.assertEqual(independent[1], {"notes": []})
        self.assertEqual(stop, {"notes": []})

    def test_scalar_hint_never_splits_into_characters_by_accident(self):
        with self.assertRaisesRegex(TypeError, r"Nom\.fresh\(hint\)"):
            Nom.fresh_many("relay")
        self.assertEqual(Nom.fresh_many(["relay"]).map(len).release(), 1)
        self.assertEqual(Nom.fresh_many(list("relay")).map(len).release(), 5)

    def test_unsupported_values_suggest_an_alternative(self):
        for collection in (set, frozenset):
            with self.assertRaisesRegex(TypeError, "list or tuple"):
                support({"visits": collection([Name("place")])})
        with self.assertRaisesRegex(TypeError, "string-keyed dict or a frozen dataclass"):
            support(object())
