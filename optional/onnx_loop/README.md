# Which 2 stops the loop? Try it in ONNX

A loop reads `p_N` to decide whether to continue. It should always read a constant equal to 2. If we accidentally connect it to a user input that also happens to be 2, our test still gets the expected answer of 16. Change that input to 3 and we get 32. Can we detect the changed connection **without running the model**?

This is an optional extension to [the short lesson](../../docs/LOOP.md). You can start here if you know ONNX. The [short Python example](../../examples/loop.py) works without ONNX or NumPy. The [extension package](../__init__.py) and `nominal_onnx.py` come with the source archive. Installing the Nominal Sets wheel alone gives you the library.

**What do I need?** For Nominal Sets and all 20 lessons, just Python. For the real models on this page, install ONNX and NumPy separately. Let pip install ONNX’s own dependencies, including protobuf and ml_dtypes. This example uses ONNX’s Python reference evaluator. It needs neither ONNX Runtime nor ONNX Script.

## Run the experiment

Open a terminal beside `pyproject.toml`. Run `python3 optional/onnx_loop/with_onnx.py --help` to see the options before installing anything. On Windows, use `py -3` in place of `python3`.

The demonstration uses ONNX 1.24.0 and NumPy in a Python 3.11 or newer environment. If you have them already, skip to the demonstration. The [main lesson](../../docs/LOOP.md) still works on Python 3.10.

If you need a new environment, choose a fresh folder outside the project and keep this terminal open. On macOS or Linux run

```sh
python3 -m venv "$HOME/nominal-loop-env"
. "$HOME/nominal-loop-env/bin/activate"
```

On Windows PowerShell run

```powershell
py -3 -m venv "$HOME/nominal-loop-env"
& "$HOME/nominal-loop-env/Scripts/Activate.ps1"
```

If activation is disabled, use `& "$HOME/nominal-loop-env/Scripts/python.exe"` in place of `python` in the commands below.

If you need the packages, install them in that environment.

```sh
python -m pip install onnx==1.24.0 numpy
```

Run the [demonstration](with_onnx.py). It imports Nominal Sets from this checkout, builds all three models in memory and runs offline. You can also invoke the script by its full path from another directory. If Python says it already loaded another copy of `nominal_sets`, a startup hook imported that copy before the script ran. Start in a fresh environment without that import and install the optional packages there.

```sh
python optional/onnx_loop/with_onnx.py
```

[The model builder](loop_check.py) puts a `Constant` and a `Loop` in the true branch of an `If`, then runs shape inference. The three inputs to `Loop` are `["", "C", "X"]`. The empty string leaves the trip count unset. Keep it in place so that `C` supplies the starting condition and `X` supplies the number to double. With `C` true, the body doubles `X` and tests whether its zero-based iteration number is less than the constant. Starting at 2, it produces 4, 8 and 16. The last test is false and we keep 16.

