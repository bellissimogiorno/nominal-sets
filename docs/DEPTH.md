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

### Sharing a body between different scopes

Suppose `body = [x, y]`. In `(Abs(x, body), Abs(y, body))` the left side contributes just `y` and the right just `x`. Both sides together give `{y: 1, x: 1}`. Freshening sees `y` first, even though `x` comes first in the shared list.

Now imagine repeating that pattern, adding a new name at each level. Saving a dictionary for every subtree can store the same name in hundreds of tables. For ordinary input the walker keeps one table of free names and a set of names currently bound. Leaving a scope removes only the names that scope added. Even when a hidden name occurs a million times, the walker can skip its count. For repeats within one branch it saves the local number of copies and recovers the previous weight on the way out.

A cached answer can be incomplete in a different scope. In the example above the first branch omitted `x`. Reusing that answer on the right would lose the only free use of `x`. If a large branch repeats without a safe answer to reuse, the walker records the shared structure once. Each parent sends its number of paths to its children. Where paths meet, counts add. After sending a count, the parent can let it go.

A declaration affects only its own names. For each affected name the walker combines visible uses from below with the paths that reach them from above. Crossing a declaration of that name stops its contribution. This rule still works if two declarations hide the same name along one path.

For `support`, one surviving path is enough. For `freshen`, order matters too. If the first occurrence was hidden, the earliest surviving path decides where to put the name. Paths that start with the same sequence of references share that part of the ordering information. Several names can even share the calculation when each occurs once in the same row and the same declaration hides them. They still have separate positions in the row.

A short scan can record visible names immediately for `support` and `freshen`. If it meets an unexpected field and goes back to the start, seeing the same names again leaves their order unchanged. For `free_counts`, a second visit would count them twice. The scanner waits until it has seen the whole small row before adding any counts.

What if the body contains an opaque function? Suppose `f` has no declared support. The query `filter_apart([x], [Abs(x, f)])` keeps the abstraction because the binder hides any possible use of `x`. With `[f]` instead, the answer is unknown and the query raises `TypeError`. With `[(f, x)]` it returns an empty list because the explicit occurrence settles the question. The walker never calls `f`. The graph can represent all the callbacks with at most two rows of possible uses. One row omits the first set of sorts that a callback rules out. A second, unrestricted row can serve every other case. The edge to a row excludes any remaining names known to be fresh for that particular callback, just as a binder hides its own names.

There are still costs to sharing. Many overlapping declarations can require repeated passes over the same rows. Very long paths to different names can require substantial ordering information. Exact counts themselves can be large. For example, writing down the numbers `1, 2, 4, …, 2**n` for different names needs a total number of bits proportional to `n**2`.

### Repeated renamings

With `k` successive swaps, calling `swap` each time walks the data `k` times. Building a long chain with `p = p.then(q)` saves those walks but can repeatedly copy a growing map. For disjoint swaps that takes quadratic time.

