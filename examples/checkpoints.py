"""Check a trail of checkpoint scans, then compare two scanners' ID systems.

From the folder containing pyproject.toml run python -m examples checkpoints --shell.
Start at main(). Change a scan at the prompt after the lesson.

Mikołaj Bojańczyk, Slightly Infinite Sets, 3 July 2025 draft, §3.4,
Examples 14 and 15, printed p. 35 (PDF page 41).
https://www.mimuw.edu.pl/~bojan/papers/notes-July3.pdf#page=41
The book's machine guesses the middle of the input. This checker has
the complete trail and uses its length. The second scanner and the
search for a consistent change of IDs are our extension.

Try the exercises in README.md#checkpoints
https://github.com/bellissimogiorno/nominal-sets/blob/main/examples/README.md#checkpoints

Follow the stack in ../docs/SLIGHTLY_INFINITE.md#checkpoints
https://github.com/bellissimogiorno/nominal-sets/blob/main/docs/SLIGHTLY_INFINITE.md#checkpoints
"""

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
from itertools import islice

from examples import checked_names
from nominal_sets import Name, Permutation, unify

WALKTHROUGH = "docs/SLIGHTLY_INFINITE.md"
SECTION = "Checkpoints"

TRY = (
    "is_palindrome((a, b, c, b, a), middle_is_first=True)",
    "False",
    "Does the trail still read the same backwards? Try leaving out middle_is_first=True.",
)


def is_palindrome(trail: Sequence[Name], *, middle_is_first: bool = False) -> bool:
    """Does the trail read the same in both directions?

    With middle_is_first=True, also require an odd length and a central
    scan matching the first one. The empty trail passes only the basic test.
    """
    if type(middle_is_first) is not bool:
        raise TypeError("Set middle_is_first to True or False.")
    ids = checked_names(trail, "checkpoint")
    half, odd = divmod(len(ids), 2)
    if middle_is_first and (not odd or ids[half] != ids[0]):
        return False

    # Skip the unpaired central scan only when the length is odd.
    # The most recent outward visit must be the first one on the way back.
    scans = iter(ids)
    stack = list(islice(scans, half))
    if odd:
        next(scans)
    for checkpoint in scans:
        if stack.pop() != checkpoint:
            return False
    return True


def return_map(outward: Sequence[Name], homeward: Sequence[Name]) -> Permutation | None:
    """Find a one-to-one renaming from reversed outward IDs to homeward IDs.

    Give one scan per leg, omitting any unpaired turning point. Both use
    one sort of Name. Return None for unequal lengths or inconsistent IDs.
    A match proves that a renaming is possible. It cannot identify the
    physical checkpoints without independent evidence.
    """
    there = checked_names(outward, "outward checkpoint")
    back = checked_names(homeward, "homeward checkpoint")
    if there and back and there[0].sort != back[0].sort:
        raise ValueError("Use one sort of Name for both legs.")
    if len(there) != len(back):
        return None
    return unify(there[::-1], back)


def main() -> dict[str, object]:
    print("Two hikers scan each checkpoint they visit. Did they retrace their steps?")
    print("What if the scanner on the way back used different IDs?")

    print(
        "\n1. Record each visit in a tuple.",
        "from nominal_sets import Name",
        'a, b, c = Name("gate"), Name("bridge"), Name("hill")',
        "trail = (a, b, a, b, a)",
        sep="\n",
    )
    a, b, c = Name("gate"), Name("bridge"), Name("hill")
    trail = (a, b, a, b, a)
    print(
        "Each Name is an ID. Reuse a whenever the hikers reach the gate.",
        "A palindrome reads the same forwards and backwards.",
        "This file's is_palindrome checks that rule.",
        sep="\n",
    )
    print("is_palindrome(trail) gives", is_palindrome(trail))

    print(
        "\n2. Which checkpoint should come first on the way back?",
        "Save the first two visits in a list. Leave out the middle scan.",
        "stack = list(trail[:2])",
        sep="\n",
    )
    stack = list(trail[:2])
    print("We use the list as a stack. pop() takes off the last item.")
    print("stack.pop() == b gives", stack.pop() == b)
    print("stack.pop() == a gives", stack.pop() == a)
    print("The stack is empty. We expected the bridge, then the gate.")
    print("trail[3:] == (b, a) gives", trail[3:] == (b, a))
    print("An even number of scans leaves no middle item to skip.")
    print("is_palindrome((a, b, b, a)) gives", is_palindrome((a, b, b, a)))

    print("\n3. What if the hikers must also visit the gate halfway through?")
    print("Require a single middle scan and compare it with the first scan.")
    print("is_palindrome(trail, middle_is_first=True) gives",
          is_palindrome(trail, middle_is_first=True))
    print("is_palindrome((a, b, b, a), middle_is_first=True) gives",
          is_palindrome((a, b, b, a), middle_is_first=True))
    print("The four-scan trail has no single middle scan.")

    print(
        "\n4. On a new trip, the scanners use different IDs.",
        'x, y = Name("X"), Name("Y")',
        "outward = (a, b, b)",
        "homeward = (x, x, y)",
        sep="\n",
    )
    x, y = Name("X"), Name("Y")
    outward, homeward = (a, b, b), (x, x, y)
    print("The bridge was scanned twice. [::-1] reverses the outward tuple.")
    print("outward[::-1] == homeward gives", outward[::-1] == homeward)
    print(
        "This file's return_map calls unify from nominal_sets. It looks for",
        "a one-to-one change of IDs, called a permutation. Each ID must",
        "always map to the same ID. Two different IDs must stay different.",
        "rename = return_map(outward, homeward)",
        sep="\n",
    )
    rename = return_map(outward, homeward)
    assert rename is not None
    print("rename.apply((a, b)) == (y, x) gives", rename.apply((a, b)) == (y, x))
    print("rename.apply(outward[::-1]) == homeward gives",
          rename.apply(outward[::-1]) == homeward)
    print("This is one possible translation. We still need a map of the actual")
    print("checkpoints to know whether the hikers visited the right places.")
    print("return_map(outward, (x, y, x)) gives", return_map(outward, (x, y, x)))
    print("None means impossible. The two visits to b would need different IDs.")
    return dict(a=a, b=b, c=c, x=x, y=y, trail=trail, stack=stack,
                outward=outward, homeward=homeward, rename=rename)
