"""Can two recordings of three flashes come from the same repeating signal?

Run python -m examples rotation --shell from the folder containing pyproject.toml.
Start at main(). Try changing the second recording at the Python prompt.

Mikołaj Bojańczyk, Slightly Infinite Sets, 3 July 2025 draft, §4.2,
Example 27 (printed p. 53, PDF p. 59) identifies rotations of triples
of distinct atoms. Use accepts(word, distinct=True) for this restriction.
https://www.mimuw.edu.pl/~bojan/papers/notes-July3.pdf#page=59
Definition 4.8 (printed p. 56) compares beginnings by all possible endings.
https://www.mimuw.edu.pl/~bojan/papers/notes-July3.pdf#page=62

The six-letter test allowing repeats comes from his Orbit-Finite Sets and Their Algorithms,
§3.1, Example 1, equation (2), p. 1:3. The cameras are our illustration.
https://doi.org/10.4230/LIPIcs.ICALP.2017.1
https://drops.dagstuhl.de/storage/00lipics/lipics-vol080-icalp2017/LIPIcs.ICALP.2017.1/LIPIcs.ICALP.2017.1.pdf#page=3

Try the exercises in README.md#rotation
https://github.com/bellissimogiorno/nominal-sets/blob/main/examples/README.md#rotation

Explore the connection with the book in ../docs/SLIGHTLY_INFINITE.md#rotation
https://github.com/bellissimogiorno/nominal-sets/blob/main/docs/SLIGHTLY_INFINITE.md#rotation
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

from collections.abc import Sequence

from examples import checked_names
from nominal_sets import Name, support, swap

WALKTHROUGH = "docs/SLIGHTLY_INFINITE.md"
SECTION = "Rotation"

TRY = (
    "accepts(first + (c, a, b))",
    "True",
    "Start at c and follow the loop. What happens if you follow it backwards?",
)


def _rotations(triple):
    a, b, c = triple
    return triple, (b, c, a), (c, a, b)


def cycle(triple: Sequence[Name]) -> frozenset[tuple[Name, Name, Name]]:
    """Return every recording possible by moving the starting point."""
    colours = checked_names(triple, "colour")
    if len(colours) != 3:
        raise ValueError("A recording must contain exactly three names")
    # The tuple keeps the order of flashes. The outer set gives each
    # starting point equal status. With three identical flashes it has size 1.
    return frozenset(_rotations(colours))


def accepts(word: Sequence[Name], *, distinct: bool = False) -> bool:
    """Do two triples record the same cycle? Allow repeats unless distinct=True.

    The book identifies rotations within the set of non-repeating triples.
    The paper allows all triples. Membership forces both to use the same IDs.
    """
    if type(distinct) is not bool:
        raise TypeError("Set distinct to True or False.")
    colours = checked_names(word, "colour")
    if len(colours) != 6:
        return False
    first, second = colours[:3], colours[3:]
    return (not distinct or len(set(first)) == 3) and second in _rotations(first)


def main() -> dict[str, object]:
    print("A lamp repeats a pattern of three flashes. Two cameras each record")
    print("three flashes, starting at different times. Do their recordings agree?")

    a, b, c = Name("red"), Name("blue"), Name("green")
    first = (a, b, c)
    print(
        "\n1. What would the second camera see if it started on blue?",
        "from nominal_sets import Name",
        'a, b, c = Name("red"), Name("blue"), Name("green")',
        "first = (a, b, c)",
        "Each Name stands for one colour. Reuse b every time blue flashes.",
        "After blue comes green, then the lamp returns to red.",
        sep="\n",
    )
    print("first == (b, c, a)  gives", first == (b, c, a))
    print("Python compares tuples one position at a time. The start matters.")

    state = cycle(first)
    print(
        "\n2. What can we forget after the first recording?",
        "Open cycle() in examples/rotation.py. It tries all three starts and saves",
        "the possible second recordings in a frozenset, an immutable set.",
        "state = cycle(first)",
        sep="\n",
    )
    print("state == {(a, b, c), (b, c, a), (c, a, b)}  gives",
          state == {(a, b, c), (b, c, a), (c, a, b)})
    print("cycle((b, c, a)) == state  gives", cycle((b, c, a)) == state)
    print("Either beginning allows exactly the same endings. A checker can")
    print("remember just this set, called its state, and forget where it started.")

    reflected = (a, c, b)
    print(
        "\n3. Could we just remember which colours appeared?",
        "reflected = (a, c, b)",
        "from nominal_sets import support",
        "support collects the free names in a tuple. Here that means its colours.",
        "Use it on the recordings. The library cannot inspect a frozenset.",
        sep="\n",
    )
    print("support(first) == support(reflected)  gives",
          support(first) == support(reflected))
    print("reflected in state  gives", reflected in state)
    print("The colours match, but red is followed by green. That reverses the loop.")
    print("With repeated colours a reversal can also be a rotation.")
    print("(a, b, b) in cycle((b, b, a))  gives", (a, b, b) in cycle((b, b, a)))

    word = first + (b, c, a)
    print(
        "\n4. What if we exchange blue and green on both cameras?",
        "The + joins two tuples. accepts() splits the six flashes in half",
        "and checks whether the second half is in the first half's set.",
        "word = first + (b, c, a)",
        sep="\n",
    )
    print("accepts(word)  gives", accepts(word))
    print("accepts(first + reflected)  gives", accepts(first + reflected))
    print("from nominal_sets import swap")
    print("swap exchanges b and c wherever they occur in its first argument.")
    print("swap(first, b, c) == reflected  gives", swap(first, b, c) == reflected)
    print("accepts(swap(word, b, c))  gives", accepts(swap(word, b, c)))
    print(
        "Changing both recordings together preserves the answer.",
        "",
        "5. What if the lamp must use three different colours?",
        "Example 27 in the July book uses this restriction. The paper also",
        "covers signals in which a colour repeats. Try both on the same input.",
        "repeated = (a, b, b) + (b, b, a)",
        sep="\n",
    )
    repeated = (a, b, b) + (b, b, a)
    print("accepts(repeated) gives", accepts(repeated))
    print("accepts(repeated, distinct=True) gives", accepts(repeated, distinct=True))
    print("accepts(word, distinct=True) gives", accepts(word, distinct=True))
    print("The first signal uses only two colours. The original one uses three.")
    return {"a": a, "b": b, "c": c, "first": first, "state": state, "repeated": repeated,
            "reflected": reflected, "word": word}