The script calls `compose.add_prefix` with `rename_edges=True`. The graph input `N` becomes `p_N`. The constant `p_N` and the operand that reads it both become `p_p_N`. **The script deliberately changes one operand in a copy** to create the third model. This makes the example repeatable on a working ONNX release. The edited copy recreates the change of source reported for [the historical revision](../../docs/LOOP.md#where-the-example-came-from) with `rename_edges=False` after shape inference. In both cases `p_N` came to refer to the model input. Stock ONNX 1.24.0 preserved the connection on this fixture with either setting.

The contributor’s correction to the proposal has a different outcome for this example with `rename_edges=False`. The input and the constant then share the name `p_N`, so validation rejects the collision. That case is outside the table below.

## Read the result

All three models pass `checker.check_model(..., full_check=True)`. The binding comparison locates one change in the edited copy.

```text
main/If[0].then_branch/Loop[1].body/Less[0].input[1]
  'p_N' from main/If[0].then_branch/Constant[0].output[0] -> 'p_N' from main/input[2]
```

The indices start at zero. Follow the second operand of `Less` inside the loop body. Its spelling is identical in the original and edited models. Its producer has moved from the local constant to the third graph input. What would you expect when `N` is 3?

ONNX's `ReferenceEvaluator` gives these results with `C` true and `X = 2`.

The original is `before`. The correctly prefixed model is `renamed`. The deliberately faulty copy is `captured`.

| N | Original | Renamed | Captured |
|---:|---:|---:|---:|
| 2 | 16 | 16 | 16 |
| 3 | 16 | 16 | 32 |
| 1 | 16 | 16 | 8 |
| 0 | 16 | 16 | 4 |

At `N = 3`, the edited loop doubles one extra time on pass 3 and returns 32, just as in the [Python walkthrough](../../docs/LOOP.md). At zero, the edited loop doubles once before it asks whether 0 is less than 0. Set `C` to false and the other branch returns 2 in all three models.

## Repair the reference

Start `python` in the source directory. Enter the lines marked `>>>`, omitting the prompt. Keep the renamed definitions and take the operand spelling directly from the constant's output.

```pycon
>>> import sys
>>> sys.path.insert(0, "src")
>>> from nominal_sets import alpha_eq
>>> from optional.onnx_loop.loop_check import loop_nodes
>>> from optional.onnx_loop.nominal_onnx import bindings, assert_same_bindings
>>> from optional.onnx_loop.with_onnx import make_models, results
>>> before, renamed, captured = make_models()
>>> original = bindings(before)
>>> alpha_eq(original, bindings(renamed)), alpha_eq(original, bindings(captured))
(True, False)
>>> results(captured, enabled=False)
[2.0, 2.0, 2.0, 2.0]
>>> constant, less = loop_nodes(captured)
>>> less.input[1] = constant.output[0]
>>> assert_same_bindings(before, captured)
>>> results(captured)
[16.0, 16.0, 16.0, 16.0]

```

The four 2s come from the false branch. No loop ran, so they tell us nothing about the broken connection. Use the Boolean `False` without quotes. A string such as `"False"` contains text and Python treats it as true. The helper rejects it.

After the repair the assertion returned quietly. That means the repaired model passed the binding check. By default `results(captured)` takes the true branch. The four 16s then confirm the repair on our test inputs.

## Which inputs do the nodes use?

Stay in the same session. Make new models so we can inspect the faulty copy again after the repair. The adapter gives each graph definition a binder. Open all the outer graph’s binders together and look for the resulting input names in the nodes, including their nested graphs.

```pycon
>>> from nominal_sets import open_prefix, support
>>> def used_inputs(model):
...     declarations, graph = open_prefix(bindings(model))
...     inputs, dense, sparse, nodes, outputs, annotations = graph
...     used = support(nodes)
...     return [name.hint for name in inputs if name in used]
...
>>> [used_inputs(model) for model in make_models()]
[['C', 'X'], ['p_C', 'p_X'], ['p_C', 'p_X', 'p_N']]

```

Only the edited copy reads the third input. The test uses name identity. The hint simply displays the answer. Using `support(graph)` would also count the input list itself and report every input. This inspection shows a change in the set of inputs mentioned by this fixture. A rewrite can still redirect one use while keeping that set unchanged. Use the full comparison to check each connection.

## What the comparison establishes

[The example adapter](nominal_onnx.py) supplies the ONNX rules. It resolves each model independently, using a fresh `Name` for each definition. A child graph inherits the definitions visible at its enclosing node. An initializer that provides an input's default shares that input's binding. The adapter records references in node inputs, graph outputs, defaults and `value_info`. It wraps each graph in `Abs` objects in declaration order. Nominal Sets compares the resulting terms with `alpha_eq`. The paths in the diagnostic help explain a failed comparison.

For your own **name-only rewrite**, call `assert_same_bindings(before, after)` with two distinct `ModelProto` objects. Save a deep copy before editing in place. The assertion checks both models without running them. A changed binding raises `AssertionError` when the models otherwise match. If ONNX checking fails, the adapter cannot resolve a name, or the rewrite changes data or structure, the check raises `ValueError`. Passing these checks gives no guarantee that a runtime will accept the model. The lower-level `bindings` term alone omits data such as the constant's value.

The comparison assumes corresponding declarations, nodes, attributes and ports in the same order. Two sibling branches can use the same local name. The adapter conservatively declines a local definition that hides a visible outer one, even in cases the ONNX checker accepts. The comparison depends on these scope rules and cannot establish general numerical equivalence.

- **Which names can change?** Node names and the names of graph inputs, outputs, node ports, initializers and value annotations. The adapter also ignores the name of a sparse initializer’s index tensor. Graph names, strings in attributes and other metadata must stay unchanged.
- **Which models can I try?** Small, self-contained standard-domain graphs. The adapter declines other operator domains, local functions, external data, training information, device configurations and quantization annotations.

## Test a rename

In the same Python session, try the flag combination that motivated the study. Start with the supplied `before` model. You can then repeat this check with one of your own small models whose definitions stay in the same order.

Give `add_prefix` a copy of the model and check that it leaves that copy unchanged, as promised by the default `inplace=False`. Next check the spellings visible to a caller. Finally compare bindings with the saved original.

```pycon
>>> from copy import deepcopy
>>> from onnx import compose
>>> source = deepcopy(before)
>>> candidate = compose.add_prefix(source, "p_", rename_edges=False)
>>> source == before
True
>>> [v.name for v in candidate.graph.input], [v.name for v in candidate.graph.output]
(['p_C', 'p_X', 'p_N'], ['p_Y'])
>>> assert_same_bindings(before, candidate)

```

Why all three checks? A rewrite could change its input as well as the result. Comparing two changed models could then miss the mistake. Even an untouched copy passes a binding check, but its output is still called `Y`. The deliberately edited model had every public name right and still read the wrong loop bound. A changed producer gives you a use to inspect.

## Can we break the loop without changing any operator input?

Stay in the same session. The loop body returns two things after each pass. Its first output tells the loop whether to continue. Its second supplies the running number for the next pass, or the final answer if we stop. Which number does it return?

```pycon
>>> from onnx import helper
>>> bypassed = deepcopy(before)
>>> branch = helper.get_node_attr_value(bypassed.graph.node[0], "then_branch")
>>> body = helper.get_node_attr_value(branch.node[1], "body")
>>> body.input[2].name, body.output[1].name
('state', 'next')

```

**Leave the first output alone.** It answers “Should I go round again?” If you replace it with the incoming condition, the loop starts with `True` and returns `True` on every pass. That edit passes the ONNX checker and would run forever. There is no trip count to stop it.

The first two inputs are the pass number and the incoming condition. The third input, `state`, is the number we received. The second output, `next`, is the doubled number. Change just the **second output** of the body so it returns the number it received. Predict the result before running the last line.

```pycon
>>> body.output[1].name = body.input[2].name
>>> alpha_eq(bindings(before), bindings(bypassed))
False
>>> results(bypassed)
[2.0, 2.0, 2.0, 2.0]

```

On each pass `Add` still computes 2 + 2. We throw away its 4 and return 2. A comparison that visits every operator input can miss this mistake. A graph output also refers to a definition, so the adapter includes it in the term that Nominal Sets compares.

**Why use input 2?** A pass has three inputs. Input 0 is the counter, input 1 is a yes-or-no answer and input 2 is the number being doubled. The counter at the end of the original loop happens to be 2 too. Returning the counter could give you the number you predicted for the wrong reason. The helper checks the model and requires the evaluator to return a single floating-point number of type `float32`. Converting a result to a Python float too soon would hide the difference between the counter and the running number.

**What if I make a different edit?** The `results` helper is for this example alone. It supplies three scalar inputs in order, the Boolean `C`, the floating-point number `X` and the integer `N`. It checks these declarations, rejects ambiguous names and expects the operator layout and empty trip-count slot of the lesson. You can add trailing `Identity` copies. A second loop is outside the exercise, even if nobody reads its result. The evaluator can still execute it.

Before running any row the helper checks that the first output still comes from `Less` and that the comparison becomes false within four passes for all four inputs in the table. For instance, changing the comparison to `2 < N` would stop immediately for 2 but continue forever for 3. The helper reports the problem before starting the evaluator. It does not change the model or add a trip count. For your own models, use `assert_same_bindings` to compare references without executing either graph. A successful comparison cannot establish termination.

## Check the example

Type `exit()` to leave Python. Run the [optional tests](test_onnx_loop.py) from the source directory. They check the script’s printed report and table, the repair, both branches and the limits of the comparison.

One test also runs `rename_edges=False` on the installed ONNX, with no injected edit. It checks the renamed declarations, the `value_info` entry for the constant and the reference to the constant. This test checks the connection in the installed version. It cannot tell whether the flag was forwarded. For example, ONNX 1.24.0 uses the default `rename_edges=True` on the recursive call in this fixture and preserves the connection. The [historical revision](../../docs/LOOP.md#where-the-example-came-from) forwarded the flag and lost the connection.

How do we catch an implementation that ignores the flag altogether? A separate test inserts an `Identity` between the top-level `If` and the model output. The intermediate value `bridge` has no annotation. With `rename_edges=False` it should stay `bridge`. With `True` it should become `p_bridge`. Both names must still connect the same producer to the same reader. This checks the flag at the top level. Recursive calls need their own spelling checks.

With ONNX 1.24.0 and NumPy available, expect 28 tests and `OK` with no skips. If you see `OK (skipped=25)`, only the three command-line checks ran. They cover help, unexpected arguments, missing packages and an earlier startup import. Use the same interpreter for installation and testing.

```sh
python -m unittest discover -s optional/onnx_loop
```

The body has two reads of the running value. Redirect either input of `Add` to the original `X` and the loop adds 2 each time. In three passes it reaches 4, 6 and 8. Redirect both inputs at once and the report must list two places to repair, even though both read the same value. Other tests change a reference while keeping every answer in the table above. For instance, a constant equal to 2 can take the place of `X` without changing the result when we supply 2. The binding check still detects the change.

One test changes only a `value_info` entry, the annotation that records a value’s type and shape. All the numerical answers stay the same. The binding comparison still shows which definition the annotation now describes. This is a useful case for checking references beyond the operands that get executed.
