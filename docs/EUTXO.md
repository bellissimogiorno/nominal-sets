# Idealised EUTxO

**The next counter reading is 9. Should we accept it?** The counter must go up by one. Before deciding, we need to know which previous reading this update refers to.

| Earlier reading | Proposed reading | Decision |
|---|---|---|
| 7 | 9 | Reject the jump. |
| 8 | 9 | Accept the increment. |
| Unknown | 9 | Keep the request pending. |

The proposal is the same in each row. The earlier record holds both the old value and the rule for changing it. A **name** connects the proposal to that record. Getting this connection wrong can leave the request pending even though both records seem to be present.

[Guided experiment](../examples/README.md#idealised_eutxo) · [Script](../examples/idealised_eutxo.py) · [Implementation](../src/nominal_sets/eutxo.py) · [Property tests](../src/nominal_sets/properties/eutxo.py) · [Sources](#from-the-paper-to-the-program)

Run `python3 -m examples idealised_eutxo --shell` beside `pyproject.toml`. On Windows, use `py -3` instead of `python3`. Watch the [counter example](../examples/idealised_eutxo.py) reject the jump from 7 to 9 and accept the step to 8. Keep the prompt open. The shorter rule below lets us try all three rows of the table.

EUTxO stands for **extended unspent transaction output**. Think of an **output** as a record that you can use once. A transaction creates that record at a **position**, a name like `p`. A later transaction can use it by supplying an **input** that points to the same `p`. Using up the output is called *spending* it.

A **chunk** is a piece of this history. It may have inputs still waiting to be matched. A **blockchain** here is a valid chunk with every input accounted for. This teaching model omits currency accounting, signatures, consensus and network rules.

Start with [the spend](#checking-a-spend). Keep that Python session open to inspect [positions](#inspect-positions), [split the history](#splitting-and-reconnecting) and [test regrouping](#when-can-a-history-be-regrouped). There is also a [reference for the Haskell helpers](#porting-notes) and a [guide to the properties](#idealised-eutxo-properties-with-hypothesis).

## Checking a spend

Start with the third row. Someone wants to spend the record at `p` and write 9 at a new position `q`. The word `"advance"` requests the action. The trailing comma in `(item,)` makes a tuple with one item.

```pycon
>>> from nominal_sets import alpha_eq, eutxo as e, support
>>> p, q = e.position("start"), e.position("next")
>>> proposal = e.Transaction((e.Input(p, "advance"),), (e.Output(q, 9),))
>>> e.transaction_valid(proposal)
True
>>> pending_nine = e.Chunk.singleton(proposal)
>>> e.is_chunk(pending_nine), e.is_blockchain(pending_nine)
(True, False)
>>> len(pending_nine.utxis)
1

```

`transaction_valid` checks that no position occurs twice among the transaction’s inputs and outputs. Referring to a position inside the data is allowed. `Chunk.singleton` makes a piece of history containing just this transaction. It has one pending input (`utxis`). The proposed 9 still needs checking.

Now supply an earlier output. Its stored value is called the **datum**. The checking rule is called the **validator**. It receives the datum and a view of the spending transaction, `ctx`. The action supplied by the input being checked is called its **redeemer**.

```pycon
>>> def advance(datum, ctx):
...     return (ctx.focus.redeemer == "advance" and len(ctx.outputs) == 1
...             and ctx.outputs[0].datum == datum + 1)
...
>>> def initial(value):
...     return e.Transaction(outputs=(e.Output(p, value, e.Val(advance)),))
...
>>> issue_tx = initial(7)
>>> older = e.Chunk.singleton(issue_tx)
>>> from_eight = e.Chunk.singleton(initial(8))
>>> try:
...     older.then(pending_nine)
... except e.ValidationError as error:
...     print(error)
...
transaction 2, input 1 rejected
>>> e.is_blockchain(from_eight.then(pending_nine))
True

```

`older` and `from_eight` are alternative starting points. We tried exactly the same proposal against each of them. The first attempt asks whether `9 == 7 + 1`. The second asks whether `9 == 8 + 1`.

**What if we keep the 7 and fix the proposal?** Reuse its input and change just the proposed value.

```pycon
>>> spend_tx = e.Transaction(proposal.inputs, (e.Output(q, 8),))
>>> newer = e.Chunk.singleton(spend_tx)
>>> joined = older.then(newer)
>>> e.is_blockchain(joined), joined.utxis, joined.utxos[0].datum
(True, (), 8)
>>> support(joined) == {q}
True
>>> e.append_tx_chunk(proposal, older) is None
True

```

Now the tuple of pending inputs is empty, shown as `()`. The unspent output (`utxos[0]`) stores 8. The link at `p` has become private to this history. Only `q` remains visible outside, which is what the `support` test checks. The last line tries 9 again. The helper `append_tx_chunk` reports rejection by returning `None`.

**Why keep the longer rule in the script?** The short rule checks a single update. It would accept an equal floating-point value such as `8.0`. It also lets the spender leave the next output unrestricted. The [counter script](../examples/idealised_eutxo.py) requires integer states, exactly one input, the plain string `"increment"` as the action and the same rule on the next output. A different kind of object can implement `==` to compare equal to that string. The script checks the type first. In a transaction with several inputs, the validator sees the relevant input first. All other inputs retain their order, and every output is visible.

**Keep the order and repeats.** Give inputs, outputs, transaction histories and finite validator rules as lists, tuples or iterators. A set could collapse two identical spends into one. Iterating a dictionary would lose its values. Passing either container directly raises `TypeError`. If your records start in a dictionary of positions and redeemers, use `[e.Input(p, r) for p, r in records.items()]` in the intended order. A dictionary can already have overwritten repeated positions, so start from a list of pairs if you need to detect duplicates.

Spend errors identify the transaction, counting from the oldest, and the input, counting in its original order. Both counts start at one. If a predicate raises, `ValidationError.__cause__` contains the original exception. The summary omits names and payloads. The cause can still contain the predicate's own details.

## Inspect positions

Continue from [checking a spend](#checking-a-spend) with `joined` and the original positions `p` and `q`.

`input_positions` and `output_positions` report visible endpoints in order, ignoring references inside payloads. On chunks the results run newest first. This lets you inspect the public position of an output even if its datum contains a private name. Use `boundary` when you also need the full data.

```pycon
>>> e.input_positions(spend_tx) == (p,)
True
>>> e.input_positions(joined), e.output_positions(joined) == (q,)
((), True)

```

## Splitting and reconnecting

Keep the [original history](#checking-a-spend) in your Python session. Calling `e.position("start")` again would give a different position, even though the two labels would match.

How can we cut a history in half without losing a private link? `joined.split_at(1)` puts the first transaction on one side and the rest on the other. It keeps the two pieces together inside one scope. Open that scope once to give the crossing link a fresh name on both sides.

```pycon
>>> parts = joined.split_at(1)
>>> _, (first, second) = parts.open()
>>> first.utxos[0].position == second.utxis[0].position
True
>>> first.utxos[0].position == p
False
>>> first.then(second) == joined
True
>>> e.is_prefix_chunk(parts.map(lambda pair: pair[0]), joined)
True

```

Both ends of the link have changed names together, so joining the pieces reconstructs the original history. The last line checks that the first piece really is a prefix of the history. The [`map` operation on a private scope](CORE.md#working-with-scopes) keeps its link private during that check.

**What goes wrong with two openings?** Keep `first` from above, but take the second half from a new opening.

```pycon
>>> _, (_, other_half) = parts.open()
>>> first.utxos[0].position == other_half.utxis[0].position
False
>>> mixed = first.then(other_half)
>>> e.is_chunk(mixed), e.is_blockchain(mixed), len(mixed.utxis)
(True, False, 1)

```

The two positions now differ. Both transactions are present, but the spend is still pending. Checking only `is_chunk` would miss the lost connection.

The order of the pieces matters too. The Python methods take the oldest transaction first. These two helpers follow the Haskell convention and take the newest first.

```pycon
>>> e.Chunk.from_transactions([issue_tx, spend_tx]) == e.tx_list_to_chunk([spend_tx, issue_tx])
True
>>> e.concat_chunk(newer, older) == joined
True
>>> e.concat_chunk(older, newer) is None
True

```

`Chunk.from_transactions` checks **one raw history** from oldest to newest. Repeated inputs, repeated outputs and backward links are errors. When composing **separately scoped chunks**, each side first gets fresh private positions. Reusing a formerly matched position cannot spend that output again. It can introduce an unrelated pending input in a chunk. Use `e.Blockchain(joined).append(tx)` to reject such inputs at every step.

To add several transactions to an existing chunk or blockchain, use `extend` with an oldest-first iterable. These batch operations validate the combined history once. To check the lifetime of each link, the library collects the free names of each transaction once for that operation. A later operation checks the data again. A raw batch shares one scope until the end, so repeated endpoints are errors even after a matching spend. Separate `append` calls each seal their own links and recheck the earlier history. To inspect pending inputs and unspent outputs together, open `chunk.boundary` once.

```pycon
>>> older.extend([spend_tx]) == joined
True
>>> chain = e.Blockchain(e.Chunk.empty()).extend([issue_tx, spend_tx])
>>> chain.chunk == joined and e.is_blockchain(chain)
True
>>> _, (pending, available) = joined.boundary.open()
>>> len(pending), [out.datum for out in available]
(0, [8])

```

## When can a history be regrouped?

Use the [spend](#checking-a-spend) and the fragments from [splitting and reconnecting](#splitting-and-reconnecting) in the same session.

Assume that validators respect consistent renaming and give the same answer for equal payloads and contexts, including copies made when opening a scope. Given one valid chronological batch with unique input and output positions, grouping contiguous fragments either way preserves the history if every reference to a matched position occurs between its creation and spend, inclusive. When a name is only data, give it a separate sort such as `Name("p", sort="payload")`.

Construction, extension and composition check this condition automatically before sealing a batch. A payload can refer to a live position, and a nested binder can reuse its name. An unrelated reference after a spend would make one grouping hide the name and another leave it public.

```pycon
>>> e.Chunk.from_transactions([issue_tx, spend_tx]) == joined
True
>>> late = e.Transaction(outputs=(e.Output(e.position(), datum=p),))
>>> try:
...     older.extend([spend_tx, late])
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

For an explicit nominal closure, a `supported` function or another callable dataclass, `Val` checks for empty support at construction and again during validation. This catches a later change to a mutable capture. An ordinary Python function can hide names in global variables or closure cells. With opaque code you must ensure the predicate respects renaming yourself.

| Validator | How it decides |
|---|---|
| `e.ValTriv()` | Accept every spend. This is the default on a new output. |
| `e.Val(predicate)` | Call a pure function of the datum and the focused spending transaction. |
| `e.ValFin(...)` | Look up the pattern of data and shared names in a finite table. Use a default answer for everything else. |

**Try a finite rule.** Point to the input at `p` in our spend of 7. Make that one pattern acceptable. Can the rule still recognise the spend if we change the name `p` consistently? What if we change the requested counter value to 9 instead?

```pycon
>>> from nominal_sets import swap
>>> focus = e.tx_point(spend_tx, p)
>>> finite_rule = e.ValFin([(7, focus, True)])
>>> renamed = swap(focus, p, e.position("replacement"))
>>> finite_rule.validate(7, focus), finite_rule.validate(7, renamed)
(True, True)
>>> finite_rule.validate(7, e.tx_point(proposal, p))
False
>>> finite_rule.default, len(finite_rule.exception_patterns)
(False, 1)

```

The default rejects. There is one exception, stored as an *orbit key* that records the data and the pattern of equalities between names. This key is unchanged by the swap. Changing 8 to 9 changes the data and hence the key. Later rules for the same pattern override earlier ones.

**If you write your own validator**, keep these conditions in mind.

- Uniformly renaming positions must leave the answer unchanged. Compare names within arguments and avoid depending on a captured position, its hint or its serial number. Checks can run more than once. Exceptions and non-Boolean results raise `ValidationError`.
- Two `Val` wrappers compare equal if they have the same class and wrap the same callable. A subclass can override `validate` while keeping the same predicate field. Nominal operations treat `Val` and `ValFin` as constants. A subclass that adds instance data can hide a private name, so traversal rejects it. Put names used for a spend in the datum or redeemer. To carry a tag alongside a validator in your own data, put both in a [frozen record](CORE.md#bring-your-own-syntax). The counter script requires an ordinary `Val` carrying its original function on every successor output. Deep copying a context keeps that identity intact, even for a partial application.
- Compare payloads by value. For nominal data use `alpha_eq(datum, context.focus.redeemer)`. Two equal tuples can be distinct Python objects after you split a history and open each half independently. A validator that relies on `is` for those tuples can accept the original history and reject the reconnected one.
- Keep payloads immutable. Use a separate name sort for unrelated payload names. If a datum or redeemer mentions a private link, inspect the scoped `chunk.boundary` pair of inputs and outputs. Releasing a private reference raises `CaptureError`.
- The bare `Chunk(Nom(...))` constructor allows deliberately malformed examples. Use `is_chunk` to check both bindings and spends. To diagnose a failure, check `chunk_binding_ok` and `chunk_validators_ok` separately. Only matched names can be hidden, and unused binders are harmless.

## From the paper to the program

Compare the counter with §3 of Murdoch J. Gabbay’s [*Algebras of UTxO blockchains*](https://doi.org/10.1017/S0960129521000438), *Mathematical Structures in Computer Science* 31 (2021), pp. 1034–1089. The links in the table use page numbers from the author’s PDF.

| In this example | In the paper |
|---|---|
| The input and the earlier output share the position `p`. The validator receives 7 and the spending transaction focused on that input. | [Definition 3.2.6](https://gabbay.org.uk/papers/algub.pdf#page=11) distinguishes pointing to an output (1) from passing its validator (2). |
| `is_chunk` checks the history and its spends. | Definition 3.4.1 requires [unique output and input positions, (1)–(2)](https://gabbay.org.uk/papers/algub.pdf#page=12) and, for each match, [an earlier output and a successful validation, (3)–(4)](https://gabbay.org.uk/papers/algub.pdf#page=13). |
| `is_blockchain` also checks that no input is still waiting. | [Definition 3.4.10 and Lemma 3.4.12](https://gabbay.org.uk/papers/algub.pdf#page=15) require each input to have exactly one earlier output. |
| `Chunk.empty()` leaves a history unchanged when joined to it. | [Theorem 3.5.4](https://gabbay.org.uk/papers/algub.pdf#page=17) identifies the empty list as the identity for concatenation. |

**Where the model changes.** In [Definition 3.1.2(4)](https://gabbay.org.uk/papers/algub.pdf#page=8), a transaction has a finite set of inputs and a finite set of outputs. The Haskell `Transaction` type uses lists and Python uses tuples, so a validator can inspect the order. The paper’s Theorem 3.5.4 concerns concatenation of transaction lists. Python also binds spent positions and checks [the lifetimes of references in payloads](#when-can-a-history-be-regrouped). The theorem alone does not justify regrouping arbitrary Python histories.

**An empty history and an empty transaction are different.** [Definition 3.1.2(4)](https://gabbay.org.uk/papers/algub.pdf#page=8) excludes a transaction with no inputs and no outputs. The [Haskell example `exampleCh0`](https://github.com/bellissimogiorno/nominal/blob/master/src/Language/Nominal/Examples/IdealisedEUTxO.hs) and its [Python counterpart `example_ch0`](../examples/idealised_eutxo.py) allow one. Here is the simplest way to see the difference in Python.

```pycon
>>> from nominal_sets import eutxo as e
>>> one_empty_tx = e.Chunk.singleton(e.Transaction())
>>> len(e.Chunk.empty()), len(one_empty_tx), e.is_blockchain(one_empty_tx)
(0, 1, True)

```

The second history has one transaction. It passes the Python check because there are no inputs left to match. The [regression tests](../tests/test_eutxo_examples.py) also check the original examples.

## Porting notes

These examples refer back to [the original spend](#checking-a-spend) and [the split history](#splitting-and-reconnecting). Work through the earlier sections in order to keep their names and fragments available.

[The Python module](../src/nominal_sets/eutxo.py) ports [IdealisedEUTxO.hs](https://github.com/bellissimogiorno/nominal/blob/master/src/Language/Nominal/Examples/IdealisedEUTxO.hs). For the version history and an alternative copy of the code, see [reading the Haskell sources](COMPARISON.md#reading-the-haskell-sources). The Python methods accept transactions in chronological order. The functions below them retain the newest-first order of Haskell’s `txListToChunk` and `concatChunk`.

| Task | Pass transactions or fragments in this order | Failure |
|---|---|---|
| `Chunk.from_transactions([issue_tx, spend_tx])` | Oldest first | Raises `ValidationError` |
| `older.then(newer)` | Oldest first | Raises `ValidationError` |
| `tx_list_to_chunk([spend_tx, issue_tx])` | Newest first | Returns `None` |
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

Full chunk equality compares the entire history while allowing consistent renaming of private links. This is called **alpha-equivalence**. Two chunks can have equal boundaries and still differ when composed. For example, one transaction can spend `p` and issue `q`, or two independent transactions can perform those actions separately. An earlier validator requiring the spender to create one output accepts only the first history. Inspect `utxcs` to see what a validator would receive.

In this example, the same endpoints occur in one transaction or in two. The input's focused context reveals the difference.

```pycon
>>> split_spend = e.Chunk.from_transactions([
...     e.Transaction(inputs=spend_tx.inputs), e.Transaction(outputs=spend_tx.outputs)])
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
>>> e.Output(q, True) == e.Output(q, 1)
True
>>> alpha_eq(e.Output(q, True), e.Output(q, 1))
False

```

Use `alpha_eq` for heterogeneous payloads. Native dataclass comparison follows Python's equality rules for `True` and `1`.

## Idealised EUTxO properties with Hypothesis

With the test extra installed, use `python -m nominal_sets.properties eutxo` to run this group. Use `python -m nominal_sets.properties eutxo.ValidatorDecisions -v` for just the validator checks.

The [Python suite](../src/nominal_sets/properties/eutxo.py) covers all 25 property definitions in [IdealisedEUTxOSpec.hs](https://github.com/bellissimogiorno/nominal/blob/master/src/Language/Nominal/Properties/Examples/IdealisedEUTxOSpec.hs). Each ported test's docstring gives the QuickCheck name. Following the [Hspec runner](https://github.com/bellissimogiorno/nominal/blob/master/test/Language/Nominal/Examples/IdealisedEUTxOSpec.hs), reflexivity runs separately for `ValFin` and `ValTriv`, giving 26 ported tests. Fourteen additional properties bring the group to 40 cases. The [original test coverage](PROPERTIES.md#what-is-covered) explains why the Python suite also runs `prop_arbitraryChunkEqCheck` and `prop_subchunksValid`, which that runner omits.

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

The [example counter property](../tests/test_counter_properties.py) runs from the source tree with `python -m unittest tests.test_counter_properties -v` after installing the test extra. It first checks a valid integer increment, then substitutes an equal float or Boolean on either side. The counter must reject that change even though `8 == 8.0` and `1 == True` in Python. This integer requirement belongs to the example's validator.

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

---

[Guide index](README.md) · [All short exercises](../examples/README.md#choose-a-script) · [Project home](../README.md)
