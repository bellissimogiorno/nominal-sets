# Nominal Sets property guide

[Command-line runner](../src/nominal_sets/properties/__main__.py) · [Test discovery](../src/nominal_sets/properties/__init__.py) · [Shared generators](../src/nominal_sets/properties/strategies.py) · [Python groups](#what-is-covered) · [Haskell specifications](https://hackage-content.haskell.org/package/nom-0.1.0.2)

**Start with `[Ada, Ben, Ada]`. Swap Ada and Ben everywhere.** You get `[Ben, Ada, Ben]`. Swap them again and you are back where you started. Would this still work on an empty list? On a list containing Ada but no Ben?

A **property** is a rule we expect to hold for many inputs. Here the rule is “two identical swaps restore the list”. Hypothesis generates inputs and checks the rule on each. A passing run gives evidence about those cases. The identity for all lists follows because each swap restores the other’s action at each position.

## Run a test file directly

From the folder containing `pyproject.toml`, try the following commands one at a time. On Windows, replace `python3` with `py -3`. The first command explains the tests without importing Hypothesis. The others use Hypothesis with the library in this checkout. They run locally and never push or publish anything.

```sh
python3 src/nominal_sets/properties/names.py --help
python3 src/nominal_sets/properties/names.py
python3 src/nominal_sets/properties/names.py -k test_swap_twice -v
```

If you see `Incomplete source tree`, restore the missing file from the same version of the source. Installing a different copy cannot repair the checkout. If Hypothesis is missing, the file stops with an installation command for your interpreter. It never installs anything automatically. On success, the second command reports `Ran 14 tests` and `OK`. The third runs just the double swap check. Use `--list` to find other test names, then give part of a name to `-k`. To run all sixteen groups from source, use `python3 src/nominal_sets/properties/__main__.py`.

Run the tests with ordinary Python settings. The runners reject `-O` and `-OO` because optimisation can strip checks or the docstrings used to select laws. Running a file directly uses a temporary Hypothesis database unless you set `HYPOTHESIS_STORAGE_DIRECTORY`. The [installed runner](#try-one-property) uses the usual Hypothesis database so it can replay earlier failures.

**Did the selected tests actually run?** A property that reports a skip leaves the run incomplete. Use `-v` to find its reason. A broken test loader could otherwise look like a group containing just one test. Before applying a filter, the runner checks each requested group for discovery errors, duplicate identifiers and the expected number of tests. On a discrepancy it stops before printing a partial list. If you intentionally add a property, update `_GROUP_SIZES` in the [group registry](../src/nominal_sets/properties/__init__.py) and the tables in this guide.

**Did Python already load another copy?** A startup hook may have imported a different installation. The direct files stop before running tests in that case. Use a fresh virtual environment with Hypothesis and no startup import. To see which copy an installed command would use, run `python -c "import nominal_sets; print(nominal_sets.__file__)"`.

## Try one property

Use the same Python interpreter throughout. If you have already installed Nominal Sets, add just Hypothesis with `python -m pip install "hypothesis>=6.100,<7"`. This keeps the installed library in place. With Hypothesis already installed, go straight to the test.

For a new environment, choose one installation method.

* **From source**, run `python -m pip install -e ".[test]"` in the directory containing `pyproject.toml`. See [how to set up an environment](../CONTRIBUTING.md#test-a-change).
* **From a wheel**, run `python -m pip install "nominal_sets-0.40.18-py3-none-any.whl[test]"` in the download directory. For another version, use its actual filename and keep `[test]` inside the quotes. All sixteen groups run without the source tree or standalone examples.

```sh
python -m nominal_sets.properties prop_doubleswap -v
```

Look for `prop_doubleswap undoes a swap even at repeated occurrences`, followed by `ok` and a final `OK`. The summary says `Ran 1 test` because it counts test methods. A single method can check many generated inputs.

Now try `python -m nominal_sets.properties prop_singleswap -v`. This test passes when Hypothesis finds a list that **changes** after one swap. The two tests illustrate the difference between a [law and a witness](#how-the-tests-work). You can read both in [names.py](../src/nominal_sets/properties/names.py).

## Choose what to run

With no selection, the runner executes all 260 tests. Use `--list` to browse without running them. Each row gives the group, the original Haskell QuickCheck name or `(Python)`, and a test ID. Pick one of the following commands to run a group, a class, a method or an original property.

```sh
python -m nominal_sets.properties
python -m nominal_sets.properties --list
python -m nominal_sets.properties --python-only
python -m nominal_sets.properties system_f -v
python -m nominal_sets.properties no_lf -v
python -m nominal_sets.properties debruijn -v
python -m nominal_sets.properties no_core -v
python -m nominal_sets.properties functions.ClosureScopes -v
python -m nominal_sets.properties functions.FunctionArguments -v
python -m nominal_sets.properties binders.BinderRecords -v
python -m nominal_sets.properties operations.SharedTrees.test_fixed_names_in_shared_keys -v
python -m nominal_sets.properties operations.SharedTrees.test_tuple_compatible_keys -v
python -m nominal_sets.properties pi_fm.BisimulationLaws.test_output_subclass_with_idle_neighbour -v
python -m nominal_sets.properties pi_fm.TransitionLaws -v
python -m nominal_sets.properties matching.OrbitTableLaws.test_default_and_overrides
python -m nominal_sets.properties "prop_sub_perm_typevar''" -v
```

Use `--python-only` to run the 154 Python-specific checks in the installed suite. Combine it with a group, for example `eutxo --python-only` for fourteen tests. The last command above selects a single QuickCheck name. Double quotes protect the two primes from the shell.

To rerun a failing test, replace `--list` with the ID in the final column or use the shorter `group.Class.method` shown in the tables. If Hypothesis reports a `Falsifying example`, keep that input with your bug report. A fresh run can generate different data. Use ordinary Python when selecting by origin or QuickCheck name and when listing cases, since `-OO` strips docstrings. A missing dependency, spelling error, empty selection or failing test produces a nonzero exit code.

## What is covered

A Haskell property can exist without being run. In [`nom` 0.1.0.2](https://hackage-content.haskell.org/package/nom-0.1.0.2), the **definitions** live in `src/Language/Nominal/Properties/`. The Hspec **runners** in `test/Language/Nominal/` select which ones to execute. Open the [full source comparison](https://hdiff.luite.com/diff/nom/new/0.1.0.0) and choose a file under either path. Both include an `Examples/` subdirectory. The [two subsequent releases](COMPARISON.md#reading-the-haskell-sources) leave these ten pairs of files unchanged.

Choose a Python file below or [look up an original QuickCheck name](#index-by-quickcheck-name) under its Haskell specification. The [inventory tests](../tests/test_property_runner.py) check for duplicate, missing and extra mappings against the installed runner.

| Runner group | Python file and Haskell specifications | QuickCheck names | Python tests | Witness searches |
|---|---|---:|---:|---:|
| `names` | [names.py](../src/nominal_sets/properties/names.py) · Name, NameSet, Equivar, Utilities | 14 | 14 | 2 |
| `scopes` | [scopes.py](../src/nominal_sets/properties/scopes.py) · Nom | 24 | 24 | 4 |
| `binders` | [binders.py](../src/nominal_sets/properties/binders.py) · Abs, Unify | 17 | 19 | 2 |
| `system_f` | [system_f.py](../src/nominal_sets/properties/system_f.py) · Sub, SystemF | 25 | 30 | 2 |
| `eutxo` | [eutxo.py](../src/nominal_sets/properties/eutxo.py) · IdealisedEUTxO | 25 | 40 | 8 |
| `operations` | [operations.py](../src/nominal_sets/properties/operations.py) | 0 | 22 | 0 |
| `matching` | [matching.py](../src/nominal_sets/properties/matching.py) | 0 | 10 | 0 |
| `programs` | [programs.py](../src/nominal_sets/properties/programs.py) | 0 | 10 | 0 |
| `functions` | [functions.py](../src/nominal_sets/properties/functions.py) | 0 | 40 | 0 |
| `automata` | [automata.py](../src/nominal_sets/properties/automata.py) | 0 | 6 | 0 |
| `pi` | [pi.py](../src/nominal_sets/properties/pi.py) | 0 | 6 | 0 |
| `pi_fm` | [pi_fm.py](../src/nominal_sets/properties/pi_fm.py) | 0 | 11 | 0 |
| `logic` | [logic.py](../src/nominal_sets/properties/logic.py) | 0 | 4 | 0 |
| `no_lf` | [no_lf.py](../src/nominal_sets/properties/no_lf.py) | 0 | 9 | 0 |
| `debruijn` | [debruijn.py](../src/nominal_sets/properties/debruijn.py) | 0 | 7 | 0 |
| `no_core` | [no_core.py](../src/nominal_sets/properties/no_core.py) | 0 | 8 | 0 |
| **Total** | | **105** | **260** | **18** |

The ten Haskell specifications contain 114 active `prop_` declarations. SubSpec and [SystemFSpec](https://hackage-content-origin.haskell.org/package/nom-0.1.0.2/docs/Language-Nominal-Properties-Examples-SystemFSpec.html) define the same nine identity, freshness and renaming tests on System F syntax. Counting each once under SystemFSpec gives 105 distinct names, 80 of them in the first four groups. SubSpec contributes five further list and binder cases. Haskell helper functions and commented experiments are excluded. These include `prop_supp_unions`, `prop_transposeListNom`, the two extra nested transpositions in runner comments and both `prop_typeable_sub` variants.

The Hspec runners select 103 distinct names. To see the two omissions, compare `src/Language/Nominal/Properties/Examples/IdealisedEUTxOSpec.hs` with `test/Language/Nominal/Examples/IdealisedEUTxOSpec.hs`. The runner never registers `prop_arbitraryChunkEqCheck` and comments out `prop_subchunksValid` as slow. Python includes both. Like the Haskell runner, Python checks `prop_chunkrefl` separately with finite and trivial validators. This gives 106 runnable cases for the 105 original names.

## Additional Python properties

The table below accounts for all 154 Python-specific checks, including the fourteen in the EUTxO group. The source suite also exercises the [example counter](EUTXO.md#idealised-eutxo-properties-with-hypothesis) and [six experiments from *Slightly Infinite Sets*](SLIGHTLY_INFINITE.md#testing) with Hypothesis. These tests import the example scripts and run separately from the installed runner. Try `python -m unittest tests.test_book_properties -v` from the source folder with the test extra installed. Read each row as a way to test the implementation against an independently stated expectation.

| Test class | Tests | What would count as a failure? |
|---|---:|---|
| `binders.BinderRecords` | 2 | A free annotation disappears when a binder moves, or opening a matched binder captures an outside reference. |
| `operations.SharedTrees` | 7 | A name used in two branches loses its identity in one of them. Sharing changes a match, a count or a lookup. Equal tuple and record labels give different dictionary keys. |
| `operations.DeepBindings` | 3 | A deep match forgets the binding distance, a replacement is captured or a rewrite changes the surrounding containers. |
| `operations.Occurrences` | 4 | A label loses a free use, a selected sort moves incorrectly, or focusing and filtering disturb order. |
| `operations.MultipleBinders` | 5 | A fresh batch aliases two names, chosen targets capture a free name, or a scope operation loses a dependency or multiplies unused declarations. |
| `operations.ConditionalRules` | 3 | A rule captures a name, descends into a replacement, or stops before or after the stated convergence budget. |
| `matching.MatchingLaws` | 4 | A match disagrees with exhaustive permutation search, dictionary insertion order affects a key, order changes a prefix answer, or removing a block breaks a cycle. |
| `matching.OrbitTableLaws` | 6 | Mapping construction, representatives, lookup, iteration, overwrite, removal, equality or result support disagree with a concrete table. |
| `programs.AssemblyLaws` | 4 | Evaluation disagrees with the integer model, normalisation leaves swaps, or a long run of exchanges captures or misidentifies a free register. |
| `programs.GraphLaws` | 3 | A connection reaches a hidden vertex, a private edge disappears or repeated use shares private endpoints. |
| `programs.LambdaLaws` | 3 | An argument is captured or a selector takes the wrong number of contractions. |
| `system_f.DeepSyntax` | 2 | Reuse of parameters changes the type or normal form, or reduction misses a redex inside a long chain of applications. |
| `system_f.LexicalScopes` | 3 | A type abstraction captures a parameter type, a shared subtype changes meaning, or a shadowed variable changes the typing or printing of a sibling. |
| `eutxo.DeepHistories` | 2 | Nested scopes leak positions to siblings or comparison loses a decision deep in a chain of rule tables. |
| `eutxo.PayloadScopes` | 3 | Regrouping or splitting loses a private reference, or a reference outside its lifetime is accepted. |
| `eutxo.VisiblePositions` | 3 | A private position leaks, endpoint order changes, or the validator sees the wrong focused context. |
| `eutxo.ValidatorDecisions` | 4 | A captured position escapes, a non-Boolean approves a spend, a failed validator loses the original cause or location, or a wrapper overlooks a changed payload. |
| `eutxo.IncrementalHistories` | 2 | Appending after failure recovers, a local is reused incorrectly, or a join misclassifies a live or shadowed reference. |
| `functions.DeepFunctions` | 3 | A long chain of wrappers changes the call, a nested capture is lost or a skipped update is evaluated. |
| `functions.FunctionActions` | 5 | A permutation acts in the wrong direction, changes a caller's callback, fails to compose or ignores a sort restriction. |
| `functions.CapturedNames` | 6 | Earlier captures disappear on partial application, declared support disagrees with explicit captures, substitution reaches arguments, nested protection fails or an orbit lookup loses a capture. |
| `functions.FunctionBinders` | 4 | A common parameter captures another name, lifting fails to recover the transformation, a private call leaks its constant or two independent scopes share a local. |
| `functions.ClosureScopes` | 9 | Rebinding a lambda loses a capture, substitution crosses a binder, a hidden local escapes, or a support declaration permits a non-injective rename. |
| `functions.FunctionArguments` | 10 | A later argument captures a callback, the library forgets which names are fresh, or an unrelated piece of code inherits permission to change. |
| `functions.SemanticSubstitution` | 3 | An update reads the wrong environment or evaluation disagrees with substitution of variable occurrences. |
| `automata.AutomataLaws` | 6 | Search gives the wrong distance, loses the equality pattern of a word or disagrees with a concrete register machine. |
| `pi.CommunicationLaws` | 3 | Enabled pairs, race outcomes, prefix counts or renaming disagree with the communication rules. |
| `pi.ScopeLaws` | 3 | A transmitted private channel stops working or two independent private channels communicate. |
| `pi_fm.TransitionLaws` | 4 | An exported name escapes its binder, input timing changes substitution, renaming loses a transition or τ differs from internal execution. |
| `pi_fm.BisimulationLaws` | 7 | An inherited action breaks transitivity, an observer confuses public and private messages, a silent step disappears or a scope changes a private exchange. |
| `logic.QuantifierLaws` | 4 | A solution set, witness, complement, renaming or nested quantifier disagrees with a finite truth table. |
| `no_lf.BindingLaws` | 6 | A round trip loses scope or sorts, renaming alters an index, free counts disagree with slot counts, substitution disagrees with indexed shifting, or a step changes type or evaluation order. |
| `no_lf.EvidenceLaws` | 3 | An open derivation uses another variable’s hypothesis, double substitution captures an argument, or transported evidence fails to verify. |
| `debruijn.IndexLaws` | 7 | Mixed sorts lose their positions, a round trip or context change alters a binding, or substitution at depth differs from the nominal result. |
| `no_core.KernelLaws` | 8 | A malformed type passes, a projection changes a type, a product binds its domain, a pattern captures a local, a trip index changes, a grade or choice spends the wrong resources, or readback captures an argument. |

For matching, the reference calculation enumerates up to 12 sort-preserving permutations on three term names and two type names. The orbit tests expand updates to all 25 ordered pairs and compare concrete answers. For scopes, the tests observe the number of declarations through `open()`. Alpha-equivalence alone cannot detect unused declarations accumulating on each round trip.

The program strategies in `nominal_sets.properties.programs` can also be used in your own tests. `assembly_cases()` supplies a program of up to eight additions or swaps followed by a return, paired with its expected integer. `graphs()` and `terms()` generate graphs and untyped lambda terms with at most seven and five leaves respectively. Arbitrary lambda terms may diverge. The selector property puts them under a free head so the correct weak-head evaluator leaves them alone.

The [automata](AUTOMATA.md) tests check two-letter languages by equality pattern and compare a pair of one-register machines against a concrete three-letter search. Source tests separately check both example recognisers on all 341 words of length at most four over four names. In the [π-calculus](PI.md), independently counted pairs and all assignments of messages to receivers check the search. The [FM example](PI_FM.md) checks both directions of a swap and the forward implication for a substitution. It also checks that public messages agree literally and private messages agree up to consistent renaming. The [query](LOGIC.md) tests add two unseen names to represent both equality and inequality outside a relation's support.

The [No example](NO_LF.md) checks substitution against a separate de Bruijn implementation. Its generators vary the binder depth and the external context references. The translation and substitution laws include ill-typed but well-scoped syntax. A separate generator wraps literals in linear programs whose complete call-by-value traces can be predicted. Higher-order composition also tests the evidence for intermediate functions.

Four new checks cover repeated fragments at different depths, repeated references under private names, selecting output names from an orbit rule and independent callbacks that undergo the same two renamings.

The generic [index translation](NO_LF.md#change-the-context) tests compare operations with changing a nominal context, using free support to predict the smallest context. In the [quantitative checker](NO_LF.md#one-ticket-two-choices), a three-bit mask independently chooses the resources of each branch. The rest of the expression uses the complement of the first mask. A well-typed pair must leave the same identities available after either choice.

## Testing deep structures

The depth properties draw a compact description, such as a repetition count and a short pattern of binders. They build the actual tree in a loop. This lets Hypothesis shrink the description and display a small counterexample even when the tree contains thousands of scopes.

```sh
python -m nominal_sets.properties operations.DeepBindings -v
python -m nominal_sets.properties operations.SharedTrees -v
python -m nominal_sets.properties functions.DeepFunctions -v
python -m nominal_sets.properties system_f.DeepSyntax -v
python -m nominal_sets.properties eutxo.DeepHistories -v
```

The [shared-tree properties](../src/nominal_sets/properties/operations.py) compare shared and independently constructed fragments. A second reference calculation multiplies the number of branches at each level to predict the free occurrence count. Try it on the [pair example](DEPTH.md#when-a-small-object-represents-a-large-tree).

In [the substitution example](CORE.md#deeply-nested-data) the reference tree uses a new name. The corresponding property varies which binders shadow earlier ones and adds a second field after each nested child. A missing restoration of the outer name then changes that field. The matching property also builds an almost identical tree in which a reference to the root instead belongs to the innermost scope. That pair must fail to unify.

The `programs`, `pi` and `pi_fm` groups also vary deep additions and swaps, graph restrictions, lambda terms, private communication and input continuations. [The base depth tests](../tests/test_depth.py) run without Hypothesis and cover error paths, cycles, shared subtrees and dictionary lookup. For the full set of checks and their limits see the [depth guide](DEPTH.md).

## Testing a Python closure

Run `python -m nominal_sets.properties functions.ClosureScopes -v` to focus on the nine [binding and substitution cases](FUNCTIONS.md#what-does-a-binder-protect). Run `python -m nominal_sets.properties functions.FunctionArguments -v` for ten tests of [callbacks supplied as data](FUNCTIONS.md#can-a-function-itself-fill-a-slot). One test puts the same dictionary in two places and its callback in a third. It checks that both references still lead to a single dictionary and all three paths reach the same callback after substitution. To exercise all 40 function properties, including callbacks, permutations and semantic substitution, use `python -m nominal_sets.properties functions -v`.

An ordinary lambda can be tested by calling it. The following property generates a list of captures and a caller's argument from the same small pool. The pool deliberately contains three different names with the same spelling. Hypothesis can shrink a list while retaining any repeated references that matter to a failure.

```pycon
>>> from hypothesis import given, strategies as st
>>> from nominal_sets import Abs, Name, abs_to_nom, nom_to_abs
>>> x, y, z = (Name("a") for _ in range(3))
>>> atom = st.sampled_from((x, y, z))
>>> @given(st.lists(atom, max_size=6), atom)
... def check_captures(xs, arg):
...     pair = lambda value: (xs, value)
...     recovered = nom_to_abs(abs_to_nom(Abs(x, pair)))
...     local, call = recovered.open()
...     expected = [local if n == x else n for n in xs]
...     assert call(arg) == (expected, arg)
...
>>> check_captures()

```

For `xs = [x, y, x]` and `arg = x`, the expected result is `([local, y, local], x)`. The list is captured before the binder opens. The argument arrives afterwards. The expected value follows directly from the list positions, so a bug in the library's renaming operation cannot also change that expectation.

The [installed properties](../src/nominal_sets/properties/functions.py) also exercise the following boundaries.

* **Filling a form in stages.** One property compares applying the callback and number in sequence with replacing two slots simultaneously. Both must agree with an ordinary Python call. Other cases put callbacks inside explicit environments and lists up to 1,600 layers deep.
* **Moving a fresh name.** A three-cycle moves a genuine capture onto a formerly safe name. The new safe name must work, and the new location of the capture must still be protected. A separate test puts the very same function in the template and in the supplied argument.
* **Recovering a binder.** A single private parameter can be rebound even for a raw lambda. Discarding another private name needs evidence that it is unused. A declaration covering just that extra name's sort can suffice.
* **Shadowing.** The same lambda can occur under nested binders and beside them. After leaving the inner scope the outer capture must be restored. Each simultaneous substitution target needs its own justification.
* **Replacing captures.** Injective renamings of declared dependencies agree with explicitly stored captures. A collision outside those dependencies is harmless. Merging two dependencies or inserting a tree requires an explicit environment.

## How the tests work

**Laws** must hold for the supplied examples. Hypothesis draws from bounded strategies so failures can shrink to readable terms and histories. Two constant System F examples run once. A passing run supplies evidence within these domains, never a proof of an unbounded law.

**Witnesses** correspond to QuickCheck's `expectFailure`. For example, replacing underneath a binder without a freshness check can capture a free name. Hypothesis must find an input exhibiting precisely the proposed failure. Each search is deterministic, has a budget of 400 examples and uses no example database. Unexpected exceptions and missing witnesses fail the test.

- **Names and labels.** Repeated draws from a small pool create genuine sharing and collisions. Distinct atoms can have the same display hint. A frozen `Labelled` record carries an observable label on an occurrence. Swaps act on names inside a label as well as on its identity. The rewrite laws reach integer fields inside records.
- **Scopes.** Haskell can evaluate the same allocation twice. Where the law compares those results, the port explicitly opens twice. A Python `Nom` remains equal to itself. The list and nested-scope laws exercise the public `Nom.collect`, `distribute` and `transpose` operations. An adapter handles the Python convention of using `None` for an absent list. Distributing a local across a list can lose sharing, so the round trip checks which elements are local and preserves free identities. Nested transposition also checks the intermediate exchange of binding depths.
- **Abstractions.** The left-label convention used in the original labelled fusion counterexample is modelled only in that test. Python's `fuse` retains both bodies. For arbitrary `Nom` pairs the test checks the opened observations up to permutation. Converting a whole scope to an `Abs` also requires a private parameter and forbids any other local from escaping. Both accepted and rejected inputs are exercised.
- **Matching.** First-use indices give an independent oracle for repeated names. A successful permutation must actually carry the source to the target. Fresh renaming is checked against both successive swaps and simultaneous substitution.
- **System F.** Raw syntax includes ill-typed applications and shadowing. A separate generator builds terms together with their expected types from the typing rules. Each trace must start at the original term, preserve the expected type at every step and be normal only at its last step. As in the Python evaluator, normalisation first checks types. The numeral laws draw indices from 0 through 16 and also check small decoded successors.
- **Histories.** The generators link outputs directly to pending inputs and build accepting validators from their contexts. Bit masks specify every subsequence independently, with one shared scope for the result. The split-opening witness requires a successful reconstruction and counts the extra endpoints left by each broken link. The observer in the commutation law is also tried with deliberately overlapping endpoints. See the [guide to the EUTxO strategies](EUTXO.md#idealised-eutxo-properties-with-hypothesis) for bounds and scope conventions.

## Write another property

Use `types()` or `terms()` to generate raw System F syntax, or `judgements()` for a term with an independently derived type. This example checks that a normal form has no free names that were absent from the input.

```pycon
>>> from hypothesis import given
>>> from nominal_sets import support
>>> from nominal_sets import system_f as f
>>> from nominal_sets.properties.system_f import judgements
>>> @given(judgements())
... def check_normal_form(judgement):
...     term, expected = judgement
...     result = f.normalise(term)
...     f.check(result, expected)
...     assert support(result) <= support(term)
...
>>> check_normal_form()

```

### Timing and correctness

Four tests exceeded a 200 ms per-example deadline in a run of 0.38.23. Hypothesis repeated the same examples in less than 14 ms each. The assertions passed both times. The log does not establish why the first runs took longer.

In 0.38.24 these four properties use `@settings(deadline=None)`. They still check the same histories, programs and closures.

| Test | What must still hold |
|---|---|
| [`test_shared_scope_recombines`](../src/nominal_sets/properties/eutxo.py) | Rejoining the two parts inside their shared scope recovers the history. |
| [`test_spending_contexts`](../src/nominal_sets/properties/eutxo.py) | Each input sees the right spending context. An incorrect datum must fail. |
| [`test_long_swaps_avoid_capture`](../src/nominal_sets/properties/programs.py) | A long series of exchanges preserves the identity of the free register. |
| [`test_additional_locals_need_support`](../src/nominal_sets/properties/functions.py) | Discarding an extra local requires evidence that the function does not depend on it. |

This change affects only the per-example time limit on these four tests. It leaves the generators, example counts, shrinking and health checks unchanged. The [test workflow](../.github/workflows/tests.yml) still limits each test job to 30 minutes.

Some EUTxO properties deliberately do substantial work per input. One splits and rejoins a history at every possible cut. Another compares both orders of composition under different observers. These tests have no per-example time limit. The four properties drawing complete blockchains also turn off Hypothesis’s slow-generation check and per-example deadline. Constructing each blockchain already validates an entire funded history. Busy runners can cross either timing threshold on identical data. All size bounds, example counts, assertions and other health checks remain in place.

The [rota property](../tests/test_book_properties.py) in 0.40.0 once took 260.67 ms on the log `[0, 3, 5, 5, 1, 4, 3, 1, 1, 1]` and 1.38 ms on replay. The two adjacent 5s break both rules. Since 0.40.1 that input runs explicitly alongside generated cases. The property builds the two transition tables once, then starts each word with empty registers. The [ordinary tests](../tests/test_shifts.py) also check that a rejection cannot affect the next word. The default Hypothesis deadline still applies to this property. A deadline measures elapsed time, which can include time spent waiting. Keep the first failure report even if replay succeeds.

If Hypothesis reports a failure, keep the smallest input as a regression. Reuse the same `Name` object for repeated occurrences. Copying the printed hints into separate constructors creates unrelated names.

## Index by QuickCheck name

The middle column uses the runner group followed by the Python class and method. A property name is sufficient to run it. `prop_chunkrefl` selects both validator cases.

### [NameSpec](https://github.com/bellissimogiorno/nominal/blob/master/src/Language/Nominal/Properties/NameSpec.hs)

| QuickCheck property | Python test | Check |
|---|---|---|
| `prop_namelabel` | `names.NameLaws.test_relabel` | Law |
| `prop_twonames` | `names.NameLaws.test_distinct_names` | Witness |
| `prop_singleswap` | `names.NameLaws.test_visible_swap` | Witness |
| `prop_freshswap` | `names.NameLaws.test_fresh_swap` | Law |
| `prop_doubleswap` | `names.NameLaws.test_swap_twice` | Law |
| `prop_doubleswap_fresh'` | `names.NameLaws.test_fresh_intermediate` | Law |
| `prop_doubleswap_fresh` | `names.NameLaws.test_fresh_intermediate_list` | Law |
| `prop_swap_symm` | `names.NameLaws.test_symmetry` | Law |

### [NameSetSpec](https://github.com/bellissimogiorno/nominal/blob/master/src/Language/Nominal/Properties/NameSetSpec.hs)

| QuickCheck property | Python test | Check |
|---|---|---|
| `prop_supp_apart` | `names.SupportLaws.test_labelled` | Law |
| `prop_supp_apart_atom` | `names.SupportLaws.test_atoms` | Law |

### [NomSpec](https://github.com/bellissimogiorno/nominal/blob/master/src/Language/Nominal/Properties/NomSpec.hs)

| QuickCheck property | Python test | Check |
|---|---|---|
| `prop_x_neq_x` | `scopes.ScopeFreshness.test_independent_observations` | Witness |
| `prop_split_scope` | `scopes.ScopeFreshness.test_split_scope` | Law |
| `prop_fresh_neq` | `scopes.ScopeFreshness.test_fresh_neq` | Law |
| `prop_fresh_neq'` | `scopes.ScopeFreshness.test_fresh_twice` | Law |
| `prop_fresh_neq''` | `scopes.ScopeFreshness.test_open_once` | Law |
| `prop_fresh_eq` | `scopes.ScopeFreshness.test_share_inside_scope` | Law |
| `prop_freshFor1` | `scopes.ScopeFreshness.test_occurs_in_pair` | Law |
| `prop_freshFor2` | `scopes.ScopeFreshness.test_fresh_for_new_name` | Law |
| `prop_transposeNomMaybe` | `scopes.ScopeTransposition.test_optional_inside` | Law |
| `prop_transposeMaybeNom` | `scopes.ScopeTransposition.test_optional_outside` | Law |
| `prop_new'` | `scopes.ScopeFreshness.test_new_default` | Law |
| `prop_not_new'` | `scopes.ScopeFreshness.test_one_fresh_is_insufficient` | Witness |
| `prop_new` | `scopes.ScopeFreshness.test_new` | Law |
| `prop_freshFor_notElem` | `scopes.ScopeFreshness.test_fresh_for_list` | Law |
| `prop_support_nom_atmlist` | `scopes.ScopeSupport.test_restrict_list` | Law |
| `prop_support_nom_nomatmlist` | `scopes.ScopeSupport.test_restrict_scope` | Law |
| `prop_freshen_apart_atmlist` | `scopes.ScopeSupport.test_freshen_list` | Law |
| `prop_freshen_apart_nom_atmlist` | `scopes.ScopeSupport.test_freshen_scope` | Law |
| `prop_freshen_apart_disjoint` | `scopes.ScopeSupport.test_freshen_disjoint` | Law |
| `prop_isTrivial_equal` | `scopes.ScopeSupport.test_triviality` | Law |
| `prop_isTrivial_sane` | `scopes.ScopeSupport.test_nontrivial_by_support` | Witness |
| `prop_isTrivial_sane'` | `scopes.ScopeSupport.test_nontrivial_by_equality` | Witness |
| `prop_transposeNomList` | `scopes.ScopeTransposition.test_list` | Law |
| `prop_transposeNomNom` | `scopes.ScopeTransposition.test_nested_scopes` | Law |

### [AbsSpec](https://github.com/bellissimogiorno/nominal/blob/master/src/Language/Nominal/Properties/AbsSpec.hs)

| QuickCheck property | Python test | Check |
|---|---|---|
| `prop_fuse` | `binders.AbstractionLaws.test_fuse` | Law |
| `prop_Abs_Conc` | `binders.AbstractionLaws.test_rebind_after_opening` | Law |
| `prop_Abs_alpha` | `binders.AbstractionLaws.test_alpha_conversion` | Law |
| `prop_Conc_Abs` | `binders.AbstractionLaws.test_open_at_original` | Law |
| `prop_Conc_Abs_swap` | `binders.AbstractionLaws.test_open_at_fresh` | Law |
| `prop_fuse_unfuse_Abs` | `binders.AbstractionLaws.test_fuse_after_unfuse` | Law |
| `prop_unfuse_fuse_Abs` | `binders.AbstractionLaws.test_unfuse_after_fuse` | Law |
| `prop_unfuse_fuse_Abs'` | `binders.AbstractionLaws.test_label_loss` | Witness |
| `prop_abs_to_nom` | `binders.AbstractionLaws.test_abs_to_nom` | Law |
| `prop_nom_to_abs` | `binders.AbstractionLaws.test_nom_to_abs` | Law |

### [SubSpec](https://github.com/bellissimogiorno/nominal/blob/master/src/Language/Nominal/Properties/SubSpec.hs)

| QuickCheck property | Python test | Check |
|---|---|---|
| `prop_sub_singleton1` | `system_f.NameSubstitution.test_substitute_source` | Law |
| `prop_sub_singleton2` | `system_f.NameSubstitution.test_substitute_destination` | Law |
| `prop_sub_abs_1` | `system_f.NameSubstitution.test_substitute_under_fresh_binder` | Law |
| `prop_sub_abs_1'` | `system_f.NameSubstitution.test_dropping_freshness_can_capture` | Witness |
| `prop_sub_abs_3` | `system_f.NameSubstitution.test_binder_shadows_source` | Law |

### [UnifySpec](https://github.com/bellissimogiorno/nominal/blob/master/src/Language/Nominal/Properties/UnifySpec.hs)

| QuickCheck property | Python test | Check |
|---|---|---|
| `prop_l_l'` | `binders.UnificationLaws.test_unification_can_fail` | Witness |
| `prop_res_res` | `binders.UnificationLaws.test_restrictions_commute` | Law |
| `prop_res_unres` | `binders.UnificationLaws.test_restrict_after_opening` | Law |
| `prop_unify_ren` | `binders.UnificationLaws.test_unifier_action` | Law |
| `prop_renId` | `binders.UnificationLaws.test_identity_extension` | Law |
| `prop_fresh_ren_atmlistlist` | `binders.UnificationLaws.test_freshen_lists` | Law |
| `prop_fresh_ren_absatmlist` | `binders.UnificationLaws.test_freshen_abstraction` | Law |

### [UtilitiesSpec](https://github.com/bellissimogiorno/nominal/blob/master/src/Language/Nominal/Properties/UtilitiesSpec.hs)

| QuickCheck property | Python test | Check |
|---|---|---|
| `prop_test_rewrite1` | `names.RewriteLaws.test_successor` | Law |
| `prop_test_rewrite2` | `names.RewriteLaws.test_successor_in_label` | Law |

### [EquivarSpec](https://github.com/bellissimogiorno/nominal/blob/master/src/Language/Nominal/Properties/EquivarSpec.hs)

| QuickCheck property | Python test | Check |
|---|---|---|
| `prop_atoms_one_orbit` | `names.OrbitLaws.test_singletons` | Law |
| `prop_atomssq_orbit` | `names.OrbitLaws.test_pairs` | Law |

### [SystemFSpec](https://github.com/bellissimogiorno/nominal/blob/master/src/Language/Nominal/Properties/Examples/SystemFSpec.hs)

| QuickCheck property | Python test | Check |
|---|---|---|
| `prop_untypeable` | `system_f.TypingAndReduction.test_identity_requires_a_type_argument` | Law |
| `prop_sub_id_typevar'` | `system_f.SystemFSubstitution.test_type_identity_in_type` | Law |
| `prop_sub_id_termvar` | `system_f.SystemFSubstitution.test_term_identity_in_term` | Law |
| `prop_sub_id_typevar` | `system_f.SystemFSubstitution.test_type_identity_in_term` | Law |
| `prop_sub_fresh_typevar'` | `system_f.SystemFSubstitution.test_fresh_type_in_type` | Law |
| `prop_sub_fresh_typevar` | `system_f.SystemFSubstitution.test_fresh_type_in_term` | Law |
| `prop_sub_fresh_termvar` | `system_f.SystemFSubstitution.test_fresh_term_in_term` | Law |
| `prop_sub_perm_typevar'` | `system_f.SystemFSubstitution.test_type_renaming_in_type` | Law |
| `prop_sub_perm_typevar''` | `system_f.SystemFSubstitution.test_type_renaming_in_term` | Law |
| `prop_sub_perm_termvar` | `system_f.SystemFSubstitution.test_term_renaming_in_term` | Law |
| `prop_typeable_nf` | `system_f.TypingAndReduction.test_typed_terms_normalise` | Law |
| `prop_nf_typeable` | `system_f.TypingAndReduction.test_normalisable_terms_have_types` | Law |
| `prop_type_soundness` | `system_f.TypingAndReduction.test_reduction_preserves_types` | Law |
| `prop_all_typeable` | `system_f.TypingAndReduction.test_some_terms_have_no_type` | Witness |
| `prop_id_type_unchanged` | `system_f.TypingAndReduction.test_identity_preserves_type` | Law |
| `prop_app_id` | `system_f.TypingAndReduction.test_identity_preserves_normal_form` | Law |
| `prop_typeof_zero` | `system_f.ChurchNumerals.test_zero_has_type_nat` | Law |
| `prop_church_numerals0` | `system_f.ChurchNumerals.test_successor_is_nonzero` | Law |
| `prop_church_numerals1` | `system_f.ChurchNumerals.test_successor_differs_from_predecessor` | Law |
| `prop_church_numerals_type` | `system_f.ChurchNumerals.test_numerals_have_type_nat` | Law |

### [IdealisedEUTxOSpec](https://github.com/bellissimogiorno/nominal/blob/master/src/Language/Nominal/Properties/Examples/IdealisedEUTxOSpec.hs)

| QuickCheck property | Python test | Check |
|---|---|---|
| `prop_arbitraryChunkIsValid` | `eutxo.GeneratedValues.test_chunk_valid` | Law |
| `prop_arbitraryChunkIsValid'` | `eutxo.GeneratedValues.test_chunk_reconstruction` | Law |
| `prop_arbitraryChunkEqCheck` | `eutxo.GeneratedValues.test_chunk_equality` | Law |
| `prop_notEveryChunkBlockchain` | `eutxo.Counterexamples.test_open_chunk_exists` | Witness |
| `prop_arbitraryTxIsValid` | `eutxo.GeneratedValues.test_transaction_valid` | Law |
| `prop_arbitraryBlockchainIsValid` | `eutxo.GeneratedValues.test_blockchain_valid` | Law |
| `prop_blockchainToChunkAndBack` | `eutxo.GeneratedValues.test_blockchain_round_trip` | Law |
| `prop_blockchainHasNoUTxIs` | `eutxo.GeneratedValues.test_no_dangling_inputs` | Law |
| `prop_chunkrefl` | `eutxo.GeneratedValues.test_reflexivity_finite` | Law |
| `prop_chunkrefl` | `eutxo.GeneratedValues.test_reflexivity_trivial` | Law |
| `prop_chunkneq` | `eutxo.Counterexamples.test_distinct_chunks_exist` | Witness |
| `prop_emptyIsPrefix` | `eutxo.ScopeAndComposition.test_empty_prefix` | Law |
| `prop_chunkTail_is_chunk` | `eutxo.ScopeAndComposition.test_tail_valid` | Law |
| `prop_chunkTail_is_prefix` | `eutxo.ScopeAndComposition.test_tail_prefix` | Law |
| `prop_chunkTail_is_prefix_gotcha` | `eutxo.Counterexamples.test_forgotten_scope_loses_prefix` | Witness |
| `prop_warningNotChunkTail_is_not_chunk` | `eutxo.Counterexamples.test_raw_tail_loses_internal_links` | Witness |
| `prop_underbinding` | `eutxo.Counterexamples.test_underbinding` | Witness |
| `prop_overbinding` | `eutxo.Counterexamples.test_overbinding` | Witness |
| `prop_chunkHead_chunkTail_recombine` | `eutxo.Counterexamples.test_separate_openings_lose_sharing` | Witness |
| `prop_chunkHdTl_recombine` | `eutxo.ScopeAndComposition.test_shared_scope_recombines` | Law |
| `prop_reverseIsNotValid` | `eutxo.Counterexamples.test_reversal_can_fail` | Witness |
| `prop_subchunksValid` | `eutxo.ScopeAndComposition.test_subsequences` | Law |
| `prop_apart_is_valid_tx` | `eutxo.ScopeAndComposition.test_apart_transactions` | Law |
| `prop_apart_is_valid_ch` | `eutxo.ScopeAndComposition.test_apart_chunks` | Law |
| `prop_chunk_apart_commutes` | `eutxo.ScopeAndComposition.test_apart_commute_observationally` | Law |
| `prop_validity_fresh` | `eutxo.ScopeAndComposition.test_validity_fresh` | Law |


## Source checks

From the unpacked project root, install the test extra and run the suite. Discovery runs the standalone scripts, checks their imports, and exercises the guides and module docstrings. To check only the scripts, use `python -m unittest tests.test_examples -v`.

```sh
python -m pip install -e ".[test]"
python -m unittest discover -v
python -m pip check
```

The [CI workflow](../.github/workflows/tests.yml) targets CPython 3.10 through 3.15 on each of Linux, macOS and Windows. It tests the wheel without dependencies and a separate installation of the source distribution with the test extra. The base run skips the optional property suite. Run `python benchmarks/audit.py` to measure scope sizes, validation work, tree rebuilding, memory use and validator display size in your own environment.

The tests compare the normality predicate with a single reduction step on 161 generated well-typed System F terms. They also include all 9,361 pairs of canonical single-scope name lists of equal length up to four, 128 generated mixed-sort terms and all permutations of a four-name set. Other cases exercise nested shadowing, capture, sharing and the examples.

The EUTxO tests include all 820 histories of up to three transactions on two positions, each of which can be absent, an input or an output in each transaction. The 146 valid histories are checked at all 527 cuts.

---

[Guide index](README.md) · [All short exercises](../examples/README.md#choose-a-script) · [Project home](../README.md)
