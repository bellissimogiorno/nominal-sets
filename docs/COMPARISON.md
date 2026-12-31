# Nominal Sets and Haskell nom

[Haskell sources](#reading-the-haskell-sources) · [Python API](../src/nominal_sets/__init__.py) · [Examples](#examples) · [Property tests](PROPERTIES.md#what-is-covered)

If you know a module in `Language.Nominal`, look it up in the first column. If you prefer to compare running programs, [choose a Haskell example](#examples). For a first encounter with names and binding, [fill in a Python dictionary](../README.md#a-round-trip-in-a-dictionary).

**One parameter, two uses.** Imagine a function that takes 5 and returns `(5, 5)`. In the example below `(x, x)` marks two places for the very same argument. `Abs` groups the pair with its parameter. `instantiate` supplies the 5. Try this in an installed Python session or run `python3 -m examples route --shell` beside `pyproject.toml`.

```pycon
>>> from nominal_sets import Abs, Name
>>> x = Name("x")
>>> Abs(x, (x, x)).instantiate(5)
(5, 5)

```

## Reading the Haskell sources

The comparison uses Murdoch J. Gabbay’s [`nom` 0.1.0.2 on Hackage](https://hackage-content.haskell.org/package/nom-0.1.0.2). The file links below open the [GitHub repository](https://github.com/bellissimogiorno/nominal) on its moving `master` branch. Check the version and module names in [nom.cabal](https://github.com/bellissimogiorno/nominal/blob/master/nom.cabal). For the exact release, download the source archive from **Downloads** on Hackage and look in `src/Language/Nominal/`.

If an individual file does not open, the following release comparisons also show the source. Select a filename in the **Files** list and search for its Haskell identifier.

* The [first release](https://hdiff.luite.com/diff/nom/new/0.1.0.0) includes the original definitions, QuickCheck properties and Hspec runners.
* [0.1.0.1](https://hdiff.luite.com/diff/nom/0.1.0.0/0.1.0.1) removes a commented substitution experiment and corrects a comment in the ledger example.
* [0.1.0.2](https://hdiff.luite.com/diff/nom/0.1.0.1/0.1.0.2) adds `Graph.hs`, changes the untyped evaluator and revises several core modules. When reading a changed line, use the added version.

**Upstream licence.** Murdoch J. Gabbay, author of Nominal Haskell, confirmed that BSD-3-Clause is the intended licence. This agrees with [nom.cabal](https://github.com/bellissimogiorno/nominal/blob/master/nom.cabal) and the [repository licence](https://github.com/bellissimogiorno/nominal/blob/master/LICENSE). Some historical headers, including [SystemF.hs](https://github.com/bellissimogiorno/nominal/blob/master/src/Language/Nominal/Examples/SystemF.hs), say GPL-3. See the [Python licence](../LICENSE) and [original notices](../NOTICE).

The [core types](../src/nominal_sets/_core.py) represent names and scopes. The [tree traversal](../src/nominal_sets/_tree.py) lets different operations agree on which names are free. The [orbit tables](../src/nominal_sets/_orbit.py) use that information to look up rules by pattern. In System F, for example, a renaming can move term variables while fixing free type variables. The graph example uses the same support calculation to connect public vertices while protecting private ones.

## From Haskell operations to Python

| Haskell module | Python operations | What the port makes explicit |
|---|---|---|
| [Unique](https://github.com/bellissimogiorno/nominal/blob/master/src/Language/Nominal/Unique.hs), [Name](https://github.com/bellissimogiorno/nominal/blob/master/src/Language/Nominal/Name.hs) and [Nom](https://hackage-content-origin.haskell.org/package/nom-0.1.0.2/docs/Language-Nominal-Nom.html) | `Name`, `Labelled`, `with_label`, `Nom.fresh_many` | Identity, display hint and semantic label have distinct roles. Labels can contain other names. Compare `freshNames` in `Nom`. A batch of identical hints still creates distinct identities. |
| [NameSet](https://github.com/bellissimogiorno/nominal/blob/master/src/Language/Nominal/NameSet.hs) and [Graph](https://github.com/bellissimogiorno/nominal/blob/master/src/Language/Nominal/Examples/Graph.hs) | `support`, `apart`, `filter_apart`, `point_at` | `NameSet` supplies `supp`, `apart` and `atomPoint`. The list filter `filterApart` comes from `Graph`. The Python operations use free occurrences, so they respect shadowing. |
| [Nom](https://github.com/bellissimogiorno/nominal/blob/master/src/Language/Nominal/Nom.hs) and [SMonad](https://github.com/bellissimogiorno/nominal/blob/master/src/Language/Nominal/SMonad.hs) | `Nom.collect`, `scope.distribute()`, `scope.transpose()`, `scope.restrict(names)` | Move binding through a list, tuple or dictionary, exchange nested scopes, or add private names to an existing scope. |
| [Binder](https://github.com/bellissimogiorno/nominal/blob/master/src/Language/Nominal/Binder.hs) and [Abs](https://github.com/bellissimogiorno/nominal/blob/master/src/Language/Nominal/Abs.hs) | `open_at`, `is_trivial`, `freshen`, `fuse`, `unfuse`, `abs_to_nom`, `nom_to_abs` | Opening at chosen names checks arity, sorts, distinctness and capture. A single permutation handles exchanges and overlapping lists of names. |
| [Sub](https://github.com/bellissimogiorno/nominal/blob/master/src/Language/Nominal/Sub.hs) and [Utilities](https://github.com/bellissimogiorno/nominal/blob/master/src/Language/Nominal/Utilities.hs) | `substitute_many`, `rewrite`, `fixed_point` | Compare `sub`, `rewrite` and `repeatedly`. Python supports simultaneous substitution and uses a finite budget for iteration to alpha-equivalence. |
| [Unify](https://github.com/bellissimogiorno/nominal/blob/master/src/Language/Nominal/Unify.hs) | `unify`, `unify_prefix`, `Permutation.from_partial`, `p.without_block` | Select movable sorts, match a sequence consistently, or discard cycles wholly inside a group of locals. A cycle crossing the group boundary makes removal fail. |
| [Equivar](https://github.com/bellissimogiorno/nominal/blob/master/src/Language/Nominal/Equivar.hs) | `orbit_representatives`, `OrbitMap`, `items()`, `default` | Like `evRep`, keep the first representative of each orbit. Haskell’s `KEvFinMap` stores nameless results. Python can also transport name-bearing answers to the caller’s names. |

### Functions

The [Python implementation](../src/nominal_sets/functions.py) follows the function instances in `Name`, `NameSet`, `Equivar`, `Abs` and `Sub`. It handles ordinary Python lambdas, closures, higher-order arguments and returned callables. The [correspondence table](FUNCTIONS.md#correspondence-with-haskell-nom) links the definitions and explains where Python supplies additional representations. The [additional case studies](STUDIES.md) draw on separate publications. The [No example](NO_LF.md) compares de Bruijn indices with nominal binders, transports typing evidence during evaluation and checks linear resources in alternative branches.

### Three distinctions that affect programs

1. **Identity and labels.** The [Haskell `Eq (KName s t)` instance](https://hackage-content-origin.haskell.org/package/nom-0.1.0.2/docs/Language-Nominal-Name.html) uses the atom alone. In Python, compare `a.name == b.name` for this question. `Labelled` is a record whose two fields participate in structural matching. Renaming also reaches any names stored inside the label.
2. **Sharing and scope.** The Haskell [tutorial](https://github.com/bellissimogiorno/nominal/blob/master/src/Language/Nominal/Examples/Tutorial.hs) illustrates how evaluating a fresh allocation twice can give different answers to equality tests. In Python, opening a scope twice allocates two sets of locals. Comparing two scopes uses alpha-equivalence. Distributing a scope across a list can break a link between two occurrences when the parts are opened separately. To preserve that link, open the whole list once. Declaration order matters for `open_at`, even though it does not matter for scope equality.
3. **Order and matching.** In `Unify.hs`, `kevPrefixRen` uses `takeEnd`. That convention fits newest-first histories. Python uses ordinary prefix order unless you pass `newest_first=True`. A permutation may rename matching free positions. The EUTxO helper `is_prefix_chunk` instead checks the actual public identities of a scoped prefix.

### Why these interfaces are smaller

- Haskell's sort witnesses and type classes become a keyword argument and ordinary Python methods. The default allows each sort to move within itself. A selected sort fixes all other free names. The same choice governs the admissible results and defaults of an orbit map.
- Multiple matching constraints can be solved together by placing the source and target values in corresponding tuples. This keeps the entire correspondence consistent. A second public partial-renaming algebra would duplicate the common use of `unify` and `Permutation.from_partial`.
- Python names are already fresh on construction. There is no separate family of IO allocation functions or placeholder names with undefined fields. The [function guide](FUNCTIONS.md) distinguishes ordinary conjugation, declared support and explicit captures for structural matching. User-defined validators have a specific contract requiring equivariance.
- The scope operations cover the data structures that the package can traverse in a deterministic order. Arbitrary unordered containers, general Haskell functors and GHC-specific generic derivation remain outside the implementation. For optional values the property tests explicitly handle Python's `None` convention.

## Examples

Run each command from the unpacked project root without installation. The [examples directory](../examples/README.md) also contains the Python case studies from the literature.

| Haskell example | Run in Python | What to observe |
|---|---|---|
| [Assembly1](https://github.com/bellissimogiorno/nominal/blob/master/src/Language/Nominal/Examples/Assembly1.hs) and [Assembly2](https://github.com/bellissimogiorno/nominal/blob/master/src/Language/Nominal/Examples/Assembly2.hs) | `python -m examples assembly` · [Script](../examples/assembly.py) · [Implementation](../src/nominal_sets/assembly.py) | One instruction set handles both examples. The registers contain 3 and 6. The program without an exchange returns 6 and the program with one returns 3. |
| [Graph](https://github.com/bellissimogiorno/nominal/blob/master/src/Language/Nominal/Examples/Graph.hs) | `python -m examples private_graph` · [Script](../examples/private_graph.py) · [Implementation](../src/nominal_sets/graph.py) | The constructors and fold follow the Haskell code. The concrete network interpretation completes the idea outlined in its comments. Connections use exposed vertices only and preserve existing internal edges. |
| [UntypedLambda](https://github.com/bellissimogiorno/nominal/blob/master/src/Language/Nominal/Examples/UntypedLambda.hs) | `python -m examples untyped_lambda` · [Script](../examples/untyped_lambda.py) · [Implementation](../src/nominal_sets/untyped_lambda.py) | The script’s `haskell_examples` reproduces both expressions. Python also [evaluates the function side of a nested call](PROGRAMS.md#how-much-evaluation-is-enough) and has a step budget. |
| [SystemF](https://github.com/bellissimogiorno/nominal/blob/master/src/Language/Nominal/Examples/SystemF.hs) | `python -m examples system_f` · [Script](../examples/system_f.py) · [Implementation](../src/nominal_sets/system_f.py) | Type checking, normalisation, reduction traces, pretty printing and Church numerals. The separate semantic evaluator sketched in a Haskell comment is outside the active example. |
| [IdealisedEUTxO](https://github.com/bellissimogiorno/nominal/blob/master/src/Language/Nominal/Examples/IdealisedEUTxO.hs) | `python -m examples idealised_eutxo` · [Script](../examples/idealised_eutxo.py) · [Implementation](../src/nominal_sets/eutxo.py) | Validate and compose histories. Position queries read public endpoints independently of any name references in payloads. Passing `None` to `append_tx_chunk` propagates a failed construction. |

The [tutorial](https://github.com/bellissimogiorno/nominal/blob/master/src/Language/Nominal/Examples/Tutorial.hs) compares `res` with `abst`. The [style notes](https://github.com/bellissimogiorno/nominal/blob/master/src/Language/Nominal/Examples/Style.hs) contrast `badRestrict` and `okRestrict`. They show how to avoid allocating fresh identities just to rebind them.

## Which EUTxO histories are valid?

The checks below describe the Python implementation. For the mathematical model, see §3 of Murdoch J. Gabbay’s [*Algebras of UTxO blockchains*](https://doi.org/10.1017/S0960129521000438) and [how the Python checks correspond to the definitions](EUTXO.md#from-the-paper-to-the-program).

- Every checked history enforces the lifetime of a matched position, from issue through spend inclusive. This includes links created by composition. Raw scoped histories can still be constructed to test rejection by the validators.
- Once a link has been sealed, an independently supplied name cannot refer back to that private identity. To check all references together, supply one chronological batch before splitting it.
- `same_boundary` compares ordered endpoints. It ignores transaction grouping. Validators can distinguish histories with the same boundary by inspecting spending contexts.

## Reproduce the checks

From the unpacked directory, install the optional dependency and run the suite.

```sh
python -m pip install ".[test]"
python -m unittest discover -v
python -m nominal_sets.properties --list
python -m nominal_sets.properties
python benchmarks/audit.py
```

The [property inventory](PROPERTIES.md) covers 105 distinct QuickCheck names in 106 cases and adds 154 Python checks, for 260 in the installed runner. The laws exercise the public label, restriction, scope transposition, triviality and orbit operations directly. Additional regressions cover [lambda captures under binders](FUNCTIONS.md#what-does-a-binder-protect), overlapping names, sort-specific matching, capture in rewrite rules, nonconvergence, register swaps, graph restriction and EUTxO lifetimes. The comparisons use the Haskell source and runnable Python checks. They do not constitute a formal equivalence proof.

---

[Guide index](README.md) · [All short exercises](../examples/README.md#choose-a-script) · [Project home](../README.md)
