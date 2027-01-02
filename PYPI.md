# Nominal Sets

Nominal Sets is a Python port of Murdoch J. Gabbay’s [Nominal Haskell](https://github.com/bellissimogiorno/nominal) package.

Two variables spelled `x` can refer to different things. Nominal Sets gives each one its own identity. Use it to bind parameters and substitute values in ordinary lists, tuples, string-keyed dictionaries and frozen dataclasses. Python closures can participate too, with explicit captures.

Nominal Sets was vibe-coded with OpenAI Codex following prompts by Murdoch J. Gabbay.

## Install

Use Python 3.10 or newer. The library has no third-party runtime dependencies.

```sh
python -m pip install nominal-sets
python -m nominal_sets --demo
```

The demo prints two journeys. Both stops change from `home` to `work`. The button keeps its label, `start`.

Use the same Python for installation and for the examples. The distribution name has a hyphen. The Python import has an underscore. If your Python command is `python3` or `py -3`, use it in place of `python` throughout.

Check your version with `python -m nominal_sets --version` or run `python -m nominal_sets` for help. The demo runs with the installed library alone. The 20 interactive lessons come with the source archive or repository.

Start the same interpreter by typing `python`. At its `>>>` prompt type the code after each prompt below. The other lines show the answers. Type `exit()` when you want the terminal again.

## Fill in a template

Build a route that starts and ends at the same place. `Name` marks a place to fill in. `Abs` binds that name throughout the route. Supply an argument with `instantiate`.

```pycon
>>> from nominal_sets import Abs, Name, support
>>> start = Name("start")
>>> route = Abs(start, {"hops": [start, "park", start], "button": "start"})
>>> route.instantiate("home")
{'hops': ['home', 'park', 'home'], 'button': 'start'}
>>> start == Name("start")
False

```

Each call to `Name` creates a fresh identity. Reuse `start` wherever you mean the same parameter. Try changing `"home"` to `"school"` in the call. Both ends of the route change. The button label stays the same because `"start"` is plain text. For two independent addresses with the same label, try [the delivery example](https://github.com/bellissimogiorno/nominal-sets/blob/main/README.md#prepare-a-delivery-for-export).

## Keep a variable free

A two-parameter template takes inputs in turn and always returns the first. What if we give it `y` first, when the inner parameter is also `y`?

```pycon
>>> from nominal_sets import Abs, Name, support
>>> x, y, z = Name("x"), Name("y"), Name("z")
>>> keep_first = Abs(x, Abs(y, x))
>>> result = keep_first.instantiate(y)
>>> result.instantiate("second") is y
True
>>> result == Abs(z, y)
True
>>> support(result) == {y}
True

```

The second parameter can safely be called `z`. The original `y` stays **free**, so the result still depends on that outside name. In lambda calculus this step is written `(λx.λy.x) y → λz.y`.

## Explore the package

* `Abs` binds a single name. A Python callback can fill one parameter while a later call to `instantiate` fills another. `Nom` keeps a group of names private.
* `support` finds free names and `free_counts` counts their occurrences. Use `closure` to make the captures of a function explicit before substituting into them.
* `alpha_eq` checks equality up to bound renaming. `unify` searches for a consistent renaming of free names.
* [Which 2 stops the loop?](https://github.com/bellissimogiorno/nominal-sets/blob/main/docs/LOOP.md) A function used to return 2 whatever you gave it. How can a change of variable names make a loop double once more? Run `python -m examples loop --shell` in the unpacked source folder to catch the mistake, then repair it. ONNX is optional.
* [Who manages whom?](https://github.com/bellissimogiorno/nominal-sets/blob/main/docs/ALIASES.md) On a two-person test table, a SQL rewrite can swap the output values and still give the expected rows. Try all sixteen ways of reconnecting four references with `python -m examples aliases --shell` in the unpacked source folder.
* The source distribution includes twenty runnable scripts and step-by-step guides for System F, [No’s dependent types and linear proofs](https://github.com/bellissimogiorno/nominal-sets/blob/main/docs/NO_LF.md), Idealised EUTxO, [six applications from *Slightly Infinite Sets*](https://github.com/bellissimogiorno/nominal-sets/blob/main/docs/SLIGHTLY_INFINITE.md), nominal automata, the π-calculus, logic and more. From the unpacked source folder, `python -m examples --list` shows the choices. Try `python -m examples functions --shell` to change the value a Python closure remembers. Each lesson leaves its objects ready for you in Python when you add `--shell`. See the [examples guide](https://github.com/bellissimogiorno/nominal-sets/blob/main/examples/README.md).

See the [core tutorial](https://github.com/bellissimogiorno/nominal-sets/blob/main/docs/CORE.md) for bindings and the [function guide](https://github.com/bellissimogiorno/nominal-sets/blob/main/docs/FUNCTIONS.md) for Python lambdas.

For a quick reference at the Python prompt, try `help(Abs.instantiate)`. To test properties of Python closures with generated inputs, return to the terminal and run the following commands. The last command should finish with `OK`.

```sh
python -m pip install "nominal-sets[test]"
python -m nominal_sets.properties --list
python -m nominal_sets.properties functions.ClosureScopes -v
python -m nominal_sets.properties functions.FunctionArguments -v
```

Find all twenty [guided experiments](https://github.com/bellissimogiorno/nominal-sets/blob/main/examples/README.md#choose-a-script) in the source repository. Each experiment links to its implementation and original sources. To see how this works, compare [the route script](https://github.com/bellissimogiorno/nominal-sets/blob/main/examples/route.py) with [the code for `Abs`](https://github.com/bellissimogiorno/nominal-sets/blob/main/src/nominal_sets/_core.py).

For the mathematics of support and abstraction see Gabbay’s [*Foundations of nominal techniques*](https://doi.org/10.2178/bsl/1305810911) ([author’s PDF](https://gabbay.org.uk/papers/fountl.pdf)), §§2.4 and 3.
