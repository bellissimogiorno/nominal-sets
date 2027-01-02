# Change log

## 0.40.18

* The [help command](README.md#try-it-in-python) checks the whole command before printing a version. The demo also runs when you open its Python file directly from the source tree.
* [Lesson commands](examples/README.md#if-a-command-fails) keep the selected Python and its import settings. In isolated mode they use the catalogue by file path. Copied lessons explain which source files need to stay together.
* The mathematical library, lesson calculations and dependencies are unchanged.

## 0.40.17

* [Installing and running the first program](README.md#install-for-your-own-code) now covers new and existing environments, upgrades and the exact command for each setup. The [PyPI description](PYPI.md) explains how to install the version on the page.
* The installed command keeps `-I` for isolated installations. Lesson suggestions use the selected Python interpreter. Recovery instructions put commands on separate lines. [Copied lessons](examples/README.md#reuse-a-lesson-in-your-own-project) explain when the full source is needed.
* The [π-calculus guide](docs/PI_FM.md) displays the residual as a pair under a binder. The mathematical library, dependencies and lesson calculations are unchanged.

## 0.40.16

* The [README](README.md) starts with a complete program and separates the installed demo, the source lessons and the handover. The [PyPI examples](PYPI.md) can be copied into separate files. Tests run the programs and compare their output with the printed answers.
* [Testing an installation](README.md#test-the-package) now keeps the installed wheel in place when adding Hypothesis. The library, dependencies and lesson code are unchanged from 0.40.15.

## 0.40.15

* The [README](README.md) introduces names, binding and scope through a round trip. The [PyPI description](PYPI.md) explains how to get the source for all 20 interactive case studies. The library, examples and dependencies are unchanged from 0.40.14.

## 0.40.14

* The installation examples now use the 0.40.14 wheel. This release identifies the updated maintainer tools. Library code, dependencies, tests, workflows and examples are unchanged from 0.40.13.

## 0.40.13

* This version makes the release easier to track. The wheel installation examples identify 0.40.13. The library code, dependencies, tests and examples are unchanged from 0.40.12.

## 0.40.12

* Repeated calls to [inverse()](docs/DEPTH.md#consecutive-binders-and-callbacks) can follow the cached pair directly. Keeping either direction preserves both tables. Releasing the pair still frees both wrappers without a reference cycle.
* A point lookup on a renamed function now keeps its partial answers separate from the completed inverse. A nested request for the inverse can finish during the lookup without losing the completed table.

## 0.40.11

* [Undoing renamings](docs/DEPTH.md#consecutive-binders-and-callbacks) can remove complete cycles from one group of pending moves without combining two large independent groups. Earlier versions of the function keep their original behaviour.
* When a callback needs just two entries from a long cycle, the [inverse lookup](docs/DEPTH.md#consecutive-binders-and-callbacks) can remember both. Repeated requests for those entries reuse the answers. A third distinct request in a long cycle or an explicit call to `inverse()` can build the full reverse table.

## 0.40.10

* [Calling a renamed function](docs/DEPTH.md#consecutive-binders-and-callbacks) can follow the names in a small argument or result through pending moves. A larger traversal or repeated use can pay for a single shared table. Containers and records still pass through one walk in each direction.
* [Inverse permutations](docs/FUNCTIONS.md#start-with-an-ordinary-lambda) can remember one queried edge in a long cycle. Asking for a full inverse shares the two directions without a reference cycle. Swaps need no separate reverse table.

## 0.40.9

* [Renaming a callback](docs/DEPTH.md#consecutive-binders-and-callbacks) combines pending moves in one working table. Calling the function between swaps also releases obsolete inverse pairs without waiting for cyclic garbage collection on CPython.
* Freshening a sequence of small scopes can scan their bodies directly. A more complex child resumes the ordinary walk in first-use order. Freshness checks on individual opaque callbacks use their recorded exclusions.
* A malformed `Permutation` subclass now fails validation consistently for individual names, whole structures, inverses and `without_block`. An inverse may reuse the original permutation if it undoes itself. The iteration order of its read-only mapping can differ from earlier versions.

## 0.40.8

* [Open several layers at once](docs/CORE.md#open-several-layers-at-once) with `open_prefix(term)`. Use `layers=2` to stop after the first two binders. You can mix `Abs` with `Nom`, keep unused parameters and open the remaining body later.
* [Repeated renamings](docs/DEPTH.md#consecutive-binders-and-callbacks) now combine pending moves on Python functions in stages. Uniform renaming also rebuilds long runs of binders with a smaller stack.
* [Inspect a real ONNX loop](optional/onnx_loop/README.md#which-inputs-do-the-nodes-use) to see which version reads an extra input. The extension stays in the source distribution. Nominal Sets and all 20 lessons remain independent of ONNX.

## 0.40.7

* [Batch renamings](docs/CORE.md#batch-renamings) with `Permutation.from_swaps(pairs)` or `Permutation.compose(steps)`. Both read an ordered stream once. Call `apply` on the combined permutation to traverse your data once.
* `p.then(q)` now combines validated permutations directly. It can reuse an immutable operand when the other is the identity. Pass a `Permutation` for each operand. An unrelated object with a `mapping` attribute now raises `TypeError`.
* [Opening scopes](docs/DEPTH.md#repeated-renamings) prepares reverse moves only when a callback needs them. `Nom.transpose()` opens both layers in one traversal, including when an inner declaration shadows an outer one. Custom record constructors see the final renamed fields in this traversal.

## 0.40.6

* [Freshening and support](docs/DEPTH.md#sharing-a-body-between-different-scopes) can collect visible names directly from small scopes. If two branches share a body, the walker checks which names are still bound before it reuses work.
* Shared graphs release traversal data as soon as the last path has been counted. Repeated declarations can share their set of relevant names, even across intervening containers.
* During a filtered query on a shared graph, opaque callbacks share at most two rows of possible uses. Each callback keeps its own freshness guarantees. The query never calls the callback.

## 0.40.5

* [Counting free names](docs/DEPTH.md#sharing-a-body-between-different-scopes) now skips hidden uses as it goes. A repeated pair needs just its local multiplier on the stack. When different scopes share a large branch, the walker can count paths through it and recover the first visible use of each name.
* [Automata](docs/AUTOMATA.md) build register patterns and enumerate the possible next letters with fewer temporary objects. A state now rejects an object that reports a different Python class to impersonate a name.
* The [System F printer](docs/SYSTEM_F.md) remembers which suffix a binder actually released. Sibling binders can reuse that spelling without searching again through an occupied series of numbered names.

## 0.40.4

* [Counting free names](docs/DEPTH.md#sharing-a-body-between-different-scopes) on heavily shared data now limits the size of saved name tables. A branch shared under different binders can contribute through different paths. Counts still include every free use and freshening keeps first-use order.
* Alpha and orbit keys now use a dedicated stack for numbering rows. A repeated field reuses the previous result. Lists of fields inside binders use the same walk at every width. A user-supplied rewrite still visits individual occurrences.
* Freshening and support can skip the single local name of a small abstraction directly.

## 0.40.3

* [Freshening](docs/CORE.md#give-a-value-fresh-names) now reads small nested lists and tuples inside a binder in one short pass. If many scopes share a longer list, the traversal can reuse its free names. Every occurrence still counts, even when two fields refer to the same object.
* [Deep and shared data](docs/DEPTH.md) need fewer intermediate results. Counting a growing branch under two scopes no longer saves a separate copy of every prefix. Hashing a repeated pair combines its two child hashes directly.
* When two separate binders declare the same names over the same body in one scope, alpha and orbit keys can reuse the completed branch. Repeating this pattern at every level used to double the work with each level.
* Orbit rules and permutations can return lists and tuples of names directly. Results preserve their order, repeated names and fixed sorts. Changing a returned list leaves the rule intact.

## 0.40.2

* [Freshening](docs/CORE.md#give-a-value-fresh-names) and counting free names take fewer steps for flat scopes and lists of names. A chain of repeated references needs just one running count. For example, if `pair = (x, x)`, then `free_counts([pair, pair])` still gives `{x: 4}`.
* Comparing and copying a single-name abstraction now saves only the declaration it shadows. Substitution still checks for capture, and a custom variable recogniser can still inspect an entire node.
* Hashing a table of short name, text and integer tuples avoids building a separate cache entry for each row. Completing a partial permutation validates the supplied moves once and closes each open path.
* [Automata](docs/AUTOMATA.md) compile each rule into the register positions to copy. The guide shows how two different inputs can use the same rule. Loading a machine saved by 0.40.1 converts the earlier table once. A missing transition still rejects the word, and every later input is checked for the correct sort.
* The [System F printer](docs/SYSTEM_F.md) prints variable arguments directly while checking their sorts and preserving the spelling of each name.

## 0.40.1

* The [Binding Check example](optional/bindingcheck/core.py) rejects subclasses of its resolved syntax records. A subclass could previously make distinct declarations compare equal or add a read that neither comparison examined. The SQL dialect is unchanged.
* [Freshening](docs/CORE.md#give-a-value-fresh-names) handles short, flat binder bodies without starting another traversal. The guide shows how two openings of one scope produce independent copies.
* A subclass of [`Val` or `ValFin`](docs/EUTXO.md#validators-and-scope) could hide a private name in an added field. Nominal operations now reject extra fields and explain how to wrap the validator instead. Overriding a method still works.
* The [rota property](docs/PROPERTIES.md#timing-and-correctness) reuses the transition tables, checks the reported log every time and retains its original deadline. A separate regression checks that a rejection cannot affect the next word.
* `python -m nominal_sets --version` looks beside the imported package for its version. An unrelated metadata directory can no longer change the answer. The command-line guides keep interpreter paths readable when output is redirected. Direct lessons explain how to restore a missing version file.
* `abs_to_nom`, `nom_to_abs` and `unfuse` now identify the expected binder type when a call mixes up an `Abs`, a `Nom` and a plain pair.

## 0.40.0

* [Get started](README.md#get-started) gives commands for Windows and for macOS or Linux and explains why two markers can have the same label.
* You can once again [copy a lesson into your own project](examples/README.md#reuse-a-lesson-in-your-own-project) and import its functions with just the library installed. This restores the 16 lessons that supported this in 0.38.25. The other four still use helpers from the source tree.
* [Who manages whom?](docs/ALIASES.md#where-did-this-example-come-from) now distinguishes the loop’s original limit of 2 from its separate starting value of 2 in the terminal as well as the guide.
* The 20 lessons keep their explanations, live calculations and exercises. Ordinary Python `print` calls display the explanations. The library and its dependencies are unchanged.

## 0.38.26

* Hashing a flat tuple now reads the stored fields directly. Short name and integer pairs avoid the extra traversal setup in 0.38.25. Nested and shared values still use an explicit stack.
* The untyped lambda calculus and No now share the search for a reducible head. Both keep their own substitution rules and skip stack construction for immediate applications of a lambda.
* [Binding Check](docs/ALIASES.md) follows the single use of an extracted temporary without copying the surrounding expression. SQL projections and joins use the same set of table declarations.
* The [20 lessons](examples/README.md) keep their output and interactive exercises. The scripts separate longer passages of explanation from live calculations. The test suites share more setup and command checks.
* The library API, supported SQL, dependencies and property testing deadlines are unchanged.

## 0.38.25

* Try `python -m nominal_sets --demo` after installation. Fill both stops on a round trip and see why a button labelled “start” stays the same. From a source checkout, [choose a lesson](examples/README.md) by number or name.
* Building an alpha key for a collection of names and matching two sequences of names now avoid a general tree walk. Shared branches take less work to count, and hashing records can reuse flat tuples. The [performance probes](benchmarks/audit.py) exercise wide records, repeated subtrees and deep syntax.
* Comparing concurrent processes now drops idle neighbours before searching for matching transitions. The visible transitions are unchanged.
* The Python API, SQL comparison rules and dependencies are unchanged.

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
