"""Find a log that exposes a mistake in a session ID checker.

Run python -m examples automata from the folder containing pyproject.toml.
The first checker follows Example 3.2 of Bojańczyk, Klin and Lasota's
Automata theory in nominal sets. We use session IDs as the letters of
their alphabet, and a log as a word. The faulty checker is our variation.
https://doi.org/10.2168/LMCS-10(3:4)2014

Try the exercises in README.md#automata
https://github.com/bellissimogiorno/nominal-sets/blob/main/examples/README.md#automata

Follow the search in ../docs/AUTOMATA.md
https://github.com/bellissimogiorno/nominal-sets/blob/main/docs/AUTOMATA.md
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

from nominal_sets import Name
from nominal_sets.automata import Automaton, State


WALKTHROUGH = "docs/AUTOMATA.md"

TRY = (
    'machine.accepts([a, b, Name("b")])',
    "False",
    'A new Name("b") gives a third ID. Replace it with b to reuse the second ID.',
)


def third_repeats(*, sort: str = "default") -> Automaton:
    """Accept exactly three events if the last session ID repeats an earlier one."""
    # a and b are placeholders. Each rule works for every choice of two
    # different IDs. Repeating a placeholder requires the same ID again.
    a, b = Name(sort=sort), Name(sort=sort)
    start, one, yes = State("start"), State("one", (a,)), State("yes")
    same, different = State("two", (a, a)), State("two", (a, b))

    # Each row means (state so far, incoming ID, next state). The state
    # stores the actual IDs that matched the placeholders, in order.
    return Automaton(start, [
        (start, a, one),      # Keep the first ID.
        (one, a, same),       # The second ID matches the first.
        (one, b, different),  # The second ID differs from the first.
        (same, a, yes),       # One possible repeat if the first two matched.
        (different, a, yes),  # Otherwise the third can match the first...
        (different, b, yes),  # ...or the second.
    ], accepting=[yes], sort=sort)


def first_only(*, sort: str = "default") -> Automaton:
    """Require the third ID to repeat the first, ignoring the second."""
    a, b = Name(sort=sort), Name(sort=sort)
    start, yes = State("start"), State("yes")
    one, two = State("one", (a,)), State("two", (a,))
    return Automaton(start, [
        (start, a, one),
        (one, a, two),
        (one, b, two),  # Even when the second ID differs, keep just a.
        (two, a, yes),
    ], accepting=[yes], sort=sort)


def _pattern(word: tuple[Name, ...]) -> str:
    """Call the first distinct ID a, the next b, and so on, even for unlabelled IDs."""
    letters = {}
    for name in word:
        if name not in letters:
            letters[name] = chr(ord("a") + len(letters))
    return "".join(letters[name] for name in word)


def main() -> dict[str, object]:
    print(
        "Accept a log only if it has three events and its last session ID",
        "matches either earlier ID. Do we need to remember both earlier IDs?",
        "",
        "1. Try some logs. Should [a, b, b] pass? How about [a, b, c]?",
        "from nominal_sets import Name",
        'a, b, c = Name("a"), Name("b"), Name("c")',
        "Each Name is a different ID. Reuse b when the same session returns.",
        "This script's third_repeats function builds an Automaton, a machine",
        "that reads one ID at a time. True means the log passes.",
        "machine = third_repeats()",
        sep="\n",
    )
    a, b, c = Name("a"), Name("b"), Name("c")
    machine = third_repeats()
    for word in ([a, b], [a, b, a], [a, b, b], [a, b, c], [a, b, b, a]):
        label = ", ".join(x.hint for x in word)
        print(f"machine.accepts([{label}]) gives", machine.accepts(word))
    print("The last log fails because the checker reads the whole list.")

    print(
        "\n2. Look inside the machine after two events.",
        "A State holds a label for the current stage and a tuple of remembered IDs.",
        "from nominal_sets.automata import State",
        sep="\n",
    )
    print('machine.run([a, b]) == State("two", (a, b)) gives',
          machine.run([a, b]) == State("two", (a, b)))
    print(
        "Open third_repeats() in this script. Read (different, b, yes) as",
        "'If the first two IDs differ and the next repeats the second, accept.'",
        "The rule works for any pair of distinct IDs. Missing rules mean rejection.",
        sep="\n",
    )

    print(
        "\n3. Find a log that exposes the difference.",
        "A sequence of IDs is called a word. We label distinct IDs in order",
        "of appearance, so [a, b, b] and [b, c, c] both have the pattern abb.",
        "shortest = machine.shortest_word()",
        sep="\n",
    )
    shortest = machine.shortest_word()
    assert shortest is not None
    print("A shortest accepted word is", _pattern(shortest))
    print(
        "alternative = first_only()",
        "This checker forgets the second ID. Which repeat will it miss?",
        "distinguish looks for a shortest word that only one machine accepts.",
        "witness = machine.distinguish(alternative)",
        sep="\n",
    )
    alternative = first_only()
    witness = machine.distinguish(alternative)
    assert witness is not None
    print("A shortest distinguishing word is", _pattern(witness))
    print("machine.accepts(witness) gives", machine.accepts(witness))
    print("alternative.accepts(witness) gives", alternative.accepts(witness))
    print("Only the second ID repeats. Forgetting it loses a match.")

    print(
        "\n4. How can we check every possible ID?",
        "The search tries each ID either machine remembers and one new ID.",
        "All new IDs behave alike because rules test only equality.",
        "There are only a few stages and ways the stored IDs can match.",
        "The search checks each combination at most once.",
        "None means no disagreement exists.",
        "Do two copies of the original checker agree on every word?",
        sep="\n",
    )
    print("machine.distinguish(third_repeats()) is None gives",
          machine.distinguish(third_repeats()) is None)
    return {"a": a, "b": b, "c": c, "machine": machine, "alternative": alternative,
            "shortest": shortest, "witness": witness}
