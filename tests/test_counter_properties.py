"""Use Hypothesis to check that only integer counter updates can spend an output."""

if __name__ == "__main__":
    from pathlib import Path
    from runpy import run_path
    helper = Path(__file__).resolve().with_name("_direct.py")
    if not helper.is_file():
        raise SystemExit(f"No tests ran. Incomplete source tree. Restore {helper}.")
    run = run_path(str(helper))["run"]
    raise SystemExit(run(__file__, __doc__))

from importlib.util import find_spec
import unittest

from examples.idealised_eutxo import increment
from nominal_sets import eutxo as e


if find_spec("hypothesis") is not None:
    from hypothesis import given, strategies as st

    class CounterProperties(unittest.TestCase):
        @given(st.one_of(st.booleans(), st.integers(-(2**53), 2**53).map(float)))
        def test_integer_state_on_both_sides(self, lookalike):
            """Replacing either integer by an equal float or bool invalidates the spend."""
            old, new = e.position(), e.position()
            rule = e.Val(increment)

            def update(before, after):
                issue = e.Transaction(outputs=(e.Output(old, before, rule),))
                spend = e.Transaction((e.Input(old, "increment"),), (e.Output(new, after, rule),))
                return e.Chunk.from_transactions((issue, spend))

            # Within this range every integer has an exact float representation.
            n = int(lookalike)
            for before, after in ((lookalike, n + 1), (n - 1, lookalike)):
                self.assertTrue(e.is_blockchain(update(int(before), int(after))))
                with self.assertRaisesRegex(e.ValidationError, "input 1 rejected"):
                    update(before, after)
