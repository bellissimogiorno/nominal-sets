"""Turn changes in stock into a plan for moving crates between depots.

Run python -m examples balances --shell beside pyproject.toml.
Start at main(). Try changing the quantities or renaming a depot.

Mikołaj Bojańczyk, Slightly Infinite Sets, 3 July 2025, §8.1,
Example 61, equation (8.1), printed pp. 113–114 (PDF pp. 119–120).
https://www.mimuw.edu.pl/~bojan/papers/notes-July3.pdf#page=119
Each move adds a multiple of the receiving depot minus the sending depot.
We use whole crates, the integer-valued case over the rational numbers.
Our algorithm pairs senders with receivers in the order given.

Try the exercises in README.md#balances
https://github.com/bellissimogiorno/nominal-sets/blob/main/examples/README.md#balances

Follow the reasoning in ../docs/SLIGHTLY_INFINITE.md#balances
https://github.com/bellissimogiorno/nominal-sets/blob/main/docs/SLIGHTLY_INFINITE.md#balances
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

from collections import defaultdict
from collections.abc import Iterable, Iterator, Mapping, Set

from nominal_sets import Name, support, swap

WALKTHROUGH = "docs/SLIGHTLY_INFINITE.md"
SECTION = "Balances"

TRY = (
    "plan_transfers(((a, -4), (b, 4))) == ((a, b, 4),)",
    "True",
    "What if the same depot loses and gains a crate? Try plan_transfers(((a, -1), (a, 1))).",
)


def _rows(rows: Iterable[tuple], width: int) -> Iterator[tuple]:
    """Read ordered rows of depot IDs followed by one integer."""
    if not isinstance(rows, Iterable) or isinstance(rows, (str, bytes, bytearray, Set, Mapping)):
        raise TypeError("Give the rows in order, for example as a list of tuples.")
    sort = None
    for index, row in enumerate(rows):
        if not isinstance(row, tuple) or len(row) != width:
            raise TypeError(f"Row {index} must be a tuple of {width} items.")
        for depot in row[:-1]:
            if not isinstance(depot, Name):
                raise TypeError(f"Row {index} needs a Name for each depot.")
            if sort is not None and depot.sort != sort:
                raise ValueError(f"Row {index} mixes different sorts of depot ID.")
            sort = depot.sort
        if type(row[-1]) is not int:
            raise TypeError(f"Row {index} needs an integer number of crates.")
        yield row


def net_changes(transfers: Iterable[tuple[Name, Name, int]]) -> tuple[tuple[Name, int], ...]:
    """Sum the effects of (sender, receiver, positive count) moves.

    Return (depot, signed change) pairs in first-seen order, omitting
    depots whose stock is unchanged. Sending to oneself has zero effect.
    Use a sequence or iterator of tuples, with all IDs of one sort.
    """
    # A new depot starts at zero. Return tuples so support
    # and swap can see every depot ID as a value.
    totals = defaultdict(int)
    for sender, receiver, count in _rows(transfers, 3):
        if count <= 0:
            raise ValueError("Each transfer must move a positive number of crates.")
        totals[sender] -= count
        totals[receiver] += count
    return tuple((depot, amount) for depot, amount in totals.items() if amount)


def plan_transfers(changes: Iterable[tuple[Name, int]]) -> tuple[tuple[Name, Name, int], ...]:
    """Realise (depot, signed change) pairs as (sender, receiver, count) moves.

    Use a sequence or iterator of tuples, with all IDs of one sort.
    Negative means stock leaves. Repeated entries for one ID are added.
    Raise ValueError if the sum is nonzero. First appearances break ties,
    so renaming depots consistently also renames the resulting moves.
    """
    totals = defaultdict(int)
    for depot, amount in _rows(changes, 2):
        totals[depot] += amount
    if sum(totals.values()) != 0:
        raise ValueError("Changes must sum to zero. Check the signs and missing depots.")

    # Read the same fixed totals in first-seen order, once for each role.
    # A partially filled request carries over to the next sender.
    senders = ((depot, -n) for depot, n in totals.items() if n < 0)
    receivers = ((depot, n) for depot, n in totals.items() if n > 0)
    needed = 0
    moves = []
    for sender, spare in senders:
        while spare > 0:
            if needed == 0:
                # The zero total guarantees there is another request.
                receiver, needed = next(receivers)
            count = min(spare, needed)
            moves.append((sender, receiver, count))
            spare -= count
            needed -= count
    return tuple(moves)


def main() -> dict[str, object]:
    print("One depot can spare three crates. Two others need one and two.")
    print("How can we fill both requests? Which depot IDs matter at the end?")

    print(
        "\n1. Describe the change in stock at each depot.",
        "from nominal_sets import Name",
        'a, b, c = Name("North"), Name("East"), Name("West")',
        "changes = ((a, -3), (b, 1), (c, 2))",
        sep="\n",
    )
    a, b, c = Name("North"), Name("East"), Name("West")
    changes = ((a, -3), (b, 1), (c, 2))
    print("A Name is one depot ID. Reuse it every time that depot appears.")
    print("The number beside it is negative for crates leaving, positive for arrivals.")
    print("sum(amount for depot, amount in changes) gives",
          sum(amount for depot, amount in changes))
    print("Zero means we can balance the stock using just these depots.")

    print(
        "\n2. Where should the crates go?",
        "This file's plan_transfers pairs senders with receivers in input order.",
        "Each move is a tuple of sender, receiver and number of crates.",
        "plan = plan_transfers(changes)",
        sep="\n",
    )
    plan = plan_transfers(changes)
    print("plan == ((a, b, 1), (a, c, 2)) gives", plan == ((a, b, 1), (a, c, 2)))
    print(
        "North sends one crate east and two west.",
        "What if West needs three crates? Now -3 + 1 + 3 leaves one missing.",
        "The planner raises ValueError whenever the changes fail to sum to zero.",
        sep="\n",
    )

    print(
        "\n3. Could we send all three crates through another depot?",
        'd = Name("Hub")',
        "via = ((a, d, 3), (d, b, 1), (d, c, 2))",
        sep="\n",
    )
    d = Name("Hub")
    via = ((a, d, 3), (d, b, 1), (d, c, 2))
    print(
        "net_changes adds the gains and losses and drops zero entries.",
        "Each depot appears once in changes. Convert both sets of totals",
        "to dictionaries so we can compare them regardless of row order.",
        sep="\n",
    )
    print("dict(net_changes(via)) == dict(changes) gives",
          dict(net_changes(via)) == dict(changes))
    print("from nominal_sets import support")
    print("Here support finds the depot IDs in a tuple.")
    print("d in support(via) gives", d in support(via))
    print("support(net_changes(via)) == {a, b, c} gives",
          support(net_changes(via)) == {a, b, c})
    print("The hub receives three and sends three. Its stock ends unchanged.")

    print(
        "\n4. What if the hub supplies the crates instead of North?",
        "from nominal_sets import swap",
        "renamed = swap(changes, a, d)",
        sep="\n",
    )
    renamed = swap(changes, a, d)
    print("swap exchanges two IDs everywhere in a value. Try swapping them")
    print("before planning and compare with swapping them in the finished plan.")
    print("plan_transfers(renamed) == swap(plan, a, d) gives",
          plan_transfers(renamed) == swap(plan, a, d))
    print("The amounts and order stay the same. Only the sender changes.")
    return dict(a=a, b=b, c=c, d=d, changes=changes, plan=plan, via=via, renamed=renamed)
