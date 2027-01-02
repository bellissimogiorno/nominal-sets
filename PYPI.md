# Nominal Sets for Python

Nominal Sets is a library for working with **names, binding, substitution and scope**. This Python port of Murdoch J. Gabbay’s [Nominal Haskell](https://github.com/bellissimogiorno/nominal) package extends nominal techniques to Python data structures, syntax trees and [functions with explicit captures](https://github.com/bellissimogiorno/nominal-sets/blob/main/docs/FUNCTIONS.md).

A journey starts and ends at the same stop. A button says `"start"`. **How do you change both stops and leave the button alone?** Give the stops one shared marker. Two people can use the label `"start"` in independently built templates without accidentally connecting them.

## Install and run the demo

Use Python 3.10 or later with `pip`. The library has no third-party runtime dependencies. Run **one** of the following blocks in a terminal. If you see `>>>`, type `exit()` first.

**Already using an activated virtual environment?** Use its Python. If you already have Nominal Sets, pip may keep that version. To update it, add `--upgrade` after `install` in the first command.

```sh
python -m pip install nominal-sets
python -m nominal_sets --demo
```

**Starting from scratch?** Open a terminal in a new, empty folder. Choose the block for your system. These commands create and use a virtual environment called `.venv` without needing to activate it.

**macOS or Linux**

```sh
python3 -m venv .venv
.venv/bin/python -m pip install nominal-sets
.venv/bin/python -m nominal_sets --demo
```

**Windows PowerShell**

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install nominal-sets
.\.venv\Scripts\python.exe -m nominal_sets --demo
```

Look for these two results. The demo then exits.

```text
{'hops': ['home', 'park', 'home'], 'button': 'start'}
{'hops': ['work', 'park', 'work'], 'button': 'start'}
```

The distribution is `nominal-sets`. Python imports `nominal_sets`. Replace `--demo` with `--version` to see which version you installed. Omit `--demo` for help.

**Following an archived release?** To install the version described on this page, use `"nominal-sets==0.40.18"` in place of `nominal-sets` in the install command in a new environment. A plain install in a new environment selects the latest compatible release.

## Fill in a template

Save the code below as `trip.py` in the folder where you ran the demo, outside `.venv`. Both programs on this page use only the installed library. Run each file with the same Python that ran the demo.

| Your setup | First program | Second program |
|---|---|---|
| Activated environment | `python trip.py` | `python keep.py` |
| macOS or Linux with `.venv` | `.venv/bin/python trip.py` | `.venv/bin/python keep.py` |
| Windows PowerShell with `.venv` | `.\.venv\Scripts\python.exe trip.py` | `.\.venv\Scripts\python.exe keep.py` |

```python
from nominal_sets import Abs, Name

start = Name("start")
route = Abs(start, {"hops": [start, "park", start], "button": "start"})
print(route.instantiate("home"))
print(route.instantiate("school"))
print(start == Name("start"))
```

Expected output

```text
{'hops': ['home', 'park', 'home'], 'button': 'start'}
{'hops': ['school', 'park', 'school'], 'button': 'start'}
False
```

`Abs` binds both uses of `start` to one parameter. Each call to `instantiate` supplies a value and leaves the template ready for another trip. The button label stays the same because it is ordinary text. The final comparison gives `False` because each call to `Name` creates a fresh identity. See how to use two markers with the same label for [independent delivery addresses](https://github.com/bellissimogiorno/nominal-sets/blob/main/README.md#prepare-a-delivery-for-export).

## Keep a variable free

Read `Abs(x, Abs(y, x))` from the outside in. The outer `Abs` takes the first input, `x`. The inner `Abs` takes the second, `y`. The final `x` says to return the first input. What happens when that input is the very same `y` that the inner template binds?

Save this as `keep.py` next to `trip.py` and run the second command in your row above.

```python
from nominal_sets import Abs, Name, support

x, y, z = Name("x"), Name("y"), Name("z")
keep_first = Abs(x, Abs(y, x))
result = keep_first.instantiate(y)
print(result.instantiate("second") is y)
print(result == Abs(z, y))
print(support(result) == {y})
print(Abs(y, y).instantiate("second"))
```

Expected output

```text
True
True
True
second
```

The first check shows that we got the original `Name` object back. The next two explain why. For `Abs`, `==` allows a consistent change of bound name. We can call the remaining parameter `z`. The check with `support` confirms that `y` stays **free**, meaning it still refers outside the template. This is the lambda calculus step `(λx.λy.x) y → λz.y`.

Simply replacing `x` in the inner template `Abs(y, x)` with `y` would give `Abs(y, y)`. The inner parameter would take over that occurrence of `y`. This mistake is called **capture**. The last line shows its consequence. We get the second input back.

## Try the 20 interactive lessons

The wheel includes the demo and optional property tests. The lessons and guides come with the **source**. On PyPI, choose **Download files** for the version you want and download the source distribution (`.tar.gz`). Extract it, or use a [GitHub checkout](https://github.com/bellissimogiorno/nominal-sets).

Open a terminal in the extracted folder containing **both** `pyproject.toml` and `examples/`. These commands use the source in that folder. No installation is needed. On Windows, use `py -3` in place of `python3`.

```sh
python3 -m examples --list
python3 -m examples route --shell
```

If Python cannot find `examples` in that folder, run `python3 -I examples/__main__.py route --shell` (Windows PowerShell uses `py -3 -I examples/__main__.py route --shell`). This runs the source directly, even in isolated mode.

At `>>>` type `route.instantiate("work")`. Look for `['work', 'park', 'work']`. Type `exit()` before running another terminal command. For another lesson, replace `route` in the second command with its name.

1. **`aliases`** — [Who manages whom?](https://github.com/bellissimogiorno/nominal-sets/blob/main/docs/ALIASES.md) A SQL rewrite can swap the employee and manager columns yet return the same rows when two people manage each other. Which of sixteen rewrites preserves all four references?
2. **`loop`** — [Which 2 stops the loop?](https://github.com/bellissimogiorno/nominal-sets/blob/main/docs/LOOP.md) How can a rename make a loop double a value once more? Try it with Python alone. ONNX is optional.
3. **`functions`** — [Change a value remembered by a function](https://github.com/bellissimogiorno/nominal-sets/blob/main/docs/FUNCTIONS.md). With `closure(code, *captures)` you supply the captured values as leading arguments to `code`. Python functions can hide dependencies that the library cannot infer.

[Browse all twenty exercises](https://github.com/bellissimogiorno/nominal-sets/blob/main/examples/README.md#choose-a-script), including automata, communicating processes, System F, [dependent types and linear proofs](https://github.com/bellissimogiorno/nominal-sets/blob/main/docs/NO_LF.md), Idealised EUTxO and [six applications from *Slightly Infinite Sets*](https://github.com/bellissimogiorno/nominal-sets/blob/main/docs/SLIGHTLY_INFINITE.md). Compare [the route script](https://github.com/bellissimogiorno/nominal-sets/blob/main/examples/route.py) with [the implementation of Abs](https://github.com/bellissimogiorno/nominal-sets/blob/main/src/nominal_sets/_core.py).

## Explore the library

The [core tutorial](https://github.com/bellissimogiorno/nominal-sets/blob/main/docs/CORE.md) covers lists, tuples, string-keyed dictionaries and [plain frozen dataclasses](https://github.com/bellissimogiorno/nominal-sets/blob/main/docs/CORE.md#data-model-and-limits).

1. `Abs` binds one name. `Nom` keeps a group of names private. A [Python callback](https://github.com/bellissimogiorno/nominal-sets/blob/main/docs/FUNCTIONS.md#can-a-function-itself-fill-a-slot) can itself fill a slot.
2. For these data structures, `support` finds free names and `free_counts` counts their occurrences.
3. `alpha_eq` compares structures up to consistent renaming of bound names. `unify` also allows free names to change and looks for a single permutation that makes the structures alpha-equivalent.

For help, return to the demo folder. Run just the interpreter from your row of the table. At `>>>` type `from nominal_sets import Abs`, then `help(Abs.instantiate)`. If the help opens in a pager, press `q` to get back to `>>>`. Type `exit()` to return to the terminal.

## Optional property tests

Return to the folder where you ran the installed demo. Use that same interpreter for all four commands. If you created `.venv` above, replace `python` with `.venv/bin/python` or `.\.venv\Scripts\python.exe`. The test extra installs Hypothesis to generate inputs. If you are testing a specific wheel, use `python -m pip install "hypothesis>=6.100,<7"` for the first command to keep that wheel in place. The two test runs should each end with `OK`.

```sh
python -m pip install "nominal-sets[test]"
python -m nominal_sets.properties --list
python -m nominal_sets.properties functions.ClosureScopes -v
python -m nominal_sets.properties functions.FunctionArguments -v
```

For the mathematics of support and abstraction see Gabbay’s [*Foundations of nominal techniques*](https://doi.org/10.2178/bsl/1305810911) ([author’s PDF](https://gabbay.org.uk/papers/fountl.pdf)), §§2.4 and 3.

Nominal Sets was vibe-coded with OpenAI Codex following prompts by Murdoch J. Gabbay.
