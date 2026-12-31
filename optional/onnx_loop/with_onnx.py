"""Which 2 stops the loop? Follow the same use through three ONNX models.

From the source root run python3 optional/onnx_loop/with_onnx.py.
See README.md
https://github.com/bellissimogiorno/nominal-sets/blob/main/optional/onnx_loop/README.md
"""
from copy import deepcopy
from pathlib import Path
import sys

if __name__ == "__main__":
    # Help and argument errors must work before the optional packages are installed.
    import argparse

    parser = argparse.ArgumentParser(
        allow_abbrev=False,
        description="Which 2 stops the loop? Compare the original ONNX model, "
                    "a correct rename and a deliberate change to one reference.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""Run without arguments to build and check the three models in memory.
Use Python 3.11 or newer with ONNX 1.24.0 and NumPy.
For setup and the repair exercise see optional/onnx_loop/README.md.

From the folder containing pyproject.toml, run
  python optional/onnx_loop/with_onnx.py
For the interactive lesson without ONNX or NumPy, run
  python -m examples loop --shell""",
    )
    parser.parse_args()

    root = Path(__file__).resolve().parents[2]
    expected = root / "src/nominal_sets/__init__.py"
    if not expected.is_file():
        raise SystemExit(f"Incomplete source tree. Restore {expected}.")
    # A startup import wins even over a new entry at the front of sys.path.
    # Restarting with -S would also hide the optional ONNX installation.
    if "nominal_sets" in sys.modules:
        loaded = getattr(sys.modules["nominal_sets"], "__file__", None)
        if not loaded or Path(loaded).resolve() != expected.resolve():
            raise SystemExit("Python already loaded another copy of nominal_sets. "
                             "Use a fresh environment without that startup import. "
                             "See optional/onnx_loop/README.md.")
    sys.path[:0] = [str(root / "src"), str(root)]

try:
    import numpy as np
    from onnx import TensorProto, compose, helper
    from onnx.reference import ReferenceEvaluator
except ImportError as error:
    if __name__ != "__main__":
        raise
    raise SystemExit(
        f"Could not load the optional ONNX example. {error}\n"
        "In a Python 3.11+ environment run python -m pip install onnx==1.24.0 numpy\n"
        "For setup see optional/onnx_loop/README.md.\n"
        "For the offline lesson run python -m examples loop beside pyproject.toml."
    ) from None

from optional.onnx_loop.loop_check import loop_nodes, make_loop
from optional.onnx_loop.nominal_onnx import assert_same_bindings, bindings

INPUTS = (2, 3, 1, 0)


def make_models():
    """Prefix consistently, then deliberately redirect one operand in a copy."""
    before = make_loop()
    source = deepcopy(before)
    renamed = compose.add_prefix(source, "p_", rename_edges=True)
    if source != before:
        raise AssertionError("The prefix operation changed its input despite inplace=False")
    captured = deepcopy(renamed)
    constant, less = loop_nodes(captured)
    parameter = captured.graph.input[2].name
    if (parameter, constant.output[0], less.input[1]) != ("p_N", "p_p_N", "p_p_N"):
        raise AssertionError("Expected input p_N and both the constant and its use to read p_p_N")

    # The old spelling now denotes the graph input. This edit creates the fault.
    less.input[1] = parameter
    return before, renamed, captured


def _check_demo_stop(model):
    """Check the little loop's continuation before handing it to the evaluator."""
    # The evaluator can run a node even if its output is unused. Check
    # the whole layout before reasoning about the one Loop we understand.
    def expect(graph, *operators):
        actual = tuple(node.op_type for node in graph.node)
        # The wiring exercises may include extra Identity copies.
        if actual[:len(operators)] != operators or any(op != "Identity" for op in actual[len(operators):]):
            raise ValueError(f"Unexpected operators in {graph.name!r}. Use the single Loop from this lesson.")

    expect(model.graph, "If")
    choose = model.graph.node[0]
    branch = helper.get_node_attr_value(choose, "then_branch")
    expect(branch, "Constant", "Loop")
    expect(helper.get_node_attr_value(choose, "else_branch"), "Identity")
    constant, loop = branch.node[:2]
    if tuple(map(bool, loop.input)) != (False, True, True):
        raise ValueError("Keep Loop input 0 empty and supply the condition and running value at inputs 1 and 2.")
    body = helper.get_node_attr_value(loop, "body")
    expect(body, "Less", "Add")
    less = body.node[0]
    if body.output[0].name != less.output[0]:
        raise ValueError("Keep the Less result as body.output[0]. Edit body.output[1] for the running value.")

    # With no trip count, even a checker-valid edit can run forever.
    # Only the pass number, fixed limit and input N occur in this lesson's
    # comparison. Check every row before executing any of them.
    i, limit, parameter = body.input[0].name, constant.output[0], model.graph.input[2].name
    left, right = less.input
    if len({i, limit, parameter}) != 3 or not {left, right} <= {i, limit, parameter}:
        raise ValueError("Use distinct names for the pass number, fixed limit and input N in this exercise")
    for n in INPUTS:
        values = {limit: helper.get_node_attr_value(constant, "value_int"), parameter: n}
        for step in range(4):
            values[i] = step
            if values[left] >= values[right]:
                break
        else:
            raise ValueError(f"At N = {n}, Less is still true after four passes. Check both operands.")


def results(model, *, enabled=True):
    """Evaluate this lesson's four rows with X = 2. Each takes at most four passes."""
    if not isinstance(enabled, (bool, np.bool_)):
        raise TypeError("Use enabled=True or enabled=False, without quotes.")
    bindings(model)  # Full ONNX check and unambiguous names in nested scopes.
    # We supply C, X and N by position. The evaluator accepts some wrong
    # types silently, for instance a non-empty string as a true condition.
    ports = [value.type.tensor_type for value in model.graph.input]
    if ([port.elem_type for port in ports] != [TensorProto.BOOL, TensorProto.FLOAT, TensorProto.INT64]
            or any(not port.HasField("shape") or port.shape.dim for port in ports)):
        raise ValueError("Expected three scalar inputs in order. Use BOOL for C, FLOAT for X and INT64 for N.")
    _check_demo_stop(model)
    evaluator = ReferenceEvaluator(model)
    names = [value.name for value in model.graph.input]
    answers = []
    for n in INPUTS:
        data = (np.array(enabled), np.array(2, dtype=np.float32), np.array(n, dtype=np.int64))
        feed = dict(zip(names, data, strict=True))
        answer, = evaluator.run(None, feed)
        value = np.asarray(answer)
        if value.shape != () or value.dtype != np.float32:
            raise ValueError(f"Expected a float32 scalar at N = {n}, got {value.dtype} with shape {value.shape}. "
                             "Check which value the loop returns.")
        answers.append(float(value))
    return answers


def main():
    before, renamed, captured = make_models()
    assert_same_bindings(before, renamed)
    print("The prefix operation preserved the bindings in this model.")
    try:
        assert_same_bindings(before, captured)
    except AssertionError as error:
        if "Less[0].input[1]" not in str(error) or "main/input[2]" not in str(error):
            raise
        print("The deliberate edit in the captured copy changed one producer.")
        print(error)
    else:
        raise AssertionError("Expected the edit to change the producer of the loop bound")

    print("\nAll three models pass full ONNX checking. The table uses C = True and X = 2.")
    columns = [results(model) for model in (before, renamed, captured)]
    print("N   original   renamed   captured")
    for n, old, new, edited in zip(INPUTS, *columns, strict=True):
        print(f"{n}   {old:8g}   {new:7g}   {edited:8g}")
        if (old, new, edited) != (16, 16, 2 ** (n + 2)):
            raise AssertionError(f"Unexpected reference results at N = {n}")


if __name__ == "__main__":
    main()
