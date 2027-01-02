"""Finish a rota with a requested pair of shifts and the fewest extra turns.

From the folder containing pyproject.toml run python -m examples shifts --shell.
Start at main(). Change the requested pair at the prompt after the lesson.

Mikołaj Bojańczyk, Slightly Infinite Sets, 3 July 2025 draft.
Exercise 16 (p. 19) forbids neighbouring repeats. See adjacent_checker.
https://www.mimuw.edu.pl/~bojan/papers/notes-July3.pdf#page=25
Example 13 (p. 11) shifts an ordered pair. We restrict the allowed
steps. See Theorem 1.9 (p. 12) for reachability by orbits, and Example 88
(p. 184) for pairs compared relative to fixed names.
https://www.mimuw.edu.pl/~bojan/papers/notes-July3.pdf#page=17
https://www.mimuw.edu.pl/~bojan/papers/notes-July3.pdf#page=18
https://www.mimuw.edu.pl/~bojan/papers/notes-July3.pdf#page=190

The separate three-shift condition comes from his 15 April 2017 draft,
Example 1, item 5 (p. 4) and Exercise 1 (p. 7).
https://www.mimuw.edu.pl/~bojan/upload/main-2.pdf#page=4
https://www.mimuw.edu.pl/~bojan/upload/main-2.pdf#page=7
The scheduling problem is our extension. For the underlying reachability
argument see his Orbit-Finite Sets and Their Algorithms, §5, Figure 3,
p. 8, and Theorem 13, p. 12.
https://doi.org/10.4230/LIPIcs.ICALP.2017.1
https://drops.dagstuhl.de/storage/00lipics/lipics-vol080-icalp2017/LIPIcs.ICALP.2017.1/LIPIcs.ICALP.2017.1.pdf#page=8
https://drops.dagstuhl.de/storage/00lipics/lipics-vol080-icalp2017/LIPIcs.ICALP.2017.1/LIPIcs.ICALP.2017.1.pdf#page=12

Try the exercises in README.md#shifts
https://github.com/bellissimogiorno/nominal-sets/blob/main/examples/README.md#shifts

Follow the search in ../docs/SLIGHTLY_INFINITE.md#shifts
https://github.com/bellissimogiorno/nominal-sets/blob/main/docs/SLIGHTLY_INFINITE.md#shifts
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

from collections import deque
from collections.abc import Sequence

from examples import checked_names
from nominal_sets import Name, orbit_key
from nominal_sets.automata import Automaton, State

WALKTHROUGH = "docs/SLIGHTLY_INFINITE.md"
SECTION = "Shifts"

TRY = (
    "shortest_rota(start, (b, c)) == (a, b, c)",
    "True",
    "Can you finish with the same person twice? Try shortest_rota(start, (c, c)) is None.",
)


def valid_rota(shifts: Sequence[Name]) -> bool:
    """Every three consecutive shifts must involve three different people."""
    people = iter(checked_names(shifts, "worker"))
    # With fewer than three shifts there is no triple to check.
    a, b = next(people, None), next(people, None)
    for c in people:
        if a == b or b == c or a == c:
            return False
        a, b = b, c
    return True


def adjacent_checker(*, sort: str = "default") -> Automaton:
    """July 2025, Exercise 16. Remember one ID and reject an immediate repeat."""
    a, b = Name(sort=sort), Name(sort=sort)
    empty = State("empty")
    last = State("last", (a,))
    # The second rule covers any two different IDs. There is no rule for a,a.
    rules = [(empty, a, last), (last, b, State("last", (b,)))]
    return Automaton(empty, rules, accepting=[empty, last], sort=sort)


def rota_checker(*, sort: str = "default") -> Automaton:
    """Check triples using two memory slots (2017 Exercise 1 on Example 1, item 5).

    The letters stand for three distinct IDs. Each rule also covers every
    consistent renaming. A missing rule permanently rejects the input.
    """
    a, b, c = (Name(sort=sort) for _ in range(3))
    empty = State("empty")
    one = State("one", (a,))
    same = State("pair", (a, a))
    different = State("pair", (a, b))
    rules = [
        (empty, a, one),
        (one, a, same),       # A two-shift rota is still valid here.
        (one, b, different),
        (different, c, State("pair", (b, c))),  # Keep the latest two.
    ]
    return Automaton(empty, rules, accepting=[empty, one, same, different], sort=sort)


def shortest_rota(start: Sequence[Name], end: Sequence[Name]) -> tuple[Name, ...] | None:
    """Return a shortest valid rota starting and ending with the given pairs.

    The pairs can overlap. There is an unlimited supply of other staff IDs
    of the same sort. Each new ID in the result stands for a possible helper.
    Return None if no such rota exists.
    """
    start = checked_names(start, "starting worker")
    end = checked_names(end, "ending worker")
    if len(start) != 2 or len(end) != 2:
        raise ValueError("Give exactly two shifts at the start and two at the end.")
    if start[0].sort != end[0].sort:
        raise ValueError("Use one sort of Name for all staff IDs.")
    # Two shifts alone have no triple. Any longer rota must have
    # different neighbours at both ends.
    if start == end:
        return start
    if start[0] == start[1] or end[0] == end[1]:
        return None

    # Keep the actual rota so the reader can inspect a shortest solution.
    # The *next* decision depends only on its last two people and the goal.
    # Both pairs have length two, so their four slots form one joint key.
    queue = deque([start])
    seen = {orbit_key(start + end)}
    while queue:
        rota = queue.popleft()
        tail = rota[-2:]

        # Neither recent worker can take the shift. Try each target worker
        # and one representative of everyone outside the tail and target.
        for person in (*end, Name(sort=start[0].sort)):
            if person in tail:
                continue
            new_tail = (tail[1], person)
            if new_tail == end:
                return rota + (person,)
            key = orbit_key(new_tail + end)
            if key not in seen:
                seen.add(key)
                queue.append(rota + (person,))
    return None


def main() -> dict[str, object]:
    print("Ada and Ben worked the first two shifts. How soon can we end with")
    print("Ben followed by Ada if every three shifts need three different people?")

    print(
        "\n1. Write one staff ID per shift in a tuple.",
        "from nominal_sets import Name",
        'a, b, c = Name("Ada"), Name("Ben"), Name("Cal")',
        "start = (a, b)",
        "end = (b, a)",
        sep="\n",
    )
    a, b, c = Name("Ada"), Name("Ben"), Name("Cal")
    start, end = (a, b), (b, a)
    print(
        "Use the same Name when someone returns. The + sign joins tuples.",
        "This file's valid_rota checks every group of three neighbours.",
        "The pairs can overlap. Could Ben's first shift count as his last?",
        sep="\n",
    )
    print("valid_rota((a, b, a)) gives", valid_rota((a, b, a)))
    print("That repeats Ada too soon. What if we join the pairs?")
    print("valid_rota(start + end) gives", valid_rota(start + end))
    print("Ben works twice in the first three shifts. Would one helper fix it?")
    print("valid_rota(start + (c,) + end) gives", valid_rota(start + (c,) + end))
    print("Look at the middle three shifts. Ben, Cal, Ben still repeats Ben.")

    print("\n2. Let shortest_rota try longer plans, one shift at a time.")
    print("plan = shortest_rota(start, end)")
    plan = shortest_rota(start, end)
    assert plan is not None
    print("The queue tries shorter plans first, so the first solution is shortest.")
    print("len(plan) gives", len(plan))
    print("The result includes the first and last pairs. Inspect the middle.")
    print("x, y = plan[2:4]")
    x, y = plan[2:4]
    print("plan == (a, b, x, y, b, a) gives", plan == (a, b, x, y, b, a))
    print("len({a, b, x, y}) gives", len({a, b, x, y}))
    print("So x and y are two different helpers. Each new Name stands for")
    print("someone available. This toy problem has no limit on helpers.")
    print("valid_rota(plan) gives", valid_rota(plan))

    print(
        "\n3. How can we finish a search with unlimited helpers?",
        "Only the last two workers and the requested ending matter now.",
        "from nominal_sets import orbit_key",
        "orbit_key records which IDs match, ignoring their spelling.",
        sep="\n",
    )
    print("orbit_key(start) == orbit_key(end) gives", orbit_key(start) == orbit_key(end))
    print("Both pairs have two distinct people. One pair alone loses the goal.")
    print("orbit_key((start, end)) == orbit_key((end, end)) gives",
          orbit_key((start, end)) == orbit_key((end, end)))
    print(
        "Keeping both pairs together tells us when we are done. Any worker",
        "outside those pairs gives the same pattern for the next decision.",
        "We try one such worker and visit each pattern only once.",
        sep="\n",
    )

    print("\n4. What if the last two shifts must both go to Ada?")
    print("shortest_rota(start, (a, a)) gives", shortest_rota(start, (a, a)))
    print("None means there is no solution. The last three would repeat Ada.")
    print("But a rota with only two shifts has no group of three to check.")
    print("valid_rota((a, a)) gives", valid_rota((a, a)))
    print("shortest_rota((a, a), (a, a)) == (a, a) gives",
          shortest_rota((a, a), (a, a)) == (a, a))
    print("\n5. Could a checker read a long rota one shift at a time?")
    print("checker = rota_checker()")
    checker = rota_checker()
    print("This file's four rules build an Automaton, a checker with memory.")
    print("It remembers only the last two people. A missing rule means failure.")
    print("checker.accepts(plan) gives", checker.accepts(plan))
    print("checker.accepts((a, a)) gives", checker.accepts((a, a)))
    print("checker.accepts((a, a, c)) gives", checker.accepts((a, a, c)))
    print(
        "With Ada in both slots there is no rule for a third shift.",
        "",
        "6. What changes if we only forbid two shifts in a row?",
        "adjacent = adjacent_checker()",
        sep="\n",
    )
    adjacent = adjacent_checker()
    print("This is Exercise 16 in the July book. One memory slot now suffices.")
    print("adjacent.accepts((a, a)) gives", adjacent.accepts((a, a)))
    print("The new rule already applies at the second shift. Now try a return.")
    print("adjacent.accepts((a, b, a)) gives", adjacent.accepts((a, b, a)))
    print("checker.accepts((a, b, a)) gives", checker.accepts((a, b, a)))
    print("Ben breaks the run of Adas, but Ada still appears twice in three shifts.")
    return dict(a=a, b=b, c=c, start=start, end=end, plan=plan, x=x, y=y,
                checker=checker, adjacent=adjacent)
