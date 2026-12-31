# Idealised EUTxO

[Guided experiment](examples/README.md#idealised_eutxo) · [Script](examples/idealised_eutxo.py) · [Implementation](src/nominal_sets/eutxo.py) · [Property tests](src/nominal_sets/properties/eutxo.py) · [Sources](#from-the-paper-to-the-program)

Murdoch J. Gabbay’s [*Algebras of UTxO blockchains*](https://doi.org/10.1017/S0960129521000438) gives the mathematical model in §3. This guide follows his [Haskell implementation](https://github.com/bellissimogiorno/nominal/blob/master/src/Language/Nominal/Examples/IdealisedEUTxO.hs).

A counter stands at 7. A transaction claims to advance it to 9. Can we spot the mistake by reading that transaction alone?

Run `python -m examples idealised_eutxo` beside `pyproject.toml`. The [counter example](examples/idealised_eutxo.py) rejects the jump to 9 and accepts the step to 8. The rule lives on the earlier output. We can check the step once we connect the two transactions by a shared name.

EUTxO stands for **extended unspent transaction output**. An output records a value and a rule for spending it. A later transaction can spend that output by referring to its name, called a **position**.

A **chunk** is a fragment of transaction history. It can have inputs waiting for outputs from an earlier fragment. A **blockchain** is a valid chunk with every input accounted for. This is a teaching model of linking and validation. It omits currency accounting, signatures, consensus and network rules.

Start with [the spend](#checking-a-spend). Keep that Python session open to inspect [positions](#inspect-positions), [split the history](#splitting-and-reconnecting) and [test regrouping](#when-can-a-history-be-regrouped). There is also a [reference for the Haskell helpers](#porting-notes) and a [guide to the properties](#idealised-eutxo-properties-with-hypothesis).

## Checking a spend

Use `p` for both the original output and the input that spends it. The output stores 7 as its **datum** and `advance` as its checking rule, the **validator**. The input supplies `"advance"` as its **redeemer**, the action it wants to take. For this small example we require a single new output with the next counter value.

```pycon
>>> from nominal_sets import alpha_eq, eutxo as e, support
>>> p, q = e.position("start"), e.position("next")
>>> def advance(datum, ctx):
...     return (ctx.focus.redeemer == "advance" and len(ctx.outputs) == 1
...             and ctx.outputs[0].datum == datum + 1)
...
>>> issue = e.Transaction(outputs=(e.Output(p, 7, e.Val(advance)),))
>>> spend = e.Transaction((e.Input(p, "advance"),), (e.Output(q, 8),))
>>> older, newer = e.Chunk.singleton(issue), e.Chunk.singleton(spend)
>>> e.is_chunk(newer), e.is_blockchain(newer)
(True, False)
>>> history = older.then(newer)
>>> e.is_blockchain(history), history.utxis, history.utxos[0].datum
(True, (), 8)
>>> support(history) == {q}
True
>>> wrong = e.Transaction(spend.inputs, (e.Output(q, 9),))
>>> e.transaction_valid(wrong), e.append_tx_chunk(wrong, older) is None
(True, True)

```

Before linking, `newer` is a valid fragment with one input still waiting for its output. After `older.then(newer)`, the empty tuple in `(True, (), 8)` means no inputs remain unfunded. Only the new position `q` is visible outside the history. The validator sees the spending transaction with the relevant input first. All other inputs stay in order and every output is visible.

`transaction_valid` checks that every input and output position is unique across both sides of a transaction. A reference inside a datum or redeemer is not another endpoint. Composing chunks additionally checks time order, uniqueness on each side of the history and every matched validator. The example with 9 passes the local test and fails when joined to the output with datum 7. The short validator above illustrates a single spend. The [counter script](examples/idealised_eutxo.py) additionally requires integer states, exactly one input, and the same rule on the next output.

**Keep the order and repeats.** Give inputs, outputs, transaction histories and finite validator rules as lists, tuples or iterators. A set could collapse two identical spends into one. Iterating a dictionary would lose its values. Passing either container directly raises `TypeError`. If your records start in a dictionary of positions and redeemers, use `[e.Input(p, r) for p, r in records.items()]` in the intended order. A dictionary can already have overwritten repeated positions, so start from a list of pairs if you need to detect duplicates.

Spend errors identify the transaction, counting from the oldest, and the input, counting in its original order. Both counts start at one. If a predicate raises, `ValidationError.__cause__` contains the original exception. The summary omits names and payloads. The cause can still contain the predicate's own details.

```pycon
>>> try:
...     older.append(wrong)
... except e.ValidationError as error:
...     print(error)
...
transaction 2, input 1 rejected

```

## Inspect positions

Continue from [checking a spend](#checking-a-spend) with `history` and the original positions `p` and `q`.

`input_positions` and `output_positions` report visible endpoints in order, ignoring references inside payloads. On chunks the results run newest first. This lets you inspect the public position of an output even if its datum contains a private name. Use `boundary` when you also need the full data.

```pycon
>>> e.input_positions(spend) == (p,)
True
>>> e.input_positions(history), e.output_positions(history) == (q,)
((), True)
>>> e.append_tx_chunk(spend, None) is None
True

```

## Splitting and reconnecting

Keep the [original history](#checking-a-spend) in your Python session. Creating another `Name("p")` would give a different position.

The matched position becomes private inside `history.transactions`. A cut exposes it on both sides. Open the pair once so the two halves share a fresh name.

```pycon
>>> parts = history.split_at(1)
>>> _, (first, second) = parts.open()
>>> first.utxos[0].position == second.utxis[0].position
True
>>> first.utxos[0].position == p
False
>>> first.then(second) == history
True
>>> e.is_prefix_chunk(parts.map(lambda pair: pair[0]), history)
True
>>> e.Chunk.from_transactions([issue, spend]) == e.tx_list_to_chunk([spend, issue])
True
>>> e.concat_chunk(newer, older) == history
True
>>> e.concat_chunk(older, newer) is None
True

```

`Chunk.from_transactions` checks **one raw history** from oldest to newest. Repeated inputs, repeated outputs and backward links are errors. When composing **separately scoped chunks**, each side first gets fresh private positions. Reusing a formerly matched position cannot spend that output again. It can introduce an unrelated pending input in a chunk. Use `e.Blockchain(history).append(tx)` to reject such inputs at every step.

To add several transactions to an existing chunk or blockchain, use `extend` with an oldest-first iterable. These batch operations validate the combined history once. The validator computes the free names of each transaction once for that operation and reuses them to check the lifetime of each link. A later operation checks the data again. A raw batch shares one scope until the end, so repeated endpoints are errors even after a matching spend. Separate `append` calls each seal their own links and recheck the earlier history. To inspect pending inputs and unspent outputs together, open `chunk.boundary` once.

```pycon
>>> older.extend([spend]) == history
True
>>> chain = e.Blockchain(e.Chunk.empty()).extend([issue, spend])
>>> chain.chunk == history and e.is_blockchain(chain)
True
>>> _, (pending, available) = history.boundary.open()
>>> len(pending), [out.datum for out in available]
(0, [8])

```

## When can a history be regrouped?

Use the [spend](#checking-a-spend) and the fragments from [splitting and reconnecting](#splitting-and-reconnecting) in the same session.

Assume that validators give the same answer for equal payloads, including copies made when opening a scope. Given one valid chronological batch with unique input and output positions, grouping contiguous fragments either way preserves the history if every reference to a matched position occurs between its creation and spend, inclusive. When a name is only data, give it a separate sort such as `Name("p", sort="payload")`.

Construction, extension and composition check this condition automatically before sealing a batch. A payload can refer to a live position, and a nested binder can reuse its name. An unrelated reference after a spend would make one grouping hide the name and another leave it public.

```pycon
>>> e.Chunk.from_transactions([issue, spend]) == history
True
>>> late = e.Transaction(outputs=(e.Output(e.position(), datum=p),))
>>> try:
...     older.extend([spend, late])
... except e.ValidationError as error:
...     print(error)
...
transaction 3 refers to a position outside its lifetime (issued in 1, spent in 2)

```

Checking a new batch cannot reconnect names that earlier calls already made private. When positions appear in payloads, check the entire raw history together before splitting it.

## Validators and scope

Reuse `p` and the imports from [checking a spend](#checking-a-spend).

When a spend succeeds, its position becomes private. Opening the history can give that link a new name. A predicate that remembers the old position would answer differently after opening. Put the name in the datum so both references move together.

```pycon
>>> from nominal_sets import closure
>>> matches = e.Val(lambda datum, ctx: datum == ctx.position)
>>> funded = e.Transaction(outputs=(e.Output(p, p, matches),))
>>> used = e.Transaction(inputs=(e.Input(p),))
>>> linked = e.Chunk.from_transactions([funded, used])
>>> e.is_blockchain(linked), support(linked) == set()
(True, True)
>>> try:
...     e.Val(closure(lambda old, datum, ctx: old == ctx.position, p))
... except e.ValidationError:
...     print("Pass the position in the datum or redeemer.")
...
Pass the position in the datum or redeemer.

```

For an explicit closure, a `supported` function or a callable record, `Val` checks for empty support at construction and again during validation. This catches a later change to a mutable capture. A plain lambda can hide names in global variables or Python closure cells. With opaque code you must ensure the predicate respects renaming yourself.

- `ValTriv()` always accepts. `Val(predicate)` requires a pure Boolean function. Uniformly renaming positions must leave its answer unchanged. Compare names within arguments and avoid depending on a captured position, its hint or its serial number. Checks can run more than once. Exceptions and non-Boolean results raise `ValidationError`. Two wrappers compare equal if they have the same class and wrap the same callable. A subclass can override `validate` while keeping the same predicate field. The counter requires an ordinary `Val` carrying its original function on every successor output. Deep copying a context keeps that identity intact, even for a partial application, so a copied context matches the same finite rules. When a spend is checked, even a custom implementation must return a Boolean.
- `ValFin` stores decisions for patterns of data and name sharing. For instance, `e.ValFin([(7, e.tx_point(spend, p), True)])` accepts the example context and all its uniform renamings. Other cases use `default=False` unless specified. Later rules override earlier ones for the same pattern. The printed summary shows the default and number of exceptions. Inspect `rule.exception_patterns` for the immutable set of orbit keys that flip its default.
- Compare payloads by value. For nominal data use `alpha_eq(datum, context.focus.redeemer)`. Two equal tuples can be distinct Python objects after you split a history and open each half independently. A validator that relies on `is` for those tuples can accept the original history and reject the reconnected one.
- Keep payloads immutable. Use a separate name sort for unrelated payload names. If a datum or redeemer mentions a private link, inspect the scoped `chunk.boundary` pair of inputs and outputs. Releasing a private reference raises `CaptureError`.
- The bare `Chunk(Nom(...))` constructor allows deliberately malformed examples. Use `is_chunk` to check both bindings and spends. To diagnose a failure, check `chunk_binding_ok` and `chunk_validators_ok` separately. Only matched names can be hidden, and unused binders are harmless.

## From the paper to the program

Compare the counter with §3 of [*Algebras of UTxO blockchains*](https://doi.org/10.1017/S0960129521000438), *Mathematical Structures in Computer Science* 31 (2021), pp. 1034–1089. The links in the table use page numbers from the author’s PDF.

| In this example | In the paper |
|---|---|
| The input and the earlier output share the position `p`. The validator receives 7 and the spending transaction focused on that input. | [Definition 3.2.6](https://gabbay.org.uk/papers/algub.pdf#page=11) distinguishes pointing to an output (1) from passing its validator (2). |
| `is_chunk` checks the history and its spends. | Definition 3.4.1 requires [unique output and input positions, (1)–(2)](https://gabbay.org.uk/papers/algub.pdf#page=12) and, for each match, [an earlier output and a successful validation, (3)–(4)](https://gabbay.org.uk/papers/algub.pdf#page=13). |
| `is_blockchain` also checks that no input is still waiting. | [Definition 3.4.10 and Lemma 3.4.12](https://gabbay.org.uk/papers/algub.pdf#page=15) require each input to have exactly one earlier output. |
| `Chunk.empty()` leaves a history unchanged when joined to it. | [Theorem 3.5.4](https://gabbay.org.uk/papers/algub.pdf#page=17) identifies the empty list as the identity for concatenation. |

**Where the model changes.** In [Definition 3.1.2(4)](https://gabbay.org.uk/papers/algub.pdf#page=8), a transaction has a finite set of inputs and a finite set of outputs. The Haskell `Transaction` type uses lists and Python uses tuples, so a validator can inspect the order. The paper’s Theorem 3.5.4 concerns concatenation of transaction lists. Python also binds spent positions and checks [the lifetimes of references in payloads](#when-can-a-history-be-regrouped). The theorem alone does not justify regrouping arbitrary Python histories.

**An empty history and an empty transaction are different.** [Definition 3.1.2(4)](https://gabbay.org.uk/papers/algub.pdf#page=8) excludes a transaction with no inputs and no outputs. The [Haskell example `exampleCh0`](https://github.com/bellissimogiorno/nominal/blob/master/src/Language/Nominal/Examples/IdealisedEUTxO.hs) and its [Python counterpart `example_ch0`](examples/idealised_eutxo.py) allow one. Here is the simplest way to see the difference in Python.

```pycon
>>> from nominal_sets import eutxo as e
>>> one_empty_tx = e.Chunk.singleton(e.Transaction())
>>> len(e.Chunk.empty()), len(one_empty_tx), e.is_blockchain(one_empty_tx)
(0, 1, True)

```

The second history has one transaction. It passes the Python check because there are no inputs left to match. The [regression tests](tests/test_eutxo_examples.py) also check the original examples.

## Porting notes

These examples refer back to [the original spend](#checking-a-spend) and [the split history](#splitting-and-reconnecting). Work through the earlier sections in order to keep their names and fragments available.

[The Python module](src/nominal_sets/eutxo.py) ports [IdealisedEUTxO.hs](https://github.com/bellissimogiorno/nominal/blob/master/src/Language/Nominal/Examples/IdealisedEUTxO.hs). For the version history and an alternative copy of the code, see [reading the Haskell sources](COMPARISON.md#reading-the-haskell-sources). The Python methods accept transactions in chronological order. The functions below them retain the newest-first order of Haskell’s `txListToChunk` and `concatChunk`.

| Task | Pass transactions or fragments in this order | Failure |
|---|---|---|
| `Chunk.from_transactions([issue, spend])` | Oldest first | Raises `ValidationError` |
| `older.then(newer)` | Oldest first | Raises `ValidationError` |
| `tx_list_to_chunk([spend, issue])` | Newest first | Returns `None` |
| `concat_chunk(newer, older)` | Newest first | Returns `None` |

| Haskell | Python | Behaviour |
|---|---|---|
| `txPoint`, `contextsOfTx` | `tx_point`, `contexts_of_tx` | Focus one input or enumerate all contexts |
| `singletonChunk`, `txListToChunk` | `singleton_chunk(tx)`, `tx_list_to_chunk(newest_first)` | Return `None` on validation failure |
| `appendTxChunk`, `concatChunk` | `append_tx_chunk(tx, older)`, `concat_chunk(newer, older)` | Haskell order and failure convention |
| Chronological construction | `older.append(tx)`, `older.then(newer)` | Raise `ValidationError` on failure |
| `utxisOfChunk`, `utxosOfChunk`, `utxcsOfChunk` | `chunk.utxis`, `chunk.utxos`, `chunk.utxcs` | Newest first, with contexts under a shared `Nom` |
| `chunkToHdTl`, `chunkTakeEnd` | `chunk.uncons()`, `chunk_take_end(n, chunk)` | Expose the newest step or retain the oldest prefix |
| `isChunk`, `isBlockchain` | `is_chunk`, `is_blockchain` | Validate a fragment or require all inputs resolved |
| `equivChunk` | `same_boundary(left, right)` | Compare ordered pending inputs and unspent outputs |

Two checks differ from the Haskell code.

* `concatChunk` assumes valid operands. Haskell offers `safeConcatChunk` to check them. Python’s `concat_chunk` checks each operand’s bindings and validates all spends in the joined history.
* `equivChunk` uses the list instance of `IEq`, which pairs entries with `zipWithM`. It can miss extra entries at the end of one list. Python’s `same_boundary` also requires equal lengths. For instance, the empty history and a history containing one unspent output have different boundaries.

To check the length condition, reuse `older` from [the counter](#checking-a-spend). Its output is still waiting for a matching input.

```pycon
>>> len(older.utxos), e.same_boundary(e.Chunk.empty(), older)
(1, False)

```

Full chunk equality uses alpha-equivalence of the entire history. Two chunks can have equal boundaries and still differ when composed. For example, one transaction can spend `p` and issue `q`, or two independent transactions can perform those actions separately. An earlier validator requiring the spender to create one output accepts only the first history. Inspect `utxcs` to see what a validator would receive.

In this example, the same endpoints occur in one transaction or in two. The input's focused context reveals the difference.

```pycon
>>> split_spend = e.Chunk.from_transactions([
...     e.Transaction(inputs=spend.inputs), e.Transaction(outputs=spend.outputs)])
>>> e.same_boundary(newer, split_spend)
True
>>> for fragment in (newer, split_spend):
...     _, (ctx,) = fragment.utxcs.open()
...     print(ctx.focus.redeemer, [out.datum for out in ctx.outputs])
...
advance [8]
advance []
>>> e.concat_chunk(split_spend, older) is None
True
>>> alpha_eq(e.Output(q, True), e.Output(q, 1))
False

```

Use `alpha_eq` for heterogeneous payloads. Native dataclass comparison follows Python's equality rules for `True` and `1`.

## Idealised EUTxO properties with Hypothesis

Use `python -m nominal_sets.properties eutxo` to run this group. Use `python -m nominal_sets.properties eutxo.ValidatorDecisions -v` for just the validator checks.

The [Python suite](src/nominal_sets/properties/eutxo.py) covers all 25 property definitions in [IdealisedEUTxOSpec.hs](https://github.com/bellissimogiorno/nominal/blob/master/src/Language/Nominal/Properties/Examples/IdealisedEUTxOSpec.hs). Each ported test's docstring gives the QuickCheck name. Following the [Hspec runner](https://github.com/bellissimogiorno/nominal/blob/master/test/Language/Nominal/Examples/IdealisedEUTxOSpec.hs), reflexivity runs separately for `ValFin` and `ValTriv`, giving 26 ported tests. Fourteen additional properties bring the group to 40 cases. The [original test coverage](PROPERTIES.md#what-is-covered) explains why the Python suite also runs `prop_arbitraryChunkEqCheck` and `prop_subchunksValid`, which that runner omits.

| Test group | Cases | Coverage |
|---|---:|---|
| `GeneratedValues` | 9 | Valid transactions, chunk reconstruction, equality, blockchain conversion and resolved inputs |
| `ScopeAndComposition` | 9 | Prefixes, shared scopes, subsequences, freshening, composition, commutation and removal of the penultimate transaction |
| `PayloadScopes` | 3 | Regrouping, lossless cuts and references outside the lifetime of a link |
| `VisiblePositions` | 3 | Branch-local hiding, boundary order and spending contexts |
| `ValidatorDecisions` | 4 | Closed captures, Boolean decisions, locations and causes of exceptions, and rechecking a wrapped chain after a payload changes |
| `IncrementalHistories` | 2 | Optional append, failure propagation and link lifetimes at joins |
| `DeepHistories` | 2 | Repeated hiding of endpoint names and comparison of validators that refer to earlier tables |
| `Counterexamples` | 8 | Searches for witnesses to the deliberately false claims in the original suite |

The validator tests vary the transaction number and the position of the input being spent. They exercise ordinary predicates and overridden methods. Returning `False` rejects the spend. Returning `0`, `1` or the string `"False"` is an invalid validator result. If a validator raises, the resulting `ValidationError` identifies the spend and preserves the original exception as `__cause__`.

The [example counter property](tests/test_counter_properties.py) runs from the source tree with `python -m unittest tests.test_counter_properties -v` after installing the test extra. It first checks a valid integer increment, then substitutes an equal float or Boolean on either side. The counter must reject that change even though `8 == 8.0` and `1 == True` in Python. This integer requirement belongs to the example's validator.

Individual classes and methods are also available through unittest.

```sh
python -m unittest nominal_sets.properties.eutxo.PayloadScopes
python -m unittest nominal_sets.properties.eutxo.Counterexamples
python -m unittest nominal_sets.properties.eutxo.ScopeAndComposition.test_validity_fresh
```

### Nested histories and validators

Run `python -m nominal_sets.properties eutxo.DeepHistories -v` to check two distinct kinds of nesting. Endpoint queries keep track of which positions are hidden along the current branch. After leaving a scope, a position hidden by an outer scope stays hidden. An endpoint inside a datum is still data.

Consider 100 inputs that spend outputs with `ValFin(default=True)`. There are no exceptions, so moving the focus cannot change the answer. The first check examines the full transaction. Each following check still examines its own datum. A table with exceptions always sees its particular focus, and a call to user code ends any reuse of the previous check.

A `ValFin` rule may mention a previous validator in its spending context. Comparing two such rule chains works from the earliest subtables upwards. Each distinct subtable receives a local number during comparison, so a shared subtable can occur twice without having its entire history compared twice. The property varies the decision at the oldest link.

### What the generators preserve

Import `valid_transactions`, `chunks` and `blockchains` from `nominal_sets.properties.eutxo` to use them in your own `@given` tests. The strategies use integer data and redeemers. The chunk generator constructs up to 15 transactions, newest first, and allocates a fresh name per endpoint. When it connects an older output to a pending input, it reuses that input's name and installs a rule accepting the whole focused spending context. It records these links directly in a `Nom`. Shrinking can reduce the history, payloads and validator rules while keeping connections well formed. The blockchain strategy draws up to 15 transactions and adds one older genesis transaction if any inputs still need funding.

For nominal payloads, `payload_histories()` generates three to six chronological transactions with private links, nested scopes and a public name of a separate sort. Pass `outside="before"` or `outside="after"` to generate a counterexample to unrestricted regrouping. The tests check every cut of each valid draw and require validation to reject both kinds of counterexample.

The subsequence test enumerates every order-preserving selection of transactions for chunks of at most seven transactions, so each draw checks at most 128 selections. The commutation test checks whether a third chunk can compose on either side of both orders. It also aligns a public position with the observer to exercise actual collisions and validation.

### Why counterexamples count as passes

Each QuickCheck `expectFailure` becomes a Hypothesis `find` search. The search must produce a concrete witness. An exception or missing witness fails the test. The searches use a deterministic configuration and chunks of at most four transactions.

For example, a transaction issues an output and a second transaction spends it. Opening the newest transaction and the preceding chunk independently gives the shared position two fresh identities. Rejoining those pieces loses the connection. The positive property checks that opening both together with `chunk.uncons()` preserves the history.

The other searches distinguish open chunks from blockchains, find unequal histories, expose a lost prefix scope, catch an incorrectly extracted tail, demonstrate too few or too many bindings, and find a history that fails when reversed.
