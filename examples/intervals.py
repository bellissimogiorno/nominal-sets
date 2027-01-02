"""Reuse a room-booking conflict check after changing names and times.

Run python -m examples intervals --shell beside pyproject.toml.
Start at main(). Try moving the second booking at the prompt.

Mikołaj Bojańczyk, Slightly Infinite Sets, 3 July 2025, Example 38
(printed p. 68, PDF p. 74) explains order types on the rationals.
https://www.mimuw.edu.pl/~bojan/papers/notes-July3.pdf#page=74
Example 81 (printed p. 174, PDF p. 180) builds bounded open intervals.
https://www.mimuw.edu.pl/~bojan/papers/notes-July3.pdf#page=180
We pair these intervals with ordinary room IDs. Only the endpoints
are ordered. We encode their order before calling orbit_key.

Try the exercises in README.md#intervals
https://github.com/bellissimogiorno/nominal-sets/blob/main/examples/README.md#intervals

Read the argument in ../docs/SLIGHTLY_INFINITE.md#intervals
https://github.com/bellissimogiorno/nominal-sets/blob/main/docs/SLIGHTLY_INFINITE.md#intervals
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
from fractions import Fraction

from nominal_sets import Name, orbit_key

Time = int | Fraction
Booking = tuple[Name, Time, Time]

WALKTHROUGH = "docs/SLIGHTLY_INFINITE.md"
SECTION = "Intervals"

TRY = (
    "conflicts([(hall, 9, 11), (hall, 11, 12)])",
    "()",
    "The second booking starts as the first ends. Try starting it at 10.",
)


def _bookings(rows: Sequence[Booking]) -> tuple[Booking, ...]:
    """Require a fixed row order, a single kind of room ID and exact times."""
    if not isinstance(rows, Sequence) or isinstance(rows, (str, bytes, bytearray)):
        raise TypeError("Give the bookings in order as a list or tuple.")
    bookings = tuple(rows)
    for i, row in enumerate(bookings):
        if not isinstance(row, tuple) or len(row) != 3:
            raise TypeError(f"Booking {i} needs a (room, start, end) tuple.")
        room, start, end = row
        if not isinstance(room, Name):
            raise TypeError(f"Booking {i} needs a Name for the room.")
        if room.sort != bookings[0][0].sort:
            raise ValueError(f"Booking {i} uses a different sort of room ID.")
        if type(start) not in (int, Fraction) or type(end) not in (int, Fraction):
            raise TypeError(f"Booking {i} needs integer or Fraction times, e.g. Fraction(21, 2).")
        if start >= end:
            raise ValueError(f"Booking {i} must start before it ends.")
    return bookings


def conflicts(rows: Sequence[Booking]) -> tuple[tuple[int, int], ...]:
    """Return clashing pairs of original row numbers, in row order."""
    rooms = {}
    for row, (room, start, end) in enumerate(_bookings(rows)):
        rooms.setdefault(room, []).append((start, end, row))

    # In start-time order, later bookings clash exactly until the first
    # that starts at or after our end. Never compare different rooms.
    clashes = []
    for schedule in rooms.values():
        schedule.sort()
        for index, (_, end, i) in enumerate(schedule):
            for later in range(index + 1, len(schedule)):
                start, _, j = schedule[later]
                if start >= end:
                    break
                clashes.append((i, j) if i < j else (j, i))
    clashes.sort()
    return tuple(clashes)


def ranked(rows: Sequence[Booking]) -> tuple[tuple[Name, int, int], ...]:
    """Replace each distinct time by its index in the sorted list of times."""
    bookings = _bookings(rows)
    # Rank all endpoints together. Ranking each interval on its own would
    # turn them all into (0, 1), erasing overlaps and shared boundaries.
    times = {time for _, start, end in bookings for time in (start, end)}
    rank = {time: i for i, time in enumerate(sorted(times))}
    return tuple((room, rank[start], rank[end]) for room, start, end in bookings)


def schedule_key(rows: Sequence[Booking]) -> tuple:
    """Group schedules up to room renaming and strictly increasing retiming.

    Keep row order. A shared endpoint must remain shared. Durations can change.
    """
    return orbit_key(ranked(rows))


def main() -> dict[str, object]:
    print("A booking app already checked yesterday's timetable. Today the rooms")
    print("have new IDs and the times have changed. Can we reuse the result?")

    print(
        "\n1. Spot a double booking.",
        "from nominal_sets import Name",
        'hall, lab = Name("hall"), Name("lab")',
        "old = [(hall, 9, 11), (hall, 10, 12)]",
        sep="\n",
    )
    hall, lab = Name("hall"), Name("lab")
    old = [(hall, 9, 11), (hall, 10, 12)]
    print("Each tuple gives a room ID, a start and an end. Reuse the ID")
    print("to book the same room. This file's conflicts counts rows from zero.")
    print("conflicts(old) gives", conflicts(old))
    print("Rows 0 and 1 both use the hall between 10 and 11.")

    print("\n2. Which details can we forget?")
    print("new = [(lab, 2, 5), (lab, 4, 8)]")
    new = [(lab, 2, 5), (lab, 4, 8)]
    print("The four times in the old list, in order, are 9, 10, 11, 12.")
    print("Give them ranks 0, 1, 2, 3. The first booking spans ranks 0 to 2.")
    print("ranked(old) == ((hall, 0, 2), (hall, 1, 3)) gives",
          ranked(old) == ((hall, 0, 2), (hall, 1, 3)))
    print(
        "The new times 2, 4, 5, 8 give the same ranks. The room changed.",
        "from nominal_sets import orbit_key",
        "orbit_key compares IDs up to renaming and keeps ordinary numbers fixed.",
        "schedule_key uses orbit_key on the ranked bookings.",
        sep="\n",
    )
    print("schedule_key(old) == schedule_key(new) gives",
          schedule_key(old) == schedule_key(new))

    print("\n3. Store the old answer in a Python dictionary and look up the new one.")
    print("cache = {schedule_key(old): conflicts(old)}")
    cache = {schedule_key(old): conflicts(old)}
    print("cache[schedule_key(new)] gives", cache[schedule_key(new)])
    print("The same rows clash. This shortcut works for overlaps, but the lengths")
    print("of the bookings changed. We could not reuse a bill based on hours.")

    print("\n4. Is having four different times enough?")
    print("apart = [(lab, 2, 4), (lab, 5, 8)]")
    apart = [(lab, 2, 4), (lab, 5, 8)]
    print("schedule_key(apart) in cache gives", schedule_key(apart) in cache)
    print("conflicts(apart) gives", conflicts(apart))
    print("An empty tuple means no clash. The first booking now ends before")
    print("the second starts. A shared boundary also leaves no time in common.")
    return dict(hall=hall, lab=lab, old=old, new=new, apart=apart, cache=cache)