[Batch renamings](CORE.md#batch-renamings) keep track of which original name is now at each position. A swap exchanges just two entries. A longer cycle reads the old entries together before writing their replacements. Names that return home drop out. The final step reverses this table to obtain the ordinary forward permutation.

With average constant-time dictionary operations, construction takes time proportional to the number of steps plus the sum of their moved-name counts. Peak working space depends on the largest intermediate set of moved names and the largest step. A long run of disjoint swaps still needs a large table. Applying the result to ordinary data takes one traversal, even if the swaps all cancel.

Opening a fresh scope can save more work. Only the old names can occur in the body, so a forward lookup suffices for ordinary data. A hidden callback can later receive a fresh name as an argument, so it also needs the reverse action. The walk completes the permutation on encountering the first such callback. `Nom.transpose()` uses the same walk to open two layers together.

### Consecutive binders and callbacks

[Opening a prefix](CORE.md#open-several-layers-at-once) records the declarations of each outer layer, then renames the rest of the value once. With `d` single-parameter layers, repeated opening can rebuild `d(d-1)/2` inner binders. Opening all of them together removes that work. A uniform permutation also collects runs of adjacent binders together. When a later branch refers to an inner binder already visited, it reuses the same rebuilt object.

An ordinary Python function may undergo many swaps before its next call. The library stores groups of pending moves in order. A small swap can wait alongside a much larger group. When the newest group grows, the library decides which neighbours to combine **before** copying any large table. It uses the sum of the group sizes as an upper bound because some moves may cancel. During a merge, it can update a single working table and discard moves that return home. Earlier versions of the callback keep their own view of the names.

Normally each group moves more than four times as many names as the next. Two leading groups can be closer in size if their moved names are disjoint. The groups then commute, so we can put the larger first and grow the smaller one. When a merge reaches the leading group, the library can bring it in a little earlier, at a factor of five. For two independent groups, a growing tail can join them at a factor of six. If the newest edit overlaps the tail, the library allows more time for changes there to cancel.

Suppose one group contains the swaps of `a` with `b` and `c` with `d`. A disjoint group swaps `u` with `v` and `w` with `z`. A later edit might undo the first swap in each. Joining all those names in one table just to delete half the entries is expensive on a large example. Instead we can copy one group, remove the cycles that are undone in that group and leave the other reversals pending. This works in either undo order. Old callbacks still see their original tables.

How can we tell when this is safe? Compose any overlapping changes in the tail first. Usually we copy the leading group touched by more of the changes. When both groups are touched, we can copy the smaller group and include independent new cycles at the same time if it will still be no larger than the other group. Check that every edge into this group reverses the corresponding edge in it. This rules out an edge entering from outside. A finite permutation cannot leave a group without entering it elsewhere. So the edges we remove form whole cycles. If the check fails or too many changes would remain pending, use ordinary composition.

The space bound still holds. Count the leading group, or the two disjoint leaders together, as moving `m` names. With two leaders, the first remaining group can move strictly fewer than half as many names as the smaller leader. That is still fewer than `m/4` names. The ordinary fourfold bound continues from there. Summing the geometric series gives fewer than `m/3` entries in the tail. They can undo at most that many of the leading moves. So the groups store fewer than twice as many entries as the resulting nonempty permutation. Complete cancellation leaves no groups.

An argument travels backwards through the groups, newest first. A result travels forwards, oldest first. For example, if the edits swap `x` with `y` and then `y` with `z`, an argument `z` reaches the original function as `x`. A result `x` comes back as `z`. Looking up those names can leave pending groups separate. The same walk renames declarations as well as occurrences. It visits positional and keyword arguments together, so two references to one list still share one copy.

Repeatedly following the groups for a large body would waste time. The library estimates the number of lookups across calls on the same coordinates. For an ordinary function called on a single name it can reserve two lookups together, one for the argument and one for a possible name result. It makes the reservation before calling the function because the function may itself call the wrapper again. A more complex result still goes through the ordinary traversal. After enough lookups the library combines the groups and shares that table. The current threshold is a quarter of the leading group, with a minimum of 16. A new edit starts a new count. Functions passed as data may later see *any* name, so transporting one can require a complete permutation. A plain returned function can instead share the pending moves when there are no additional freshness facts to separate.

The reverse lookup checks fixed points, swaps and three-cycles directly. For a longer cycle the last table entry is worth checking first. It closes the path when `from_partial` completes a single open path. Otherwise we find the destination in the dictionary’s values and take the key at the corresponding position. The keys and values have matching iteration orders, even if that order differs from the order of the cycle. Starting from the nearer end saves a long walk through the keys. Neither view needs copying.

Two names may be queried many times. For example, a caller may keep passing the same pair of endpoints to a renamed function. The first distinct lookup in a long cycle can remember one predecessor and the second can keep both answers. Each can still take linear time. A third distinct lookup in a long cycle prepares the reverse table. If you need many different names, ask for the inverse explicitly or pass the names together. When both directions differ, a strong reference one way and a weak reference back let either direction outlive the other. Reversing again can reuse the saved table even if its original wrapper is gone.

Intermediate calls on small values can now avoid rebuilding a growing permutation. A succession of dense calls can still take quadratic time. If you already know every change, `Permutation.from_swaps` or `Permutation.compose` lets you combine them before touching the data.

## How the operations handle depth

When reading the source, look for `_run(visit, node, scope)`. The driver starts with one visit. If that visit reaches `answer = yield child, scope`, the driver saves the parent, visits the child with that scope, then sends the result back as `answer`. A visitor taking one argument writes `yield (child,)`. The comma makes a one-element tuple of arguments.

This keeps the stack in one place. The local function never has to hold a reference to itself, so finishing a walk can release its callbacks immediately. If a child raises an exception, the driver closes the waiting parents from the inside out.

| Area | What to expect |
|---|---|
| Names and scopes | Support and freshening keep a stack of unfinished parents. A short scan inside a binder examines at most 16 fields, counting nested containers towards the limit. Larger bodies use the ordinary stack. Renaming, substitution, matching and rewriting share a separate traversal driver. A list of names needs one loop, with no extra stack frame per name. Returning from a binder restores any previous declaration of the same token before visiting its siblings. |
| Equality and matching | A nested tuple can fail when Python compares or hashes it. Alpha and orbit keys describe each distinct subtree once. A parent stores fixed names directly and refers to other children by number. Consecutive references to the same object in a row reuse its number while retaining both positions. A `Name` can never equal a number. Entries also record constructors, dictionary keys, sorts, binding distances and first occurrences. Use keys in memory and rebuild them after an upgrade. |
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

The last command also covers the program and process properties, all twenty examples and the runnable guides. The source distribution includes the complete property inventory in [PROPERTIES.md](PROPERTIES.md). The standalone examples do not require Hypothesis.

## Remaining limits

* Build deep inputs in a loop. A recursive builder may exhaust the stack before it calls the library.
* A user-written constructor, callback, method or validator still runs as Python code. Even a one-line replacement such as `lambda old: old(x) + 1` can create a deep chain of dependent calls if applied repeatedly to the same name. Combine increments first when possible.
* For arbitrary nested containers and user records, prefer `alpha_eq` and `alpha_key`. Python's own comparisons, display, copying and serialisation have their own limits. A bounded `repr` is a diagnostic preview.
* Acyclic data can still be expensive. Sharing one subtree at many positions may require visiting it in several binding environments. Full reduction can expand a term and parallel execution can generate many states. A step budget bounds contractions, independently of the size of a single traversal.

---

[Guide index](README.md) · [All short exercises](../examples/README.md#choose-a-script) · [Project home](../README.md)
