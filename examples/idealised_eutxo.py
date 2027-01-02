"""Connect two transactions, then use a validator to protect a counter.

Run python -m examples idealised_eutxo from the source directory.
Start at main() for the counter. The example_ch functions below isolate
what each possible connection between two transactions means.

For the chunk and blockchain rules see Murdoch J. Gabbay,
Algebras of UTxO blockchains (2021), Definitions 3.4.1 and 3.4.10.
https://doi.org/10.1017/S0960129521000438

The example_ch functions reproduce the Haskell examples, including
exampleCh0, which permits the empty transaction excluded by Definition 3.1.2(4).
https://github.com/bellissimogiorno/nominal/blob/master/src/Language/Nominal/Examples/IdealisedEUTxO.hs

Try the exercises in README.md#idealised_eutxo
https://github.com/bellissimogiorno/nominal-sets/blob/main/examples/README.md#idealised_eutxo

Check a spend in ../docs/EUTXO.md
https://github.com/bellissimogiorno/nominal-sets/blob/main/docs/EUTXO.md
"""

# Direct launches by path or module can fall back to the adjacent source.
if __name__ == "__main__":
    from pathlib import Path
    from runpy import run_path
    launcher = Path(__file__).resolve().with_name("__main__.py")
    if launcher.parent.name != "examples" or not launcher.is_file():
        raise SystemExit("Run this lesson in the full Nominal Sets source tree. "
                         "Keep the complete examples/ folder beside pyproject.toml, VERSION, src/ and optional/.")
    runner = run_path(str(launcher))
    raise SystemExit(runner["run_script"](__file__))

from nominal_sets import Nom, eutxo as e, support, swap


WALKTHROUGH = "docs/EUTXO.md"

TRY = (
    "e.is_blockchain(issue.then(later))",
    "False",
    "These pieces use different positions. Try len(issue.then(later).utxis).",
)


# The names follow the original Haskell examples. A swap aligns the
# independent positions in ch1 and ch2 so the output can supply the input.
def example_ch0() -> e.Chunk:
    """One empty transaction with a harmless unused binder."""
    return e.Chunk(Nom((e.position(),), (e.Transaction(),)))


def example_ch1() -> Nom[e.Chunk]:
    """Issue an output and keep its public position in an outer scope."""
    return Nom.fresh("out", sort="position").map(
        lambda p: e.Chunk.singleton(e.Transaction(outputs=(e.Output(p, 0),)))
    )


def example_ch2() -> Nom[e.Chunk]:
    """Request a spend at an independently chosen position."""
    return Nom.fresh("in", sort="position").map(
        lambda p: e.Chunk.singleton(e.Transaction(inputs=(e.Input(p, 0),)))
    )


def example_ch12() -> e.Chunk:
    """Deliberately invalid. Two unmatched endpoints were hidden by hand."""
    (a,), producer = example_ch1().open()
    (b,), consumer = example_ch2().open()
    # Without a swap the positions are independent. The two public ends
    # are legal, but a chunk may only hide a position that actually links.
    rows = consumer.then(producer).transactions.release()
    return e.Chunk(Nom((a, b), rows))


def example_ch21() -> e.Chunk:
    """Align the producer and consumer to obtain a valid blockchain."""
    (a,), producer = example_ch1().open()
    (b,), consumer = example_ch2().open()
    return swap(producer, a, b).then(consumer)


def example_ch12_prime() -> e.Chunk | None:
    """Align positions but place the consumer first, so composition fails."""
    (a,), producer = example_ch1().open()
    (b,), consumer = example_ch2().open()
    # concat_chunk takes the newer fragment first, following the Haskell API.
    return e.concat_chunk(producer, swap(consumer, a, b))


def increment(datum: object, context: e.Context) -> bool:
    """Spend one integer counter and produce its successor under the same rule."""
    if len(context.inputs) != 1 or len(context.outputs) != 1:
        return False
    successor = context.outputs[0]
    # Equality alone allows 8.0 to stand for 8 and True to stand for 1.
    # Keeping the rule matters too. Otherwise the next spend is unrestricted.
    return (
        type(context.focus.redeemer) is str and context.focus.redeemer == "increment"
        and type(datum) is int and type(successor.datum) is int
        and successor.datum == datum + 1
        # A subclass can keep the predicate field but override validate.
        and type(successor.validator) is e.Val and successor.validator.predicate is increment
    )


