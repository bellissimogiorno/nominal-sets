# Nominal Sets guides

**Start with the [round trip](CORE.md).** Your route starts and ends at home. A button on the screen says “start”. When you move the trip to school, which two fields should change? Try this first if you know Python and have never used the library.

**Already comfortable with Python names?** Try [Which 2 stops the loop?](LOOP.md). Two functions end with the same line and give the same answer for 2. Predict what happens for 3. No ONNX installation is needed.

**Testing a rewrite?** Try [Who manages whom?](ALIASES.md). See how a query can return the right rows for the wrong reason.

[Project home](../README.md) · [Short exercises](../examples/README.md) · [How to use a guide](#how-to-use-a-guide) · [For reviewers](#for-reviewers)

## How to use a guide

Use Python 3.10 or later. With the installed library alone, run `python -m nominal_sets --demo` to see the route change. For the interactive lessons use the source archive or handover ZIP.

Open a terminal **one level above this folder**, beside `pyproject.toml`. For the route lesson run

```sh
python3 -m examples route --shell
```

On Windows replace `python3` with `py -3`. From a handover ZIP you can instead stay beside `START-HERE.txt` and run `python3 try_it.py route --shell`. Both commands run without installing anything. Replace `route` with the lesson name in the last column below. Click that name to read the script.

1. The program prints an example and pauses at `>>>`. For the route, type `route.instantiate("school")`. Check that the two stops change together and the button still says `start`.
2. Choose a **short exercise** to change what the program just built. Choose a **guide** to build an example step by step. You can try the short exercise after the guide in the same prompt. If you change an object and want to start again, type `exit()` and restart the lesson.
3. In a guide, type the text after `>>>`. Keep the indentation after `...`. A line showing just `...` means press Enter once on an empty line. Other lines show the expected answers. Start at the first block of your guide or at the beginning of a self-contained section so you have the imports and variables it uses.

**Going back to an earlier result?** Repeat the setup lines for that example too. For instance, `x = Name("x")` creates a different marker each time. An object you built earlier still contains the old one. To restore the objects the lesson started with, type `exit()` and run its command again.

If you only have the installed library, start with [these recipes](../README.md#try-it-in-python) or [a short comparison of bindings](LOOP.md#try-it-with-just-the-library). For scripts and the optional ONNX experiment use the source archive or a checkout. [Troubleshoot a command](../examples/README.md#if-a-command-fails).

## Working with ordinary Python data

| Guide | Short exercise | Lesson name |
|---|---|---|
| [Use the same marker in two places](CORE.md#names-in-python-data) | [Move the first and last stops](../examples/README.md#route) | [`route`](../examples/route.py) |
| [Find out what a function remembers](FUNCTIONS.md) | [Change the stored value](../examples/README.md#functions) | [`functions`](../examples/functions.py) |
| [Share endpoints while keeping relays private](PROGRAMS.md#graphs-with-private-vertices) | [Join two paths](../examples/README.md#private_graph) | [`private_graph`](../examples/private_graph.py) |
| [Follow a reference through a rename](LOOP.md) | [Repair the loop](../examples/README.md#loop) | [`loop`](../examples/loop.py) |
| [Who manages whom?](ALIASES.md) | [Repair a SQL alias swap](../examples/README.md#aliases) | [`aliases`](../examples/aliases.py) |

## Records, schedules and matching

| Guide | Short exercise | Lesson name |
|---|---|---|
| [Spot a repeat in a stream of IDs](AUTOMATA.md) | [Test the log checker](../examples/README.md#automata) | [`automata`](../examples/automata.py) |
| [Find the shortest rota](SLIGHTLY_INFINITE.md#shifts) | [Reverse two workers](../examples/README.md#shifts) | [`shifts`](../examples/shifts.py) |
| [Recognise a repeating signal](SLIGHTLY_INFINITE.md#rotation) | [Compare recordings](../examples/README.md#rotation) | [`rotation`](../examples/rotation.py) |
| [Prove an order changed](SLIGHTLY_INFINITE.md#parcels) | [Compare parcel scans](../examples/README.md#parcels) | [`parcels`](../examples/parcels.py) |
| [Translate between scanners](SLIGHTLY_INFINITE.md#checkpoints) | [Retrace the hike](../examples/README.md#checkpoints) | [`checkpoints`](../examples/checkpoints.py) |
| [Distinguish stock moved from stock kept](SLIGHTLY_INFINITE.md#balances) | [Follow three crates](../examples/README.md#balances) | [`balances`](../examples/balances.py) |
| [Decide when a clash check can be reused](SLIGHTLY_INFINITE.md#intervals) | [Reschedule two meetings](../examples/README.md#intervals) | [`intervals`](../examples/intervals.py) |
| [Check a rule for infinitely many names](LOGIC.md) | [Try three badges](../examples/README.md#logic) | [`logic`](../examples/logic.py) |
| [Decide who can validate a spend](EUTXO.md) | [Try to skip a counter value](../examples/README.md#idealised_eutxo) | [`idealised_eutxo`](../examples/idealised_eutxo.py) |

## Programs and communication

| Guide | Short exercise | Lesson name |
|---|---|---|
| [Follow two registers through a swap](PROGRAMS.md#assembly) | [Find the missing 6](../examples/README.md#assembly) | [`assembly`](../examples/assembly.py) |
| [Send a private reply](PI.md) | [Race two senders](../examples/README.md#pi) | [`pi`](../examples/pi.py) |
| [Work out what a listener can observe](PI_FM.md) | [Reuse an address](../examples/README.md#pi_fm) | [`pi_fm`](../examples/pi_fm.py) |
| [Keep the first input free](PROGRAMS.md#untyped-lambda-calculus) | [Spot a captured name](../examples/README.md#untyped_lambda) | [`untyped_lambda`](../examples/untyped_lambda.py) |
| [Calculate with functions in System F](SYSTEM_F.md) | [Add 2 and 3](../examples/README.md#system_f) | [`system_f`](../examples/system_f.py) |
| [Count back to a declaration](NO_LF.md) | [Use a ticket once](../examples/README.md#no_lf) | [`no_lf`](../examples/no_lf.py) |

## For reviewers

* [Names, binding and substitution](CORE.md) covers the common operations and their limits. [Deep trees](DEPTH.md) shows where sharing changes the amount of work.
* [Property tests](PROPERTIES.md) explains what the generated checks establish and how to repeat one. The [contributor guide](../CONTRIBUTING.md) covers the full suite.
* [The Haskell comparison](COMPARISON.md), [case study sources](STUDIES.md) and [reference inventory](EXTERNAL_LINKS.md) trace the implementation to its sources.
* [The optional ONNX experiment](../optional/onnx_loop/README.md) tests a rename on a real graph and explains the limits of the comparison.
