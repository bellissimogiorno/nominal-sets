# Nominal Sets

Nominal Sets is a Python port of Murdoch J. Gabbay’s [Nominal Haskell](https://github.com/bellissimogiorno/nominal) package.

A travel app needs the same stop at both ends of a journey. The word `"start"` also appears on a button. **How do you change just the two stops?**

Use one marker, called a `Name`, in both places. The button keeps its ordinary text. Each marker has its own identity, so two people can independently build templates using the same label without accidentally connecting them. The same idea works for Python data, programs represented as trees and the values captured by a function.

[Browse all 20 case studies](docs/README.md) · [Choose an operation](#choose-an-operation) · [Installation](#install-for-your-own-code)

## Get started

Use Python 3.10 or later. Open a terminal in the folder shown below. If you installed the library in a virtual environment, use that environment’s Python for the demo. For example, in an activated environment run `python -m nominal_sets --demo`.

| What you have | macOS or Linux | Windows PowerShell |
|---|---|---|
| A [GitHub](https://github.com/bellissimogiorno/nominal-sets) checkout or extracted source ZIP, beside `pyproject.toml` | `python3 -m examples --shell` | `py -3 -m examples --shell` |
| A handover ZIP, beside `START-HERE.txt` after extraction | `python3 try_it.py --shell` | `py -3 try_it.py --shell` |
| A library installed with the indicated Python, from any folder | `python3 -m nominal_sets --demo` | `py -3 -m nominal_sets --demo` |

**Look for `['home', 'park', 'home']`.** With `--shell`, type `route.instantiate("work")` at `>>>`. Both ends change to `'work'` and the button still says `'start'`. Type `exit()` to leave Python.

**With `--demo`**, Python prints both results and exits. Run the same command without `--demo` for the version and a recipe to try yourself.

**No installation needed for the lessons.** To get the source, choose **Code → Download ZIP** on GitHub, extract it, and open a terminal beside `pyproject.toml`. The [runner](examples/__main__.py) starts with [the route](examples/route.py). The wheel contains the library and its optional property tests. The lesson files and guides come with the source.

| What would you like to do? | Where to begin |
|---|---|
| Understand why the button stays the same | [Build the route yourself](#a-round-trip-in-a-dictionary) |
| Use the package in a project | [Install it](#install-for-your-own-code), then [fill several fields in a data export](#prepare-a-delivery-for-export) |
| Understand names in functions | [Follow a real Python closure](docs/FUNCTIONS.md) or [inspect a function as data](#keep-the-first-input) |
| Explore another example | [Choose a case study](#run-a-case-study) or [reuse one lesson in your project](examples/README.md#reuse-a-lesson-in-your-own-project). |
| Test a rewrite | Solve [Which 2 stops the loop?](docs/LOOP.md) or [Who manages whom?](docs/ALIASES.md). [See the commands](#run-a-case-study). |
| Try the loop with real ONNX models | [Optional ONNX walkthrough](optional/onnx_loop/README.md) and [script](optional/onnx_loop/with_onnx.py). The library and all 20 lessons run without ONNX. |
| Run the tests without installing the library | Run `python3 tests/test_core.py` or `python3 tools/run_suite.py` for the whole checkout. On Windows use `py -3`. See [test options](CONTRIBUTING.md#run-a-test-file-directly). |
| Show us a difficult rename, substitution or merge | [Share a small example](CONTRIBUTING.md#report-a-problem) or [suggest a change](CONTRIBUTING.md#propose-a-change). |
| Check the assumptions and evidence | [Supported data and limits](docs/CORE.md#data-model-and-limits), [Haskell comparison](docs/COMPARISON.md), [published models](docs/STUDIES.md) and [reproducible tests](CONTRIBUTING.md#reproduce-a-result) |

## Try it in Python

The [installed help](src/nominal_sets/__main__.py) prints a recipe using the [public interface](src/nominal_sets/__init__.py). The [binding code](src/nominal_sets/_core.py) defines `Name` and `Abs`.

From source, run `python -m examples route --shell` and wait for `>>>`. With an installed copy, start the same Python you used to install it. Each recipe starts with its imports.

In the transcripts, type what follows `>>>` or `...`. Leave out the prompts, keep the indentation after `...` and press Enter on a line showing just `...`. Lines without a prompt show answers. [Troubleshoot your setup](examples/README.md#if-a-command-fails) if you get stuck.

### A round trip in a dictionary

In the lesson shell, `route` is already built. Here we build a separate `journey` so you can try both versions. Create **one** marker and put it in the list twice. `Abs` turns the dictionary into a template for that marker. `instantiate` supplies a value. You can use the template again with a different value.

```pycon
>>> from nominal_sets import Abs, Name, support
>>> first = Name("start")
>>> journey = Abs(first, {"hops": [first, "park", first], "button": "start"})
>>> journey.instantiate("home")
{'hops': ['home', 'park', 'home'], 'button': 'start'}
>>> journey.instantiate("school")
{'hops': ['school', 'park', 'school'], 'button': 'start'}

```

The text on the button is a string. The stops use a `Name` object. What if we make a second marker with the same spelling?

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

`first` is **bound** by this template. Only the first position belongs to it. `second` is **free**, meaning the template leaves it for someone else to supply. `support` tells you which names are free.

**If nothing changed**, check that you reused the same marker. **If editing one inserted object changes another**, remember that both slots receive the same object. See [using mutable values](docs/CORE.md#names-in-python-data).

### Prepare a delivery for export

A warehouse and a customer both give you fields called “address”. The warehouse address must also be the return address. Give each party a separate marker, fill in the details as they arrive and check what is still missing.

**Using a handover ZIP?** Stay beside `START-HERE.txt` and run `python3 actions.py install` (or `py -3 actions.py install` in Windows PowerShell). Follow the instructions for your system. Save the code below as `../delivery.py`, beside `nominal-env`. Use the run command from that menu.

**Working in a source checkout?** [Install the library](#install-for-your-own-code), then save the complete program below as `delivery.py` next to your `.venv` folder.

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

The first check confirms that only the customer address is outstanding. Try leaving the second replacement dictionary empty. The program should stop before export. This example uses only strings and a dictionary once complete. Empty support alone cannot guarantee that an arbitrary Python value can be encoded as JSON.

For a fixed pair of fields, writing a plain Python function can be simpler. Markers become useful when several components assemble nested data independently and the code supplying a value need not know where, or how often, it appears.

## Install for your own code

The library has no third-party runtime dependencies. Choose the instructions that match what you have. Run terminal commands after leaving the Python prompt with `exit()`.

* **Handover ZIP**. For an offline installation, run `python3 actions.py install` beside `START-HERE.txt`. This explains how to use the bundled wheel. To edit the library itself, copy `repository/` outside the extracted handover and follow the source instructions in the copy.
* **Source checkout or unpacked source archive**. Follow the [virtual environment commands](examples/README.md#install-for-your-own-programs) or run `python -m pip install .` in an existing environment in the folder containing `pyproject.toml`.
* **Downloaded wheel**. In its folder, run `python -m pip install --no-index ./nominal_sets-0.40.14-py3-none-any.whl`.
* **From PyPI**. For a published version, use `python -m pip install nominal-sets`. To work with the code in this checkout, install from source as above.

Run `python -m nominal_sets --version` with that same interpreter. If you see an older version after a successful installation, try `python -I -m nominal_sets --version` in your virtual environment. This ignores `PYTHONPATH`, the current directory and user site packages. To see which file an ordinary program imports, run `python -c "import nominal_sets; print(nominal_sets.__file__)"`. The distribution uses a hyphen and the import uses an underscore. Use `python3`, `py -3` or the path to your environment’s Python in place of `python` as appropriate.

## Keep the first input

To follow the [guided experiment](examples/README.md#untyped_lambda), run `python -m examples untyped_lambda --shell` in your terminal. The steps below build their own example. Use the lesson prompt from the source folder or start a fresh Python session with the library installed. Restart the lesson before using its original objects again.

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

Read `lam(x, body)` as “take an input called x and evaluate the body”. On paper we write `λx.` for Python’s `lambda x:`, so the whole function is `λx.λy.x`. To see how `lam` works, look at the inner function. `Abs` marks `y` as its local parameter and `Lam` makes this binding a function in our little language.

```pycon
>>> lam(y, Var(x)) == Lam(Abs(y, Var(x)))
True

```

### What if an input has the same name as a parameter?

Supply the variable `y` as the first input. We deliberately reuse the name of the second parameter. `App` builds a call and `whnf` evaluates just far enough to expose the waiting function.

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

| Try this from the source folder | macOS or Linux | Windows PowerShell |
|---|---|---|
| Watch the route example | `python3 -m examples` | `py -3 -m examples` |
| [Which 2 stops the loop?](docs/LOOP.md) | `python3 -m examples loop --shell` | `py -3 -m examples loop --shell` |
| [Who manages whom?](docs/ALIASES.md) | `python3 -m examples aliases --shell` | `py -3 -m examples aliases --shell` |
| Choose by name or number | `python3 -m examples --list` | `py -3 -m examples --list` |

**Can a rename exchange an employee and their manager?** Run `python -m examples aliases --shell`. Swap two aliases in a SQL query and try all sixteen ways to reconnect its four reads. With one self-manager, all sixteen return identical rows. [See which references survived](docs/ALIASES.md) and try the assertion on a query of your own.

**Every lesson is interactive.** In the folder containing `pyproject.toml`, run `python -m examples automata --shell`. The program checks whether the last ID in a three-event log repeats an earlier one. At `>>>`, try `machine.accepts([a, b, b])`. Expect `True`. Now replace the last `b` with `Name("b")`. Why does the answer change? [Check your prediction](examples/README.md#automata). Type `exit()` to leave Python.

For another example, [browse the guides by topic](docs/README.md) or pick a [short exercise](examples/README.md#choose-a-script). Replace `automata` with the lesson name. Leave off `--shell` to watch the example, or run `python -m examples --all` to see all twenty. The module command always reads the local source. Running `python examples/route.py --shell` also works. Use `--help` on any script for its options.

Each script prints the path to its guide. To trace a result back to its source, follow the links in the short exercise. For example, the [listener experiment](examples/README.md#pi_fm) leads to the [transition rules](src/nominal_sets/pi_fm.py) and [Gabbay’s chapter](https://doi.org/10.1007/978-94-017-0253-9_10). If the library is installed, try `from nominal_sets import pi_fm` and then `help(pi_fm)`.

For the mathematics behind `support` and `Abs`, start with §§2.4 and 3 of Gabbay’s [*Foundations of nominal techniques*](https://doi.org/10.2178/bsl/1305810911) ([author’s PDF](https://gabbay.org.uk/papers/fountl.pdf)). The [reference inventory](docs/EXTERNAL_LINKS.md) lists the sources and explains how to read the latest link checks on GitHub. The [literature survey](docs/STUDIES.md) covers machines, communicating processes and queries over names. The [Haskell comparison](docs/COMPARISON.md) maps the original interfaces to Python. For help at the prompt, try `from nominal_sets import system_f as f` followed by `help(f.reductions)`.

## Test the package

**Test this checkout.** Run `python tools/run_suite.py` from the source directory. No installation is needed. The runner skips the optional property tests if Hypothesis is missing.

**Test an installation.** In the matching source directory run `python -m unittest discover -v` with the interpreter that has the package installed. To include the property tests, use the commands below in a virtual environment. If you followed the [installation guide](examples/README.md#install-for-your-own-programs), replace `python` with `.venv/bin/python` or `.\.venv\Scripts\python.exe` on Windows.

```sh
python -m pip install ".[test]"
python -m unittest discover -v
python -m nominal_sets.properties --list
python -m nominal_sets.properties operations.DeepBindings -v
python -m nominal_sets.properties functions.ClosureScopes -v
python -m nominal_sets.properties functions.FunctionArguments -v
```

The last two commands check what a lambda remembers when you bind a name inside it or supply the lambda itself as an argument. Try [the shadowing example](docs/FUNCTIONS.md#what-does-a-binder-protect) and see [how to test a closure](docs/PROPERTIES.md#testing-a-python-closure). The [property guide](docs/PROPERTIES.md) also covers running from a wheel and selecting a group or a QuickCheck name. The [depth guide](docs/DEPTH.md) explains the recursion tests and remaining limits.

The [VERSION](VERSION) file supplies the package version. See the [change log](CHANGELOG.md) and [contributor guide](CONTRIBUTING.md) for the release history and the build and test procedure.

## Licence and acknowledgements

Nominal Sets was vibe-coded with OpenAI Codex following prompts by Murdoch J. Gabbay.

Nominal Sets is distributed under the [BSD 3-Clause License](LICENSE). The Python implementation adapts the Haskell interface, examples and QuickCheck properties. The [No study](docs/NO_LF.md) adapts examples and scope tests from [Edward Kmett’s Rust implementation](https://github.com/ekmett/no). [NOTICE](NOTICE) includes both original notices. The [literature survey](docs/STUDIES.md) identifies the sources for the additional case studies.