def main() -> dict[str, object]:
    print(
        "A counter reads 7. Someone claims the next value is 9. Who checks?",
        "Each transaction records a change. It can create a record called an",
        "output. A later transaction can spend that record once, using an input.",
        "EUTxO means extended unspent transaction output. Here the extra features",
        "are stored data and a rule for spending. This is a teaching model.",
        sep="\n",
    )

    print("\n1. Store 7 and its spending rule together.")
    old, new = e.position("old"), e.position("new")
    rule = e.Val(increment)
    entry = e.Output(old, 7, rule)
    start = e.Chunk.singleton(e.Transaction(outputs=(entry,)))
    print(
        "The function increment in this file checks a proposed change. This",
        "kind of function is a validator. Val wraps it for use on an output.",
        "from nominal_sets import eutxo as e, support",
        'old, new = e.position("old"), e.position("new")',
        "rule = e.Val(increment)",
        "entry = e.Output(old, 7, rule)",
        "start = e.Chunk.singleton(e.Transaction(outputs=(entry,)))",
        "A position is a Name that identifies an output. Reusing its label",
        sep="\n",
    )
    print('creates a different name. old == e.position("old") gives', old == e.position("old"))
    print("A Chunk holds a piece of history. singleton puts one transaction in it.")

    print("\n2. Propose a change. The input points back to old. The output uses new.")

    def update(action, value, next_rule=rule):
        """Describe a possible spend. We can check the rule once we have old."""
        take = e.Input(old, action)
        give = e.Output(new, value, next_rule)
        return e.Chunk.singleton(e.Transaction(inputs=(take,), outputs=(give,)))

    print("def update(action, value, next_rule=rule):\n"
          "    take = e.Input(old, action)\n"
          "    give = e.Output(new, value, next_rule)\n"
          "    return e.Chunk.singleton(e.Transaction(inputs=(take,), outputs=(give,)))\n")
    later = update("increment", 8)
    print('later = update("increment", 8)')
    print("later.utxis lists inputs still waiting for an earlier output.")
    print("Before funding, the spend has", len(later.utxis), "pending input.")
    print("Where is the rule? On the earlier output, so we need to join the pieces.")

    print(
        "\n3. Try the join. Which changes will increment allow?",
        "start.then(...) links matching positions and calls the validator.",
        "It requires one input asking to increment, and one output with the",
        "next integer and the same rule. A failed check raises ValidationError.",
        sep="\n",
    )
    # These proposals make sense as separate fragments. As soon as the old
    # position matches, a failed check raises ValidationError.
    for label, fragment in (
        ("reset", update("reset", 8)),
        ("increment from 7 to 9", update("increment", 9)),
        ("non-integer successor 8.0", update("increment", 8.0)),
        ("removal of the counter rule", update("increment", 8, e.ValTriv())),
    ):
        try:
            start.then(fragment)
        except e.ValidationError:
            print("Rejected", label)
        else:
            raise AssertionError("invalid transition accepted")

    print(
        'To see the error in Python, try start.then(update("increment", 9)).',
        "What about the step to 8?",
        "history = start.then(later)",
        sep="\n",
    )
    history = start.then(later)
    print("history.utxos lists unspent outputs. The datum is the stored value.")
    print("Accepted increment from 7 to", history.utxos[0].datum)
    print("After funding,", len(history.utxis), "inputs are pending.")
    print("The link at old is now private. support finds the names still exposed.")
    print("support(history) == {new} gives", support(history) == {new})

    print("\n4. Can we split the history and put it back together?")
    # Open the pair once. Separate openings would give the two pieces
    # different positions and lose the connection we are trying to study.
    (link,), (issue, spend) = history.split_at(1).open()
    print("(link,), (issue, spend) = history.split_at(1).open()")
    print("Cut after transaction one. Opening both pieces together gives the")
    print("internal link a fresh position. link == old gives", link == old)
    print("Do both halves share it?", issue.utxos[0].position == link == spend.utxis[0].position)
    print("issue.then(spend) == history gives", issue.then(spend) == history)
    print("The private name can change as long as both ends change together.")

    print(
        "\n5. Check the linking rules with the example_ch functions.",
        "Here a blockchain is a valid history with no pending inputs.",
        "The Haskell example allows a transaction with no inputs or outputs.",
        "The paper excludes this case. Here we follow the Haskell program.",
        sep="\n",
    )
    print("e.is_blockchain(example_ch0()) gives", e.is_blockchain(example_ch0()))
    print("Can we hide two unrelated positions to make a pending input disappear?")
    print("e.is_chunk(example_ch12()) gives", e.is_chunk(example_ch12()))
    print("A hidden connection must link a real output to its spend.")
    print("With matching positions in the right order, does the spend succeed?")
    print("e.is_blockchain(example_ch21()) gives", e.is_blockchain(example_ch21()))
    print("Reverse the order and the join fails. This helper reports failure with None.")
    print("example_ch12_prime() is None gives", example_ch12_prime() is None)
    print("An output must exist before its input can spend it.")

    return {
        "old": old, "new": new, "rule": rule, "entry": entry, "start": start,
        "update": update, "later": later, "history": history,
        "link": link, "issue": issue, "spend": spend,
    }
