"""Find two parcels whose order changed between scans.

From the folder containing pyproject.toml run python -m examples parcels --shell.
Start at main(). Change the second list at the prompt after the lesson.

This adapts Example 8 of Bojańczyk, David, Muscholl, Schwentick and Segoufin,
Two-Variable Logic on Data Words (p. 6 of the linked manuscript).
https://doi.org/10.1145/1970398.1970403
https://www.labri.fr/perso/anca/Publications/bdmss11.pdf#page=6
Two arguments take the place of the paper's separator. A Python dictionary
stores positions to find the pair the paper's data automaton guesses.

The broader comparison in scan_pattern follows Mikołaj Bojańczyk,
Slightly Infinite Sets, 3 July 2025, §1.1, Example 11 (printed p. 9,
PDF p. 15). The two lists may share just some IDs.
https://www.mimuw.edu.pl/~bojan/papers/notes-July3.pdf#page=15

Try the exercises in README.md#parcels
https://github.com/bellissimogiorno/nominal-sets/blob/main/examples/README.md#parcels

Follow the argument in ../docs/SLIGHTLY_INFINITE.md#parcels
https://github.com/bellissimogiorno/nominal-sets/blob/main/docs/SLIGHTLY_INFINITE.md#parcels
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

from collections.abc import Iterable, KeysView, Set
from itertools import pairwise

from nominal_sets import Name, orbit_key, swap

WALKTHROUGH = "docs/SLIGHTLY_INFINITE.md"
SECTION = "Parcels"

TRY = (
    "reversed_pair(loaded, [a, c, b]) == (b, c)",
    "True",
    "What if both scans agree? Try reversed_pair(loaded, loaded) is None.",
)


def _positions(scan: Iterable[Name], label: str) -> dict[Name, int]:
    """Index a single pass through the scan, preserving its order."""
    # A dictionary's keys view keeps insertion order even though it also
    # provides set operations. Other sets do not specify a scan order.
    if (isinstance(scan, (str, bytes, bytearray))
            or (isinstance(scan, Set) and not isinstance(scan, KeysView))):
        raise TypeError(f"{label} needs an ordered scan of Names, such as a list")
    try:
        entries = enumerate(scan)
    except TypeError:
        raise TypeError(f"Give {label} as an ordered sequence or iterator of Names.") from None
    positions = {}
    for index, parcel in entries:
        if not isinstance(parcel, Name):
            raise TypeError(f"{label}[{index}] must be a Name. Reuse one Name per parcel.")
        first = positions.setdefault(parcel, index)
        if first != index:
            raise ValueError(f"{label} repeats the parcel at indices {first} and {index}")
    return positions


def scan_pattern(loaded: Iterable[Name], unloaded: Iterable[Name]) -> tuple[int | None, ...]:
    """Encode the sharing in two equally long scans with no repeats in either.

    For each unloading ID give its index in the first scan, or None for
    an ID seen only in the second. Assume a single sort of parcel IDs.
    """
    before = _positions(loaded, "loaded")
    after = _positions(unloaded, "unloaded")
    if len(before) != len(after):
        raise ValueError("Use two scans of equal length for this pattern.")
    if len({parcel.sort for scan in (before, after) for parcel in scan}) > 1:
        raise ValueError("Use one sort of parcel ID for the pattern.")
    return tuple(before.get(parcel) for parcel in after)


def reversed_pair(loaded: Iterable[Name], unloaded: Iterable[Name]) -> tuple[Name, Name] | None:
    """Return the first neighbours in loading order that came out in reverse.

    The two scans must contain the same parcel IDs exactly once each.
    Raise ValueError for an incomplete or duplicated scan. Return None
    for identical orders, including two empty scans. Both scans are
    indexed once, taking linear space and expected linear time.
    """
    before = _positions(loaded, "loaded")
    after = _positions(unloaded, "unloaded")
    if before.keys() != after.keys():
        # Count the overlap once. No need to build two sets of rejected IDs.
        shared = sum(parcel in after for parcel in before)
        missing, extra = len(before) - shared, len(after) - shared
        raise ValueError(f"unloaded has {missing} missing and {extra} extra IDs. "
                         "Reuse the same Name for each parcel across scans.")

    # Dictionary keys keep insertion order. If every neighbouring pair
    # stays in order, the unloading positions increase along the whole list.
    for left, right in pairwise(before):
        if after[left] > after[right]:
            return left, right
    return None


def main() -> dict[str, object]:
    print("A van loads three parcels. Can you point to two that came out")
    print("in the opposite order, even if we replace their tracking IDs?")

    print(
        "\n1. Write down the scans in order.",
        "from nominal_sets import Name",
        'a, b, c = Name("a"), Name("b"), Name("c")',
        "loaded = [a, b, c]",
        "unloaded = [b, a, c]",
        sep="\n",
    )
    a, b, c = Name("a"), Name("b"), Name("c")
    loaded = [a, b, c]
    unloaded = [b, a, c]
    print('Each Name is a unique ID. Reuse a for the same parcel.')
    print('Calling Name("a") again would give a different ID.')

    print(
        "\n2. Which pair changed order?",
        "This file's reversed_pair checks that each ID appears once per scan.",
        "A duplicate or missing ID raises ValueError. Fix the scans first.",
        "It looks up where each parcel came out, counting from zero.",
        "positions = {p: i for i, p in enumerate(unloaded)}",
        sep="\n",
    )
    positions = {p: i for i, p in enumerate(unloaded)}
    print("[positions[p] for p in loaded] gives", [positions[p] for p in loaded])
    print("The drop from 1 to 0 means that a went in before b but came out later.")
    print("pair = reversed_pair(loaded, unloaded)")
    pair = reversed_pair(loaded, unloaded)
    print("pair == (a, b) gives", pair == (a, b))
    print("The function returns the first such pair as a tuple in loading order.")
    print("If the order stays the same, there is no pair to return.")
    print("reversed_pair(loaded, loaded) is None gives", reversed_pair(loaded, loaded) is None)

    print(
        "\n3. What goes wrong if we ignore IDs separately in each list?",
        "from nominal_sets import orbit_key",
        "orbit_key records a pattern of first appearances and repeats.",
        sep="\n",
    )
    print("orbit_key(loaded) == orbit_key(unloaded) gives",
          orbit_key(loaded) == orbit_key(unloaded))
    print(
        "Each scan on its own shows three distinct IDs. Put them together",
        "and the pattern remembers which parcel turned up where.",
        "scans = (loaded, unloaded)",
        "The first ID to come out matches the second ID that went in.",
        "Would the pattern match if we replayed the loading list instead?",
        sep="\n",
    )
    scans = (loaded, unloaded)
    print("orbit_key(scans) == orbit_key((loaded, loaded)) gives",
          orbit_key(scans) == orbit_key((loaded, loaded)))

    print(
        "\n4. Replace a with x in both lists. Which pair comes back?",
        "from nominal_sets import swap",
        'x = Name("x")',
        "renamed = swap(scans, a, x)",
        sep="\n",
    )
    x = Name("x")
    renamed = swap(scans, a, x)
    print("swap exchanges a and x everywhere. The lists keep their shared IDs.")
    print("orbit_key(renamed) == orbit_key(scans) gives",
          orbit_key(renamed) == orbit_key(scans))
    print("The star passes the two lists as separate arguments.")
    print("reversed_pair(*renamed) == (x, b) gives", reversed_pair(*renamed) == (x, b))
    print(
        "The same parcels changed order. The answer follows the new ID.",
        "",
        "5. What if only some of the parcels match?",
        "Example 11 in the July book allows two lists with partial overlap.",
        "partial = [c, a, x]",
        sep="\n",
    )
    partial = [c, a, x]
    print("scan_pattern(loaded, partial) gives", scan_pattern(loaded, partial))
    print(
        "Read across the second list. The first scan saw c at 2 and a at 0.",
        "None marks a new parcel. Each list must use each of its IDs only once.",
        "This describes the overlap. The stricter reversed_pair would raise",
        "ValueError because b is missing and x has appeared in its place.",
        sep="\n",
    )
    return {"a": a, "b": b, "c": c, "loaded": loaded, "unloaded": unloaded, "partial": partial,
            "positions": positions, "pair": pair, "scans": scans, "x": x, "renamed": renamed}
