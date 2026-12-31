# Deep trees and recursion limits

**Can you replace one item buried inside 2,000 layers?**

Imagine a folder inside a folder, and so on, with a single note in the last one. A Python function that calls itself once per folder can run out of room on the call stack before it gets to the note. Here the layers are `Abs` objects, each of which introduces a local name. Our note is the name `outside`. The library keeps track of unfinished work in a separate stack and leaves Python’s recursion limit alone.

Inspect the [tree traversal](../src/nominal_sets/_tree.py) and [binding operations](../src/nominal_sets/_core.py) alongside the [depth tests](../tests/test_depth.py). The [core guide](CORE.md#sources-and-code) explains the operations and their mathematical origins.

## Try a tree deeper than a thousand levels

Use `python3 -m examples route --shell` beside `pyproject.toml` or start Python with [the library installed](../examples/README.md#install-for-your-own-programs). Wrap a free name in 2,000 layers. Each one binds a different parameter, so the original name should still be visible. Check that prediction, then replace the free name with a number.

```pycon
>>> from nominal_sets import Abs, Name, alpha_eq, substitute, support
>>> outside = Name("outside")
>>> value = outside
>>> for _ in range(2000):
...     value = Abs(Name("local"), value)
...
>>> support(value) == {outside}
True
>>> edited = substitute(value, outside, 7)
>>> support(edited) == set()
True
>>> expected = 7
>>> for _ in range(2000):
...     expected = Abs(Name("another"), expected)
...
>>> alpha_eq(edited, expected)
True

```

The second check shows that there are no free names left. Replacing the note with 8 would pass that check too. So we build the expected result separately, starting with 7. `alpha_eq` checks the entire structure while allowing consistent changes of bound names. The local parameters can have different labels. The number and the 2,000 surrounding layers still have to match. If your program raises `RecursionError`, first try just the operation, assigning its result to a variable. Then inspect a small property such as the size of its support. This separates traversal from the work Python does to print or compare the entire result.

## When a small object represents a large tree

Starting with one name, make a pair of references to it. Pair that pair with itself and repeat. After three rounds there are eight paths to the name, but just three tuples. After 1,200 rounds there are too many paths to enumerate individually.

```pycon
>>> from nominal_sets import Abs, Name, alpha_eq, free_counts, substitute, support
>>> marker = Name("item")
>>> tree = marker
>>> for _ in range(1200):
...     tree = (tree, tree)
...
>>> support(tree) == {marker}
True
>>> free_counts(tree)[marker] == 2 ** 1200
True
>>> copy = substitute(tree, marker, 7)
>>> alpha_eq(copy[0], copy[1])
True

```

Each pair contributes the counts from its child twice. A binder removes its local names from that contribution. This lets two different binders use the same child's free-name counts. A replacement can mean something different on each side of a binder. The [fragment exercise](CORE.md#reuse-a-subtree) shows why that distinction matters.

Now change the construction so each level also introduces a different name. This puts a growing set of names on every path. In the small case below `inner` occurs twice, while `outer` occurs once.

```pycon
>>> inner, outer = Name("inner"), Name("outer")
>>> branch = (inner, marker, marker)
>>> view = (outer, branch, branch)
>>> free_counts(view) == {outer: 1, inner: 2, marker: 4}
True
>>> free_counts(Abs(inner, view)) == {outer: 1, marker: 4}
True

```

The traversal groups repeated references in small batches. For `free_counts`, it visits `branch` once with a weight of two, so each occurrence of `marker` contributes two. For `support`, it only needs to know whether the branch occurs. It can skip later references to the same object in that batch without counting them. An occurrence under a different binder still gets its own scope. You can [measure this](../CONTRIBUTING.md#reproduce-a-result) with 751 distinct names.

Temporary tables take space while a walk is in progress. Once it finishes, Python can reclaim the tables without waiting for cyclic garbage collection. A comparison or substitution can still revisit a shared object in many distinct scopes. A user-defined `rewrite` rule gets a separate visit for each occurrence. Printing or rewriting the entire example above would be impractical.

## How the operations handle depth

When reading the source, look for `_run(visit, node, scope)`. The driver starts with one visit. If that visit reaches `answer = yield child, scope`, the driver saves the parent, visits the child with that scope, then sends the result back as `answer`. A visitor taking one argument writes `yield (child,)`. The comma makes a one-element tuple of arguments.

This keeps the stack in one place. The local function never has to hold a reference to itself, so finishing a walk can release its callbacks immediately. If a child raises an exception, the driver closes the waiting parents from the inside out.

| Area | What to expect |
|---|---|
| Names and scopes | Support, freshening, renaming, substitution, matching and rewriting share a driver that keeps the unfinished visits in a list. A list of names needs one loop, with no extra stack frame per name. Returning from a binder restores any previous declaration of the same token before visiting its siblings. |
| Equality and matching | A nested tuple can fail when Python compares or hashes it. Alpha and orbit keys describe each distinct subtree once. A parent stores fixed names directly and refers to other children by number. A `Name` can never equal a number. Entries also record constructors, dictionary keys, sorts, binding distances and first occurrences. Use keys in memory and rebuild them after an upgrade. |
| Syntax records | Ordinary dataclass methods can recurse when comparing or printing two results. Package syntax uses iterative comparison, memoised hashing of shared subtrees and bounded diagnostic display. Hashing reads one field at a time. If an earlier field cannot be hashed, later fields are left untouched. Tuple fields retain Python's native tuple hash, even when compared with a different type that implements the same equality and hash. A custom field still has to honour Python's hash contract and handle its own recursion depth. Unhashable fields remain unhashable. Use `alpha_key` to index values with binders or mutable containers. |
| Lambdas and closures | A loop processes chains of declarations, partial applications and lookup updates in order, sends inputs through inverse actions and applies forward actions on return. Skipped updates remain lazy. |
| System F | Type validation, inference, reduction and printing track unfinished work explicitly. Type checking reuses the core support and alpha-equivalence operations and remembers inferred types within each scope. Only a new type binder can make a previously declared term variable’s annotation depend on a new local type. The printer visits every occurrence. It remembers occupied spellings such as `x1` when a run of variables all want `x`. A temporary spelling becomes available again when its binder ends. Tests reuse the same tokens at many levels, check the type before and after a contraction, and verify that the printer distinguishes shadowed binders. |
| [No](NO_LF.md) | The generic index codec shares the core traversal. Both translation directions in the linear calculus use one stack of unfinished parents. The converter enters a run of lambdas before looking for the next application. For an application, the parent remembers the translated function while the argument is visited. When both sides of an application are the same Python object they share one translation in that scope. Reduction and proof transport use the same call-by-value step. Normalising a chain of projections such as `fst(snd(x))` keeps each original node if its child is unchanged. The LF checker aligns a whole lambda prefix in one pass. Tests cover the 2,048-arrow dependent product from No and a proof beneath 1,500 binders. Rechecking every step of a long trace can still be costly. |
| Other small languages | Untyped substitution uses the shared traversal. Assembly normalisation carries the register renaming forward and rebuilds the program from the end. Evaluation resolves register exchanges as it reads instructions. Graph folds freshen each restriction and merge the smaller table of visible vertices into the larger one while retaining first-use order. |
| Idealised EUTxO | Endpoint queries restore hidden positions when leaving a branch. An embedded blockchain can be checked in place without recursively reopening all its payloads. Independently built decision tables are compared from the innermost rules outwards, numbering shared subtables once per comparison. |
| π-calculi | Internal execution freshens a succession of restrictions and silent actions in one traversal. Search keeps the ordered prefixes and their local names until it needs to return a tree. The listener model groups compatible inputs by channel and message sort. Outside a restriction it opens just the active inputs. A send or silent step can keep the original continuation. Inside a restriction it freshens the whole scope together so private names remain distinct. The labelled semantics and strong bisimulation suspend the parent comparison while checking a child. A single thread can be compared as a sequence of actions, keeping track of received and exported identities. Active parallel branches retain the full transition search. |
| Automata and logic | Word processing, breadth-first search and finite-support query enumeration use loops. User predicates still determine the cost of each call. |

## What the tests establish

The installed runner includes 16 depth-focused Hypothesis properties across operations, functions, System F, the small programs, EUTxO and both π-calculus groups. They generate short descriptions of large inputs. For example, a count and a list of name choices can describe more than a thousand binders and still shrink to a readable failing case.

Several tests compare the result with an independently built value. One constructs the expected answer with a distinct fresh binder at each layer. Another changes just one occurrence from an outer to an inner reference and requires unification to fail. The regression tests also distinguish shared branches from back edges, check that missed substitutions report `CaptureError`, and exercise dictionary lookup with independently constructed keys.

Separate stress checks passed on CPython 3.12 and 3.13 with the recursion limit at 1,000. These included 10,000 alternating nominal binders, 10,000 mixed System F declarations, 10,000 layers of scopes and lists around a transaction input, and 10,000 silent process steps. These sizes describe the checks performed. There is no fixed maximum depth built into the traversal.

## Reproduce the checks

From the unpacked source directory, run the base regressions and then the optional properties.

```sh
python -m pip install .
python -m unittest tests.test_depth -v
python -m pip install ".[test]"
python -m nominal_sets.properties operations.DeepBindings -v
python -m nominal_sets.properties functions.DeepFunctions -v
python -m nominal_sets.properties system_f.DeepSyntax -v
python -m nominal_sets.properties eutxo.DeepHistories -v
python -m unittest discover -v
```

The last command also covers the program and process properties, all nineteen examples and the runnable guides. The source distribution includes the complete property inventory in [PROPERTIES.md](PROPERTIES.md). The standalone examples do not require Hypothesis.

## Remaining limits

* Build deep inputs in a loop. A recursive builder may exhaust the stack before it calls the library.
* A user-written constructor, callback, method or validator still runs as Python code. Even a one-line replacement such as `lambda old: old(x) + 1` can create a deep chain of dependent calls if applied repeatedly to the same name. Combine increments first when possible.
* For arbitrary nested containers and user records, prefer `alpha_eq` and `alpha_key`. Python's own comparisons, display, copying and serialisation have their own limits. A bounded `repr` is a diagnostic preview.
* Acyclic data can still be expensive. Sharing one subtree at many positions may require visiting it in several binding environments. Full reduction can expand a term and parallel execution can generate many states. A step budget bounds contractions, independently of the size of a single traversal.

---

[Guide index](README.md) · [All short exercises](../examples/README.md#choose-a-script) · [Project home](../README.md)
