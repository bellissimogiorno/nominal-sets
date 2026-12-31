# Change log

## 0.38.24

* [Who manages whom?](docs/ALIASES.md#where-did-this-example-come-from) now follows the same name from the original ONNX model to the faulty one. The [loop lesson](docs/LOOP.md) shows the reported results for inputs 2, 1 and 0. It distinguishes the example’s correct rename from the contributor’s correction to the proposal. You can also open this lesson with `python3 -m examples 19 --shell`.
* Four [Hypothesis checks](docs/PROPERTIES.md#timing-and-correctness) now test correctness without a per-example time limit. This leaves the test inputs, assertions, other health checks and CI job timeout unchanged.
* The library API, SQL comparison rules and dependencies are unchanged.

## 0.38.23

* [Who manages whom?](docs/ALIASES.md#where-did-this-example-come-from) now ends with the ONNX bug that inspired the SQL puzzle. Both the walkthrough and the terminal demonstration show how a reference can keep its spelling while changing its source. Try the [loop lesson](docs/LOOP.md) with the inputs from the original report.
* The installed library, SQL checker and dependencies are unchanged.

## 0.38.22

* Direct lesson scripts now start the runner beside them even if Python has imported a different `examples` package. The catalogue, [interactive lessons](examples/README.md) and later imports share the same module and data.
* [Who manages whom?](docs/ALIASES.md) distinguishes an unsupported change of join type from a changed reference and an unfulfilled rename. All three exceptions are available at the prompt.
* Each direct test script loads the [local test runner](tests/_direct.py) by path. The [SQL tests](tests/test_aliases.py) check which lesson and checker they ran. Incomplete copies can no longer pass by importing those packages from a second checkout.
* The installed library, SQL comparison rules and dependencies are unchanged.

## 0.38.21

* [Who manages whom?](docs/ALIASES.md) now explains which ID is missing in the faulty output. Change one field in a two-person reporting structure to expose a reversed join. Use `print(explain("bbba"))` to see which read still needs fixing.
* The [SQL example](optional/bindingcheck/SQL-LIMITS.md) requires `AS` for the output labels `MATCH`, `GLOB` and `REGEXP`. Its guide distinguishes explicit labels from generated column names and preserves the lesson’s variables.
* The SQL lesson and the source test runner detect a checker already loaded from a different checkout. The [lesson tests](tests/test_aliases.py) compare 1,200 possible results with a direct left join and, when available, SQLite.
* The installed library API and dependencies are unchanged.

## 0.38.20

* Try the twentieth lesson, [Who manages whom?](docs/ALIASES.md). The source includes a small SQL binding checker and examples of how to use it in tests. The installed library and its dependencies are unchanged.

## 0.38.19

* In the [private reply](docs/PI.md) and [listener](docs/PI_FM.md) lessons, change the server’s reply and check which mailbox receives each message. The exercises distinguish a real exchange from a program that always returns the expected answer.
* The [optional ONNX helper](optional/onnx_loop/README.md) checks both branches, ports, input order and the Boolean branch choice before evaluation. The binding comparison still works without running a model.
* The [property runner](docs/PROPERTIES.md) catches incomplete or duplicated groups and discovery errors before filtering. Source checks report unexpected skips and refuse a preloaded test package from another checkout.
* The [distribution checks](tools/artifacts.py) compare package keywords and classifiers with the project and reject conflicting publication details. The public library API and installation requirements are unchanged.

## 0.38.18

* In the [assembly](docs/PROGRAMS.md#assembly) and [System F](docs/SYSTEM_F.md) lessons, check which instructions produced the answer. Try two registers with the same label and addition with two as yet unknown numbers.
* The [optional ONNX exercise](optional/onnx_loop/README.md) checks how the loop stops before running its four examples. It also checks the type of the answer before converting it to a Python number.
* The [property runner](docs/PROPERTIES.md) reports empty groups and skipped tests. Direct property files stop if Python has already imported an unrelated copy. The public library API and installation requirements are unchanged.

## 0.38.17

* In [Which 2 stops the loop?](docs/LOOP.md), check that the names really changed as requested and that each use still reads the right definition. The [ONNX extension](optional/onnx_loop/README.md) now tests what happens when a loop returns its old value.
* Repeat guide expressions after the short exercises for the ledger, process and proof examples without losing their original variables. A lesson now restarts with the local source if Python already imported an unrelated copy.
* Stop a source test run if Python already loaded a different copy of the library. Check the package summary and metadata version when reviewing a build. The library code and installation requirements are unchanged.

## 0.38.16

* Try choosing names for a [private scope](docs/CORE.md#work-with-multiple-local-names). See why declaration order matters when opening two equal scopes. Distinguish [a printed index from a typed term](docs/NO_LF.md) and check the value as well as its type.
* When a different copy of Nominal Sets hides a matching installation, direct lessons now use the source beside the script. The [runner](examples/__main__.py) tells you where to run its next command when launched from another folder.
* Strengthen the [optional ONNX checks](optional/onnx_loop/README.md) with changes at other input positions in the graph. The library and its installation requirements are unchanged.

## 0.38.15

* Repeat the [function examples](docs/FUNCTIONS.md) after changing a name at the prompt. Compare a changing global with a sender stored in a closure. Recount [booking patterns](docs/SLIGHTLY_INFINITE.md#intervals) without exhausting the sample.
* See why [graph labels](docs/PROGRAMS.md#graphs-with-private-vertices) such as `1` and `True` need careful comparison. Distinguish constants from indices in the [No example](docs/NO_LF.md). The [counter example](docs/EUTXO.md) now requires a plain string for its action.
* Find the exact section in shared guides from the lesson output. Get [ONNX experiment help](optional/onnx_loop/README.md) before installing its dependencies. The library code and its dependencies are unchanged.

## 0.38.14

* Find all nineteen case studies in the [guide index](docs/README.md). The long guides and reference notes have moved from the top level into `docs/`. Keep using the same [lesson commands](examples/README.md#run-your-first-example).
* Follow concrete inputs through each lesson before meeting the terminology. Each script now prints the path to its guide. The [short exercises](examples/README.md#try-the-experiments) run in the lesson prompts.
* Check the guide index, packaged documentation, help links and transcripts in the source test suite. The library interface and dependencies are unchanged.

## 0.38.13

* Start [Which 2 stops the loop?](docs/LOOP.md) with two ordinary Python functions. Follow the same input through the lesson, its interactive repair and the [optional ONNX model](optional/onnx_loop/README.md).
* Check the loop test’s structure before supplying numbers. The lesson reserves `i` for the pass number. Add tests for the opening functions, ambiguous names, graph outputs, sibling scopes and the optional trip count. The library API and installation requirements are unchanged.

## 0.38.12

* Try the nineteenth case study, [Which 2 stops the loop?](docs/LOOP.md). Run `python -m examples loop --shell` from the source folder to catch and repair a changed reference using `alpha_eq`. All 19 lessons run offline with Python alone.
* Repeat the experiment on real graphs in the [optional ONNX extension](optional/onnx_loop/README.md). The adapter and its tests ship with the source. The library API and installation requirements are unchanged.

## 0.38.11

* Build smaller [structural keys](docs/CORE.md#equality-permutations-and-unification) for data with many distinct free names. Each fixed name now sits directly in the entry for its parent. Recompute stored `alpha_key` and `orbit_key` results after upgrading.
* Reuse completed hashes when visiting shared syntax. The [benchmark](benchmarks/audit.py) reports time and peak memory for large dictionaries, shared trees and tuples.

## 0.38.10

* **Adding fields to a binder or a name?** Subclassing `Name`, `Abs`, `Nom`, `debruijn.Index` or `debruijn.Scope` now raises `TypeError`. [Wrap the value in a frozen record](docs/CORE.md#annotate-and-inspect-a-binder) so traversal preserves every field.
* **Matching a binder?** Positional patterns such as `case Abs(x, body):` now raise `TypeError`. Match `case Abs() as term:` and call `term.open()` once to get a fresh parameter together with its body. Use the same approach for `Nom`.
* Fix [π-calculus bisimulation](docs/PI_FM.md#comparing-behaviours) for inherited actions. A different class name or a custom equality method can no longer make the comparison shortcuts contradict the transition rules.
* Fix dictionary lookups when a [syntax record](docs/DEPTH.md) contains a tuple that compares equal to another hashable value. Deep and shared tuples still use an iterative traversal.

## 0.38.9

* Start from a checkout, a GitHub source download or an installed package. The [contributor guide](CONTRIBUTING.md) explains how to report an example, propose a change and check the distributions.
* Link interactive exercises to their starting points. Explain how to inspect a binder with Python pattern matching and how to compare data when reconnecting a transaction history.

## 0.38.8

* Reduce peak memory when normalising nested calls in [No](docs/NO_LF.md). The normaliser discards each pending call before visiting its argument. The [audit script](benchmarks/audit.py) now measures the case that regressed in 0.38.7.

## 0.38.7

* Keep distinct frozen record types separate in matching and rewriting, even when their metaclass compares the classes equal or makes them unhashable. Recompute in-memory structural keys after upgrading.
* Reuse unchanged syntax in the No normaliser. Normalising a swap-free assembly program now takes constant auxiliary space.
* Give directly launched lessons the same source and follow-up instructions as the catalogue. Distinguish private outputs from inputs in the π-calculus lesson and reject text masquerading as a de Bruijn index in the No lesson.
* Align the module and script property runners. Validate each wheel member against its recorded hash and the source using the same bytes.

## 0.38.6

* Fix a scope error in [No pattern abstraction](src/nominal_sets/no_core.py). If a sequence supplied different names on a second pass, the result could leave a checked name free. Abstraction now reads each input once and binds exactly the names it checked.

## 0.38.5

* Identify the project as a Python port of Murdoch J. Gabbay’s [Nominal Haskell](https://github.com/bellissimogiorno/nominal) in the introduction, installed documentation and package description.
* Make the sequential cases of the labelled π-calculus easier to follow. See [the implementation](src/nominal_sets/pi_fm.py) and [the guide](docs/PI_FM.md).
* Let each assembly operand read its own value, iterate through ledger endpoints, and spell out the constructors in graph and No syntax. Test that a saved traceback releases suspended tree visitors.

## 0.38.4

* Start any major section of [Functions](docs/FUNCTIONS.md) or the [No guide](docs/NO_LF.md) at a fresh Python prompt. The documentation tests now start those sections independently.
* Avoid a temporary tuple for each fixed name in a structural key. A rule returning one movable name now returns the corresponding input directly. Recompute in-memory keys when changing versions.
* Fix dictionary lookups when two equal syntax records carry a plain tuple and a named tuple with the same values.
* Avoid repeatedly trying occupied suffixes in the System F printer. A spelling freed by leaving a binder is still available to the next variable.
* Reuse unchanged projections when normalising No expressions. In the labelled π-calculus, leave guarded continuations alone until an action needs them.

## 0.38.3

* Report blocked web requests and restricted redirects as warnings in the external link check. Missing pages and other failed checks still fail the workflow. Both the [summary and JSON report](docs/EXTERNAL_LINKS.md#how-to-interpret-a-result) distinguish warnings from failures.
* Run any test file directly for an explanation, progress and a result. Use `--help`, `--list`, `-v` or `-k TEXT` to explore the tests. A missing optional dependency or empty selection gives an actionable message.
* Run `python tools/run_suite.py` from a checkout without installing the library. The release checker continues to test the two installed distributions in isolation. All sixteen property groups support direct execution.

* Construct a permutation directly from the checked mapping. Completing a partial permutation and substituting through a callback still take private snapshots.
* In No, push the parameter name in one place when converting binders in either direction. Skip context validation for the empty tuple. The quantitative checker uses the product shapes it has already validated.
* Return a Python callback's result directly when there are no renamings to undo. In assembly, reuse an operand when no swap affects its register.
* Simplify the System F reduction loop and the search for matching π-calculus listeners. Some invalid arguments now give a single error describing the required fields together.

* Share the traversal for type checking and constructing proofs in No. Its quantitative checker now reads the entries of a context even when the mapping reports a false truth value.
* When head reduction in No or the untyped lambda calculus reveals an unchanged series of calls, reuse those calls. A Python closure with a single group of captures now passes them directly.
* Opening a scope with no declarations reuses the identity permutation. Each opening still copies mutable containers. Permutations check fixed points before discarding them.
* Build each automaton transition in one table operation. An invalid target can now be diagnosed before a duplicate rule. The immutable attribute `ValFin.exception_patterns` is a frozen field, so assignments now raise `FrozenInstanceError`.

* When storing an orbit rule, reuse the index that already records where each free name first appears. Keep that index only for the duration of the write.
* Share the mapping check for permutations and substitutions. When closing a partial permutation, validate its sorts once. Renaming a function’s declared dependencies now checks just the new names against their original sorts.
* Use one traversal for converting, counting and substituting de Bruijn indices. A single variable needs no traversal stack. A closed argument needs no cache of lifted copies. In No, rebuild a pair or a dependent type directly from the normal forms of its children.
* Avoid constructing a generator for each automaton state. Reuse the transaction record check for chunks and the current syntax node when rebuilding a System F reduction. Keep the same order of possible communications when exploring π-calculus processes.

* Use one table of live spellings when printing System F. When many different variables share a hint such as `x`, the printer remembers where to look for the next available suffix. A type error uses consistent spellings on both sides.
* Skip repeat counts when finding [free names](docs/DEPTH.md#when-a-small-object-represents-a-large-tree). Exact occurrence counts still account for every path. Share the copy rule for names and opaque callbacks.
* Keep the parent application in the [No evaluator](src/nominal_sets/no_lf.py) and use it to rebuild the changed side. A lifted Python function uses standard partial application.
* Prepare both transaction fragments as ordered batches before joining them. Reuse the scope’s own mapping operation when validating a private transaction list.
* Show the same commands for trying lessons in the installed help and when an example option is given to the library.

* Apply a permutation to one name by looking it up directly. A substitution on one bare name still checks all its arguments. Rebuild a frozen record by supplying its stored fields to the constructor once.
* Share results for repeated uses of the same callback in one scope. Check a function’s declared dependencies when they change. Keep each private opening independent.
* Check the representation of de Bruijn syntax in one traversal. In No, keep pending projections and arguments directly during normalisation. The benchmark now measures both cases.
* Check transaction records as ordered batches and collect just the side of the ledger requested. During a parallel π-calculus step, look for listeners only once there is a sender.

* Share the call loop for Python functions and closures. Answer freshness questions directly and keep the stricter per-name check when [distributing private data](docs/FUNCTIONS.md#can-i-discard-a-scope-if-a-callback-is-opaque). Release the temporary comparison keys before constructing a matching permutation.
* Record the path to a reducible System F expression using its existing syntax nodes. Reuse unchanged applications after a reduction in No and the untyped lambda calculus. The [benchmark](benchmarks/audit.py) measures peak memory on 10,000 nested calls.
* Exchange register contents directly when [running assembly](docs/PROGRAMS.md#assembly). Use checked issue and spend numbers when splitting a transaction history or taking its newest transaction.

* Build structural keys directly in first-use order. The [benchmark](benchmarks/audit.py) measures two 20,000-field dictionaries and memory use when hashing a shared type. Syntax hashing reads each field only when needed.
* Separate bare-name substitution from custom variable recognition. Translate a whole run of lambda binders in No and visit parallel processes in left-to-right order without stacking both branches. Pass matched ledger positions directly to the scope or set that needs them.

* Use one stack to drive child visits throughout the library. This avoids reference cycles that could keep a user callback alive after a graph fold. Hash a shared syntax node once and reuse the result before scheduling another visit.
* Keep one stack of unfinished parents when translating between No’s names and indices. Reuse checked transaction links when reversing a history or listing its boundary. Handle stopped and active π-calculus processes in the same order for single steps and complete executions.

* Read each record’s fields in one place, handle names directly and release temporary comparison data when the walk ends. See the [guide to deep and shared data](docs/DEPTH.md).
* Track type binders separately in System F. Translate both directions of No’s linear calculus with one traversal and reuse identical children of an application.
* Keep [π-calculus](docs/PI.md) searches as ordered rows until an outcome is returned. Reuse name information when comparing labelled processes and collecting graph vertices. Share word prefixes in automaton searches.
* Check the spending context once for a run of constant decision tables in a transaction. Each stored datum still gets checked. The [benchmark](benchmarks/audit.py) counts the contexts constructed for different validators.

* Simplify scope handling across the core, de Bruijn translation and System F. Reuse the children already visited when a rewrite leaves a record unchanged. Count repeated references without allocating a new pair for each copy.
* Check shared System F annotations once per type check. Restore a shadowed free variable when leaving its binder. Avoid rebuilding unchanged calls when a lambda term is already in weak head normal form.
* Open a ledger fragment once when reading its unresolved inputs or unspent outputs. Keep the shared scope around both sides when reading the complete boundary.
* Count [repeated branches](docs/DEPTH.md#when-a-small-object-represents-a-large-tree) once with their multiplicity. Compare [orbit rules](docs/CORE.md#rules-that-work-for-any-fresh-names) by pattern and input position.
* Reuse renamings across [Python callbacks](docs/FUNCTIONS.md) while keeping each call and its captures independent.
* Share the nominal traversal with [de Bruijn translation](docs/NO_LF.md#change-the-context) and use the same evaluation step for No terms and their proofs.
* Simplify checkpoint checks, stock transfers and rota search in the [book lessons](docs/SLIGHTLY_INFINITE.md). Reject unordered parcel scans.

* Reuse [shared subtrees](docs/CORE.md#reuse-a-subtree) when renaming, comparing and substituting. Count all paths to a free variable without expanding each path. The internal format of structural keys has changed. Recompute keys from their values.
* Check shared System F terms within each scope, evaluate register instructions in one pass and avoid copying the argument at each identity application. The [depth guide](docs/DEPTH.md) describes the remaining limits.
* Reduce repeated work in transaction validation, graph overlays, private communication and room booking checks. The [property suite](docs/PROPERTIES.md#testing-deep-structures) includes four additional laws for shared data.

* Fill a template with a Python callback, supply the remaining arguments in stages and release unused private names. The [ticket exercise](docs/FUNCTIONS.md#can-a-function-itself-fill-a-slot) shows which names belong to the callback. Ten [generated tests](docs/PROPERTIES.md#testing-a-python-closure) cover this distinction.
* Keep multiple sort declarations together. Share renamings among callbacks in the same scope and discard obsolete intermediate renamings during staged substitution.
* Reject cycles introduced while rewriting and ambiguous orbit rules.
* Run individual lesson files with `--help` or `--shell`. The [catalogue](examples/README.md) includes the commands and expected answers.
* Check that a history preserves order and repeated spends, and that a counter update retains its validation rule. See [the ledger guide](docs/EUTXO.md).
* Explore [six lessons](docs/SLIGHTLY_INFINITE.md) based on the 3 July 2025 draft of Mikołaj Bojańczyk’s *Slightly Infinite Sets*. Check a return trail, plan stock transfers and compare room bookings. Compare the two shift rules, try distinct colours in a rotating signal and match partially overlapping parcel scans. Run each one at an interactive prompt or check the [source properties](tests/test_book_properties.py) with Hypothesis.
* The release workflow checks both distributions, uses fixed revisions of the GitHub actions and checks the build download against GitHub’s digest. The [distribution checker](tools/artifacts.py) also reviews generated build settings and dependencies.
* [Check external links](docs/EXTERNAL_LINKS.md) in a separate GitHub Actions run. Each push to `main` checks the 48 outstanding URLs. A manual run can check all 100. Both the Markdown and JSON reports are available even when links need review.
* Check the original counting convention in [the No guide](docs/NO_LF.md), compare [the two evaluators](docs/PROGRAMS.md#how-much-evaluation-is-enough) and locate [versioned Haskell sources](docs/COMPARISON.md#reading-the-haskell-sources).
* Follow each [experiment](examples/README.md) to its script, library code and primary sources. The Python docstrings link back to the guides. The [ledger guide](docs/EUTXO.md) explains where the paper and the Haskell example differ.
* Check your setup with `python -m nominal_sets --version`. Direct examples use the adjacent source if the installed version is missing or differs from the examples.
* Pass a sequence of hints to `Nom.fresh_many`. For a single string use `Nom.fresh`, or wrap the string in a list to request a one-element tuple.
* Create distinct names, bind one or many, inspect free names and substitute into nested Python data without capture.
* Compare terms up to bound renaming, find consistent permutations and build tables with one rule per orbit.
* Retain earlier captures in partial applications and validate declared dependencies of transaction validators.
* Use Python lambdas, functions with declared support and closures with explicit captures. Deep copies preserve the identities of code and validator functions.
* Run `python -m examples --list` from a checkout with no installation. Explore eighteen standalone examples, including System F, Idealised EUTxO and two presentations of the π-calculus.
* Use `nominal_sets.debruijn` to exchange ordered abstractions with indices and perform weakening, strengthening and substitution beneath newer declarations. Count free occurrences with `free_counts`.
* Follow the [No case study](docs/NO_LF.md) from the Rust source to dependent products, substitution into typing proofs, checked resource use in alternatives, pattern abstraction and normalisation by evaluation.
* Exercise 105 distinct QuickCheck property names and additional Python-specific laws using the optional Hypothesis suite.
* Traverse deeply nested binders with an explicit stack. See [depth limits](docs/DEPTH.md) for the boundaries of that guarantee.
* Check the wheel and source archive on a six-version, three-platform CI matrix. Each job checks the interpreter, platform and both archive hashes.
* Start with an editable trip in a dictionary. Use `python -m examples --shell` to change it without an installation, or `python -m nominal_sets` for guidance from an installed copy. Follow `python -m examples untyped_lambda` from a Python function to its syntax tree. Add `--shell` to any of the eighteen lessons to keep its actual objects ready at a Python prompt. The [experiments](examples/README.md#try-the-experiments) give you concrete predictions to test.
