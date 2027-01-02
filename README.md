# Nominal Sets for Python

Nominal Sets is a library for working with **names, binding, substitution and scope**. This Python port of Murdoch J. Gabbay’s [Nominal Haskell](https://github.com/bellissimogiorno/nominal) package extends nominal techniques to Python data structures, syntax trees and [functions with explicit captures](docs/FUNCTIONS.md).

A travel app needs the same stop at both ends of a journey. The word `"start"` also appears on a button. **How do you change just the two stops?**

Mark both stops with the same `Name`. Bind that marker with `Abs` to make a reusable template. [Open the route lesson](#get-started) to try this one line at a time without installing anything. With [the library installed](#install-for-your-own-code), save it as `trip.py` in your project folder and run it with the same interpreter you used for the demo. [See the commands](#run-the-first-program).

```python
from nominal_sets import Abs, Name

first = Name("start")
journey = Abs(first, {"hops": [first, "park", first], "button": "start"})
print(journey.instantiate("home"))
print(journey.instantiate("work"))
```

Expected output

```text
{'hops': ['home', 'park', 'home'], 'button': 'start'}
{'hops': ['work', 'park', 'work'], 'button': 'start'}
```

The button keeps its label because `"start"` is ordinary text. Every call to `Name("start")` creates a fresh identity. Two people can build templates independently and use the same label without connecting their templates.

[Install for your own code](#install-for-your-own-code) · [Browse all 20 case studies](docs/README.md) · [Choose an operation](#choose-an-operation)

## Get started

Use Python 3.10 or later. The library has no third-party runtime dependencies. If you have no files yet, [install from PyPI](#install-for-your-own-code) or [download the source](#get-the-lesson-files).

**Choose one row** and run the command in a terminal. If you see the Python prompt `>>>`, type `exit()` first.

| What you have | Where to run it | macOS or Linux | Windows PowerShell |
|---|---|---|---|
| Source checkout or extracted source archive | Beside `pyproject.toml` and `examples/` | `python3 -m examples route --shell` | `py -3 -m examples route --shell` |
| Extracted handover ZIP | Beside `START-HERE.txt` | `python3 try_it.py route --shell` | `py -3 try_it.py route --shell` |
| Installed library | In your activated environment | `python -m nominal_sets --demo` | `python -m nominal_sets --demo` |

**With `--shell`**, the lesson builds a template called `route` and pauses at `>>>`. Type `route.instantiate("work")` and press Enter. Look for `['work', 'park', 'work']` and `'button': 'start'`. Stay at this prompt to [try the next experiment](#a-round-trip-in-a-dictionary). Type `exit()` before running another terminal command.

**With `--demo`**, Python prints both journeys and exits. To build your own template, start the same interpreter by itself and enter the program above. The demo leaves no variables behind.

Throughout this guide, `python` means the interpreter you chose. For a system interpreter that might be `python3` or `py -3`. For a virtual environment, activate it and use `python` or use its [explicit path](#install-for-your-own-code).

### Get the lesson files

Choose **Code → Download ZIP** on [GitHub](https://github.com/bellissimogiorno/nominal-sets) or the source distribution (`.tar.gz`) under **Download files** on PyPI. Extract it and use the first row. The [runner](examples/__main__.py) starts with [the route](examples/route.py). All 20 lessons run without installation. The wheel contains the library, demo and optional property tests. It omits the `examples` package.

## Where next?

| What would you like to do? | Where to begin |
|---|---|
| Understand why the button stays the same | [Build the route yourself](#a-round-trip-in-a-dictionary) |
| Use the package in a project | [Install it](#install-for-your-own-code), then [fill several fields in a data export](#prepare-a-delivery-for-export) |
| Understand names in functions | [Follow a real Python closure](docs/FUNCTIONS.md) or [inspect a function as data](#keep-the-first-input) |
| Explore another example | [Choose a case study](#run-a-case-study) or [import a lesson in your project](examples/README.md#reuse-a-lesson-in-your-own-project). |
| Test a rewrite | Solve [Which 2 stops the loop?](docs/LOOP.md) or [Who manages whom?](docs/ALIASES.md). [See the commands](#run-a-case-study). |
| Try the loop with real ONNX models | [Optional ONNX walkthrough](optional/onnx_loop/README.md) and [script](optional/onnx_loop/with_onnx.py). The library and all 20 lessons run without ONNX. |
| Run the tests without installing the library | Beside `pyproject.toml`, run `python3 tests/test_core.py` for the core or `python3 tools/run_suite.py` for the whole checkout. On Windows use `py -3`. See [test options](CONTRIBUTING.md#run-a-test-file-directly). |
| Show us a difficult rename, substitution or merge | [Share a small example](CONTRIBUTING.md#report-a-problem) or [suggest a change](CONTRIBUTING.md#propose-a-change). |
| Check the assumptions and evidence | [Supported data and limits](docs/CORE.md#data-model-and-limits), [Haskell comparison](docs/COMPARISON.md), [published models](docs/STUDIES.md) and [reproducible tests](CONTRIBUTING.md#reproduce-a-result) |

## Try it in Python

With the library installed, run `python -m nominal_sets --help` in a terminal. The [help command](src/nominal_sets/__main__.py) prints a recipe using the [public interface](src/nominal_sets/__init__.py). The [binding code](src/nominal_sets/_core.py) defines `Name` and `Abs`.

For the following experiments, open the [route lesson shell](#get-started) or start your installed Python interpreter. In a handover, use `python3 try_it.py route --shell` beside `START-HERE.txt`. On Windows use `py -3` in place of `python3`.

Read each transcript in order. The later blocks reuse earlier definitions. Enter only the text after `>>>` or `...`, one line at a time. Keep the indentation after `...` and press Enter on a line showing just `...`. Lines without prompts are the answers. [Troubleshoot your setup](examples/README.md#if-a-command-fails) if you get stuck.

### A round trip in a dictionary

Use the Python prompt [as described above](#try-it-in-python). The route lesson already has a template called `route`. We will build a separate `journey` so that you can keep experimenting with both.

Create **one** marker and put it in the list twice. `Abs` is short for *abstraction*. It binds the marker to its uses in the dictionary. Each call to `instantiate` fills both positions. Try `"school"` for the second trip.

```pycon
>>> from nominal_sets import Abs, Name, support
>>> first = Name("start")
>>> journey = Abs(first, {"hops": [first, "park", first], "button": "start"})
>>> journey.instantiate("home")
{'hops': ['home', 'park', 'home'], 'button': 'start'}
>>> journey.instantiate("school")
{'hops': ['school', 'park', 'school'], 'button': 'start'}

```

Keep the same Python session open. What if we make a second marker with the same spelling?

```pycon
>>> second = Name("start")
>>> first == second
False
>>> trip = Abs(first, [first, second, "start"])
>>> trip.instantiate("home") == ["home", second, "start"]
True
>>> support(trip) == {second}
True

```

In `trip`, only the first position is **bound** by `Abs`. The second marker is **free**, meaning this template leaves it for someone else to supply. `support(trip)` returns the set of free names. The final string is ordinary text. Type `exit()` to return to the terminal.

**If nothing changed**, check that you reused the same marker. **If editing one inserted object changes another**, remember that both ends of `journey` receive the same object. See [using mutable values](docs/CORE.md#names-in-python-data).

### Prepare a delivery for export

A warehouse and a customer both give you fields called “address”. The warehouse address must also be the return address. Give each party a separate marker, fill in the details as they arrive and check what is still missing.

If you see `>>>`, type `exit()` first. Choose the instructions for your setup.

**Already installed from PyPI or a wheel?** Save just the program below as `delivery.py` in your working folder. Run it with the same Python that ran the demo.

**Using a handover ZIP?** Stay beside `START-HERE.txt` and run `python3 actions.py install` (or `py -3 actions.py install` in Windows PowerShell). Follow the instructions for your system. Save the code below as `../delivery.py`, beside `nominal-env`. Use the run command from that menu.

**Working in a source checkout?** [Create an environment and install from source](examples/README.md#install-for-your-own-programs), then save the complete program below as `delivery.py` next to your `.venv` folder.

```python
import json
from nominal_sets import Name, substitute_many, support

warehouse = Name("address")
customer = Name("address")
order = {"from": warehouse, "to": customer, "returns": warehouse}
draft = substitute_many(order, {warehouse: "York"})
print(support(draft) == {customer})
ready = substitute_many(draft, {customer: "Leeds"})
if support(ready):
    raise ValueError("A delivery address is missing")
print(json.dumps(ready))
```

If you followed the handover menu, skip to the expected output. Otherwise run one command in the terminal in the folder containing `delivery.py`.

| Your environment | Command |
|---|---|
| macOS or Linux with `.venv` | `.venv/bin/python delivery.py` |
| Windows PowerShell with `.venv` | `.\.venv\Scripts\python.exe delivery.py` |
| Already using your chosen Python | `python delivery.py` |

Expected output

```text
True
{"from": "York", "to": "Leeds", "returns": "York"}
```

The first check confirms that only the customer address is outstanding. Try replacing `{customer: "Leeds"}` with `{}` and running the program again. The program should stop before export. This example uses only strings and a dictionary once complete. Empty support alone cannot guarantee that an arbitrary Python value can be encoded as JSON.

For a fixed pair of fields, writing a plain Python function can be simpler. Markers become useful when several components assemble nested data independently and the code supplying a value need not know where, or how often, it appears.

## Install for your own code

Want to try a lesson without installing anything? [Start here](#get-started). To import `nominal_sets` in a program of your own, use one of the following routes. The distribution name uses a hyphen and the Python import uses an underscore.

**Handover ZIP.** Beside `START-HERE.txt` run `python3 actions.py install` (or `py -3 actions.py install` in Windows PowerShell). Follow that guide for an offline installation using the bundled wheel. Save your own files outside the handover.

**PyPI in an existing environment.** With the environment activated, run `python -m pip install nominal-sets` and `python -m nominal_sets --demo`. An existing installation can satisfy this request. Check it with `python -m nominal_sets --version`. To update that environment to the latest compatible release, use `python -m pip install --upgrade nominal-sets`. To request this checkout’s exact version from PyPI once published, use `python -m pip install "nominal-sets==0.40.18"` in a fresh environment.

**PyPI in a new environment.** Open a terminal in a new, empty project folder. Choose the block for your system. These commands create and use a virtual environment called `.venv`. They need Python with `venv` and `pip`.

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

The commands above leave your terminal’s default interpreter unchanged. In this project folder, use `.venv/bin/python` or `.\.venv\Scripts\python.exe` in place of `python`, including when you run [the delivery program](#prepare-a-delivery-for-export).

**Downloaded wheel.** To install the wheel for this checkout into your chosen environment, run `python -m pip install --no-index ./nominal_sets-0.40.18-py3-none-any.whl` in the folder containing the wheel. If you downloaded another release, use its actual filename.

**Source checkout or unpacked source archive.** To install that exact source, follow the [virtual environment commands](examples/README.md#install-for-your-own-programs) or run `python -m pip install .` beside `pyproject.toml` in an existing environment. Keep the final dot. The build may download tools. For a handover, copy `repository/` elsewhere before installing from source.

**Which copy did I install?** Use `python -m nominal_sets --version` and `python -c "import nominal_sets; print(nominal_sets.__file__)"` with the same interpreter. A checkout can be ahead of PyPI. If another folder shadows the installed package, try `python -I -m nominal_sets --version` in your virtual environment. This ignores `PYTHONPATH`, the current folder and user site packages. With `-I`, use the source runner by path. Beside `pyproject.toml`, run `python -I examples/__main__.py route --shell`. This also works if `python -m examples` cannot find the folder. [Troubleshoot a command](examples/README.md#if-a-command-fails).

### Run the first program

Save [the first program](#nominal-sets-for-python) as `trip.py`. Choose **one** row and run the command in a terminal. If you see `>>>`, type `exit()` first. You should see separate journeys for home and work.

| Setup | Where to save the file | Command |
|---|---|---|
| Activated environment | Current project folder | `python trip.py` |
| macOS or Linux with `.venv` | Beside `.venv` | `.venv/bin/python trip.py` |
| Windows PowerShell with `.venv` | Beside `.venv` | `.\.venv\Scripts\python.exe trip.py` |
| Handover on macOS or Linux | Beside `nominal-env`, outside the ZIP folder | `../nominal-env/bin/python -I ../trip.py` |
| Handover in Windows PowerShell | Beside `nominal-env`, outside the ZIP folder | `../nominal-env/Scripts/python.exe -I ../trip.py` |

For the handover rows, follow `python3 actions.py install` first (`py -3 actions.py install` on Windows) and run the command beside `START-HERE.txt`. For the other rows, run it beside `trip.py`. Avoid naming a file `nominal_sets.py` in your project. Python can mistake it for the library.

## Keep the first input

Start a fresh Python session with the library installed. Alternatively, open the [guided experiment](examples/README.md#untyped_lambda) with `python -m examples untyped_lambda --shell` in the source folder, or `python3 try_it.py untyped_lambda --shell` beside `START-HERE.txt`. The steps below build their own example. Follow them in order at `>>>`. They reuse some of the lesson’s variable names, so restart the lesson before returning to its original exercise.

Imagine keeping a delivery address even when someone supplies a second address. In ordinary Python you could write a function that remembers the first argument.

```pycon
>>> def pick(first):
...     def accept(second):
...         return first
...     return accept
...
>>> waiting = pick("y")
>>> waiting("z")
'y'

```

A `lambda` is a short way to write a function that returns a single expression. Here is the same program using two lambdas. `pick("y")` returns a function that remembers `"y"`. Call it with `"z"` and you get the first input back.

```pycon
>>> pick = lambda x: lambda y: x
>>> pick("y")("z")
'y'

```

Now build that function as data. This lets us study what happens to each variable. `Name("x")` creates a new identity and `Var(x)` marks a use of it in an expression. Reuse the same `x` to refer to that variable again.

```pycon
>>> from nominal_sets import Abs, Name, alpha_eq, support
>>> from nominal_sets.untyped_lambda import App, Lam, Var, lam, whnf
>>> x, y, z = Name("x"), Name("y"), Name("z")
>>> keep_first = lam(x, lam(y, Var(x)))

```

Read `lam(x, body)` as “a function with parameter x and this body”. Building the function leaves its body unevaluated. On paper we write `λx.` for Python’s `lambda x:`, so the whole function is `λx.λy.x`. To see how `lam` works, look at the inner function. `Abs` marks `y` as its local parameter and `Lam` makes this binding a function in our little language.

```pycon
>>> lam(y, Var(x)) == Lam(Abs(y, Var(x)))
True

```

### What if an input has the same name as a parameter?

Continue with `keep_first`, `x`, `y` and `z` from [the previous steps](#keep-the-first-input). Supply `Var(y)` as the first input. We deliberately reuse the very same `Name` object that the inner function binds. `App` builds a call and `whnf` evaluates just far enough to expose the waiting function.

```pycon
>>> result = whnf(App(keep_first, Var(y)))
>>> alpha_eq(result, lam(z, Var(y)))
True
>>> support(result) == {y}
True

```

That step is `(λx.λy.x) y → λz.y`. We can call the local parameter `z` without changing what the function does. This agreement up to renaming local parameters is **alpha-equivalence**, checked by `alpha_eq`. The supplied `y` still refers to a name outside the function. We call it **free**. Here `support` gives exactly the free names.

Now supply `z` as the second input. Compare the real answer with what would happen if we replaced the letter `x` in `λy.x` with `y` by hand.

```pycon
>>> whnf(App(result, Var(z))) == Var(y)
True
>>> captured = lam(y, Var(y))
>>> whnf(App(captured, Var(z))) == Var(z)
True

```

The real function returns the first input, `y`. In `λy.y`, the local parameter has taken over the occurrence of `y`, so the function returns its **second** input, `z`. This mistake is called **capture**.

## Choose an operation

On [supported data](docs/CORE.md#data-model-and-limits), `support` finds the free names. **Substitution** replaces free occurrences of a name with a value. A **permutation** can, for example, exchange two names of the same sort throughout a structure. The examples above use the default sort.

For Python functions, [supply the captured values explicitly](docs/FUNCTIONS.md#instantiate-with-a-number-or-a-tree) with `closure(code, *captures)`. These become the leading arguments of `code`. Wrapping an existing function with `closure(fn)` declares that it has no hidden name dependencies. It does not discover them.

To compare syntax trees, ask which names may change. **Alpha-equivalence** (`alpha_eq`) allows bound names to change while preserving which declaration each use refers to. **Unification** (`unify`) also allows free names to change. It looks for a single permutation that makes the two trees alpha-equivalent.

| What you want to do | Where to start |
|---|---|
| Fill one slot with a Python callback and another with a number | [Keep the callback’s own names free](docs/FUNCTIONS.md#can-a-function-itself-fill-a-slot) |
| Bind a parameter and later supply its value | [`Abs` and substitution](docs/CORE.md#names-in-python-data) |
| Keep several identities private while transforming data | [`Nom` and scopes](docs/CORE.md#working-with-scopes) |
| Substitute a whole expression for a variable node | [Define your syntax](docs/CORE.md#bring-your-own-syntax) |
| Open a run of nested binders together | [Open several layers at once](docs/CORE.md#open-several-layers-at-once) |
| Rename a large value once after a series of swaps | [Batch renamings](docs/CORE.md#batch-renamings) |
| Find which names are free or match two trees up to renaming | [Support, equality and unification](docs/CORE.md#equality-permutations-and-unification) |
| Check that a rename kept every use connected to the right definition | [Compare the two binding structures](docs/LOOP.md#compare-the-bindings) |
| Exchange ordered binders with de Bruijn syntax | [Context changes and substitution](docs/NO_LF.md#change-the-context) |
| Store one rule for all renamings of an input | [Orbit tables](docs/CORE.md#rules-that-work-for-any-fresh-names) |
| Substitute under thousands of binders | [Deeply nested data](docs/CORE.md#deeply-nested-data) |
| Check which objects can be traversed | [Data model and limits](docs/CORE.md#data-model-and-limits) |

## Run a case study

The source includes **20 interactive case studies**. Explore [Python closures](docs/FUNCTIONS.md), [lambda calculus](#keep-the-first-input), [automata](docs/AUTOMATA.md), [SQL aliases](docs/ALIASES.md) and [communicating processes](docs/PI.md). The guides explain the underlying nominal techniques and show how to [define your own syntax](docs/CORE.md#bring-your-own-syntax).

If you see `>>>`, type `exit()` first. Run these commands beside `pyproject.toml` and `examples/` in the [unpacked source](#get-started). **Have the handover?** Beside `START-HERE.txt` replace `python3 -m examples` with `python3 try_it.py`, or `py -3 -m examples` with `py -3 try_it.py` on Windows.

| Try this from the source folder | macOS or Linux | Windows PowerShell |
|---|---|---|
| Watch the route example | `python3 -m examples` | `py -3 -m examples` |
| [Which 2 stops the loop?](docs/LOOP.md) | `python3 -m examples loop --shell` | `py -3 -m examples loop --shell` |
| [Who manages whom?](docs/ALIASES.md) | `python3 -m examples aliases --shell` | `py -3 -m examples aliases --shell` |
| Choose by name or number | `python3 -m examples --list` | `py -3 -m examples --list` |

**Can a rename exchange an employee and their manager?** Run the `aliases` lesson above. The demo swaps two aliases in a SQL query and tries all sixteen ways to reconnect its four reads. With SQLite, a table containing only one self-manager gives identical rows for all sixteen. At `>>>` type `survivors()`. Only `['baba']` preserves all four references. [See why](docs/ALIASES.md) and try the assertion on a query of your own. Type `exit()` before starting another lesson.

**Every lesson is interactive.** In the folder containing `pyproject.toml`, run `python -m examples automata --shell`. The program checks whether the last ID in a three-event log repeats an earlier one. At `>>>`, try `machine.accepts([a, b, b])`. Expect `True`. Now replace the last `b` with `Name("b")`. Why does the answer change? [Check your prediction](examples/README.md#automata). Type `exit()` to leave Python.

For another example, [browse the guides by topic](docs/README.md) or pick a [short exercise](examples/README.md#choose-a-script). Replace `automata` with the lesson name. Leave off `--shell` to watch the example, or run `python -m examples --all` to see all twenty. The catalogue command `python -m examples` uses the local source. Running `python examples/route.py --shell` can instead use [a matching installation](examples/README.md#which-library-will-my-script-use). Use `--help` on any script for its options.

Each script prints the path to its guide. To trace a result back to its source, follow the links in the short exercise. For example, the [listener experiment](examples/README.md#pi_fm) leads to the [transition rules](src/nominal_sets/pi_fm.py) and [Gabbay’s chapter](https://doi.org/10.1007/978-94-017-0253-9_10). If the library is installed, try `from nominal_sets import pi_fm` and then `help(pi_fm)`.

For the mathematics behind `support` and `Abs`, start with §§2.4 and 3 of Gabbay’s [*Foundations of nominal techniques*](https://doi.org/10.2178/bsl/1305810911) ([author’s PDF](https://gabbay.org.uk/papers/fountl.pdf)). The [reference inventory](docs/EXTERNAL_LINKS.md) lists the sources and explains how to read the latest link checks on GitHub. The [literature survey](docs/STUDIES.md) covers machines, communicating processes and queries over names. The [Haskell comparison](docs/COMPARISON.md) maps the original interfaces to Python. For help at the prompt, try `from nominal_sets import system_f as f` followed by `help(f.reductions)`.

## Test the package

**Test this checkout.** In a handover, use `python3 verify.py --offline` beside `START-HERE.txt` or work in a separate copy of `repository/`. For a source checkout, run `python tools/run_suite.py` beside `pyproject.toml`. You can run the examples and tests without installing the library. The runner skips the optional property tests if Hypothesis is missing.

**Test an installation.** Use the interpreter that ran the installed demo. In the source folder for the **same version**, run `python -m unittest discover -v`. If you change directories, use the full path to your environment’s Python. Keep the wheel in place. Installing the checkout here can replace it, even if the version numbers match.

**Try the optional property tests with the installed library.** From your own project folder, use the same virtual environment for all five commands. The optional property-based tests use Hypothesis to generate inputs. Installing it separately keeps your copy of Nominal Sets in place. These tests come with the wheel and work without the source folder.

```sh
python -m pip install "hypothesis>=6.100,<7"
python -m nominal_sets.properties --list
python -m nominal_sets.properties operations.DeepBindings -v
python -m nominal_sets.properties functions.ClosureScopes -v
python -m nominal_sets.properties functions.FunctionArguments -v
```

With Hypothesis installed, repeat `python -m unittest discover -v` in the matching source folder to include the properties in the full suite. The last two commands in the block check what a lambda remembers when you bind a name inside it or supply the lambda itself as an argument. Try [the shadowing example](docs/FUNCTIONS.md#what-does-a-binder-protect) and see [how to test a closure](docs/PROPERTIES.md#testing-a-python-closure). The [property guide](docs/PROPERTIES.md) also covers running from a wheel and selecting a group or a QuickCheck name. The [depth guide](docs/DEPTH.md) explains the recursion tests and remaining limits.

The [VERSION](VERSION) file supplies the package version. See the [change log](CHANGELOG.md) and [contributor guide](CONTRIBUTING.md) for the release history and the build and test procedure.

## Licence and acknowledgements

Nominal Sets was vibe-coded with OpenAI Codex following prompts by Murdoch J. Gabbay.

Nominal Sets is distributed under the [BSD 3-Clause License](LICENSE). The Python implementation adapts the Haskell interface, examples and QuickCheck properties. The [No study](docs/NO_LF.md) adapts examples and scope tests from [Edward Kmett’s Rust implementation](https://github.com/ekmett/no). [NOTICE](NOTICE) includes both original notices. The [literature survey](docs/STUDIES.md) identifies the sources for the additional case studies.
