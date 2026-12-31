# Six experiments from Slightly Infinite Sets

What could you learn from a list of staff numbers if you could tell which numbers match, but you couldn’t look up anyone’s name? You could still spot a person working twice in a row. You could even **plan the shortest schedule** that satisfies a rule about repeats. The six lessons below each ask which details you can forget without changing the answer. Start anywhere.

| Start with a question | Run an experiment | Read the program |
|---|---|---|
| How soon can two workers return in reverse order? | [Plan shifts](examples/README.md#shifts) | [shifts.py](examples/shifts.py) |
| Do two recordings show the same repeating signal? | [Turn a loop](examples/README.md#rotation) | [rotation.py](examples/rotation.py) |
| Which parcels prove the unloading order changed? | [Compare scans](examples/README.md#parcels) | [parcels.py](examples/parcels.py) |
| Did two scanners record a return by the same route? | [Compare checkpoint trails](examples/README.md#checkpoints) | [checkpoints.py](examples/checkpoints.py) |
| How can depots exchange crates to reach given stock levels? | [Plan the moves](examples/README.md#balances) | [balances.py](examples/balances.py) |
| Can yesterday’s booking check answer today’s question? | [Compare timetables](examples/README.md#intervals) | [intervals.py](examples/intervals.py) |

These lessons follow Mikołaj Bojańczyk’s [*Slightly Infinite Sets*, 3 July 2025 draft](https://www.mimuw.edu.pl/~bojan/papers/notes-July3.pdf). Each reference uses the number printed on the page. If you have the PDF open, add six to that number to navigate by file page. For example, printed page 35 is PDF page 41. The [source notes](#sources) distinguish the exercises from the related papers and our applications. You need only Python 3.10 or later and the source folder.

## Get a prompt

Open a terminal beside `pyproject.toml`. Choose **one** lesson. Use `python3` below on macOS or Linux and `py -3` on Windows.

```sh
python3 -m examples shifts --shell
python3 -m examples rotation --shell
python3 -m examples parcels --shell
python3 -m examples checkpoints --shell
python3 -m examples balances --shell
python3 -m examples intervals --shell
```

The lesson runs first. At `>>>` you can enter the Python lines from the matching section below, omitting `>>>` itself. Type `exit()` to return to the terminal. The commands load the library from the adjacent source. If you have installed the library, you can also start an ordinary Python session in the source folder and follow any section from scratch.

The longer walkthroughs here use fresh IDs in separate variables, so you can return to the shorter [catalogue exercises](examples/README.md#try-the-experiments) in the same prompt.

A [`Name`](src/nominal_sets/_core.py) is an ID. Calling `Name("Ada")` twice creates two IDs. To refer to the same person twice, save one ID in a variable and use it again. With actual parcel codes, for example, build one dictionary of codes to IDs and keep it across both scans.

A **sort** is a category of ID. For example, `Name("A", sort="room")` can be exchanged with another room ID, but not with a parcel ID of sort `"parcel"`. Omit `sort` and you get the same category, `"default"`, throughout these lessons.

## Shifts

[Run and edit](examples/README.md#shifts) · [Search and rules](examples/shifts.py) · [Pattern comparison](src/nominal_sets/_tree.py) · [Streaming checker](src/nominal_sets/automata.py) · [Tests](tests/test_shifts.py)

A rota is a list or tuple of people, one per shift. In **every three consecutive shifts** all three people must be different. Ada and Ben have taken the first two. How soon can we end with Ben and Ada, in that order? The start and the end may overlap.

```pycon
>>> from nominal_sets import Name, orbit_key
>>> from examples.shifts import valid_rota, shortest_rota, rota_checker
>>> ada, ben, cal = Name("Ada"), Name("Ben"), Name("Cal")
>>> valid_rota((ada, ben, ada))
False
>>> valid_rota((ada, ben, cal, ben, ada))
False
>>> rota = shortest_rota((ada, ben), (ben, ada))
>>> len(rota), valid_rota(rota)
(6, True)
>>> h1, h2 = rota[2:4]
>>> rota == (ada, ben, h1, h2, ben, ada)
True
>>> len({ada, ben, h1, h2})
4

```

Why six? Three shifts would repeat Ada. Four would put Ben next to Ben. With five, Ben would still occur twice in the middle three. Six works with two different helpers. Each new ID represents somebody who could take the shift. This model assumes an unlimited pool and ignores individual availability.

### Why the search stops

When adding a shift you need just the last two people to check the rule. To recognise success you also need the two names requested at the end. Compare what happens when you drop that context.

```pycon
>>> opening, goal = (ada, ben), (ben, ada)
>>> orbit_key(opening) == orbit_key(goal)
True
>>> orbit_key((opening, goal)) == orbit_key((goal, goal))
False
>>> orbit_key(((ada, h1), goal)) == orbit_key(((ada, h2), goal))
True

```

An **orbit** here is a group of values related by consistently renaming their IDs. The last expression says that either helper would leave the same choices open. Someone with access to the four slots can tell whether two slots agree. They cannot tell one outside ID from another. The search tries the people in the requested ending and one new helper, excluding anyone who has worked either of the last two shifts.

In [Example 13, p. 11](https://www.mimuw.edu.pl/~bojan/papers/notes-July3.pdf#page=17), adding a person moves the pair `(ada, ben)` to `(ben, cal)`. The book allows every such step. Our planner adds the three-person condition.

[Theorem 1.9, p. 12](https://www.mimuw.edu.pl/~bojan/papers/notes-July3.pdf#page=18) explores reachable groups of vertices. Its start and target sets must be unchanged by renaming. One particular pair fails that test. Carry the goal along unchanged in each state, start from all renamings of `(opening, goal)` and accept any state whose two pairs agree. The code keeps one concrete path per pattern, so the returned rota uses the requested people.

[Example 88, p. 184](https://www.mimuw.edu.pl/~bojan/papers/notes-July3.pdf#page=190) gives a sharper count. With two different people fixed at the end, each of the two recent workers could be Ada, Ben or someone else. That gives nine possibilities. Split the case “both someone else” into two cases for the same helper or different helpers. That makes ten patterns before we rule out any impossible steps. Verify it with two spare IDs.

```pycon
>>> from itertools import product
>>> tails = list(product((ada, ben, h1, h2), repeat=2))
>>> len({orbit_key((tail, goal)) for tail in tails})
10
>>> len({orbit_key((tail, (ada, ada))) for tail in tails})
5

```

With only Ada fixed the corresponding count is two choices per slot, plus one split. Before searching, check for a two-shift answer. If both pairs are identical, those two shifts suffice. Otherwise a repeated person in either pair makes a longer solution impossible. For the remaining cases a queue explores shorter plans first. After reaching a pattern, skipping a longer route to it is safe. You can rename any continuation to work with the earlier pair while keeping the requested ending fixed. Earlier shifts outside the pair impose no further constraints.

### Compare two rules from different drafts

The 2017 draft’s [Example 1, item 5](https://www.mimuw.edu.pl/~bojan/upload/main-2.pdf#page=4) gives the rule. [Exercise 1](https://www.mimuw.edu.pl/~bojan/upload/main-2.pdf#page=7) asks for deterministic recognition of this and another rule. Here is our answer for item 5. An **automaton** reads one ID at a time. A **register** is a place where it remembers one ID for future comparisons.

```pycon
>>> reader = rota_checker()
>>> reader.accepts(iter(rota))
True
>>> reader.run((ada, ben, cal)).registers == (ben, cal)
True
>>> reader.accepts((ada, ada)), reader.accepts((ada, ada, ben))
(True, False)
>>> shortest_rota((ada, ada), (ada, ada)) == (ada, ada)
True
>>> shortest_rota((ada, ben), (ada, ada)) is None
True

```

Read the four rows in `rota_checker` as instructions. Store the first person. On the second shift, distinguish a return from a different person. Once there are two different people, admit a third distinct person and keep just the latest two. If a rule is missing, the checker rejects the whole input. In particular, a two-shift entry `(ada, ada)` has no triple to check yet, but cannot be extended. See [the automata lesson](AUTOMATA.md) for how one row can handle infinitely many possible IDs.

The [July 2025 draft, Exercise 16, p. 19](https://www.mimuw.edu.pl/~bojan/papers/notes-July3.pdf#page=25) asks for a checker that rejects identical neighbours. One memory slot suffices. Compare this with the earlier rule. Can either replace the other?

```pycon
>>> from examples.shifts import adjacent_checker
>>> neighbours = adjacent_checker()
>>> neighbours.accepts((ada, ada)), reader.accepts((ada, ada))
(False, True)
>>> neighbours.accepts((ada, ben, ada)), reader.accepts((ada, ben, ada))
(True, False)
>>> len(reader.distinguish(neighbours))
2

```

The last call searches for a shortest input the checkers disagree on. Two identical IDs suffice. With three or more shifts the triple rule catches every adjacent repeat, and also catches returns after just one break.

## Rotation

[Run and edit](examples/README.md#rotation) · [Checker](examples/rotation.py) · [Support and renaming](src/nominal_sets/_tree.py) · [Tests](tests/test_rotation.py)

A lamp repeats a sequence of three flashes. One camera sees red, blue, green. Another starts a flash later. It sees blue, green, red. The second recording looks different, but both could come from the same lamp. Store the possible recordings in a Python `frozenset`, a set whose contents cannot be changed.

```pycon
>>> from nominal_sets import Name, support, swap
>>> from examples.rotation import cycle, accepts
>>> red, blue, green = Name("red"), Name("blue"), Name("green")
>>> recording = (red, blue, green)
>>> delayed = (blue, green, red)
>>> backwards = (red, green, blue)
>>> recording == delayed, cycle(recording) == cycle(delayed)
(False, True)
>>> support(recording) == support(backwards), backwards in cycle(recording)
(True, False)
>>> accepts(recording + delayed), accepts(recording + backwards)
(True, False)
>>> len(cycle((red, red, red)))
1
>>> accepts((red, blue, blue) + (blue, blue, red))
True

```

[Example 27, p. 53](https://www.mimuw.edu.pl/~bojan/papers/notes-July3.pdf#page=59) groups **non-repeating** triples by cyclic shift. The linked [ICALP paper](https://doi.org/10.4230/LIPIcs.ICALP.2017.1) allows arbitrary triples. The lesson shows both. A rotation is still a rotation when a colour repeats, but those triples fall outside Example 27.

```pycon
>>> two_colours = (red, blue, blue) + (blue, blue, red)
>>> accepts(two_colours), accepts(two_colours, distinct=True)
(True, False)
>>> accepts(recording + delayed, distinct=True)
True

```

The **support** of a recording is the set of names on which it depends. That tells us which colours occur, but loses their order. We keep the order inside each tuple. The outer set forgets which flash came first. Apply the library’s operations to the tuples. The library does not traverse arbitrary Python sets or frozen sets.

### What must a checker remember?

[Example 18, p. 46](https://www.mimuw.edu.pl/~bojan/papers/notes-July3.pdf#page=52) shows why remembering the order of two IDs can waste information. [Definition 4.8, p. 56](https://www.mimuw.edu.pl/~bojan/papers/notes-July3.pdf#page=62) gives a test for treating two beginnings as equivalent. Every possible continuation must give the same verdict. The [six-flash test](https://drops.dagstuhl.de/storage/00lipics/lipics-vol080-icalp2017/LIPIcs.ICALP.2017.1/LIPIcs.ICALP.2017.1.pdf#page=3) gives an example. After either `recording` or `delayed`, the allowed endings are the same three tuples. To see the difficulty, rename red to blue, blue to green and green to red.

```pycon
>>> from nominal_sets import Permutation
>>> turn = Permutation({red: blue, blue: green, green: red})
>>> turn.apply(recording) == delayed
True
>>> {turn.apply(t) for t in cycle(recording)} == cycle(recording)
True
>>> amber = Name("amber")
>>> accepts(recording + recording), accepts(recording + swap(recording, red, amber))
(True, False)

```

A deterministic checker with initially empty ordered registers and rules based only on equality must follow this renaming. If it ended in exactly the same configuration after both beginnings, each register would have to keep its own value under the turn. None could hold red, blue or green. The checker would then have no way to distinguish red from a completely new amber in the ending. The last line shows it must distinguish them. A set of possible recordings can stay the same under the turn even as its individual members move. The lesson constructs that set after three flashes. It does not implement a general minimisation algorithm.

## Parcels

[Run and edit](examples/README.md#parcels) · [Finder](examples/parcels.py) · [Joint patterns](src/nominal_sets/_tree.py) · [Tests](tests/test_parcels.py)

A driver scans every parcel once on loading and once on unloading. We want evidence of a change in order. One pair is enough. The two IDs must appear in opposite orders in the two scans. Here each letter is a tracking code. We reuse one dictionary for both scans and print each ID’s original label with `.hint`.

```pycon
>>> from nominal_sets import Name, orbit_key, swap
>>> from examples.parcels import reversed_pair
>>> codes = {code: Name(code) for code in ("A", "B", "C")}
>>> inbound = [codes[k] for k in "ABC"]
>>> outbound = [codes[k] for k in "BCA"]
>>> [p.hint for p in reversed_pair(inbound, outbound)]
['A', 'B']
>>> reversed_pair(inbound, inbound) is None
True
>>> orbit_key(inbound) == orbit_key(outbound)
True
>>> orbit_key((inbound, outbound)) == orbit_key((inbound, inbound))
False

```

The position of A in the second list is 2, B is at 0 and C is at 1. Reading these positions in loading order gives `[2, 0, 1]`. The drop from 2 to 0 gives the answer. If there is no drop between neighbours, the entire sequence is increasing. Since both lists contain exactly the same IDs once each, the order must be identical. This takes expected linear time and linear space using Python dictionaries. You can pass a list, a tuple or an iterator for each scan. A set loses the order of the scans and can hide repeats. Pass the original readings directly so the program can check them.

```pycon
>>> other = Name("replacement")
>>> changed = swap((inbound, outbound), codes["A"], other)
>>> reversed_pair(*changed) == (other, codes["B"])
True
>>> reversed_pair(inbound, [codes["B"], codes["A"], codes["A"]])
Traceback (most recent call last):
...
ValueError: unloaded repeats the parcel at indices 1 and 2

```

The pair follows the change of ID. This behaviour is called **equivariance**. Changing only one scan could instead leave an ID missing. A missing, extra or duplicate ID invalidates the comparison, even when a reversal is already visible. The function raises `ValueError` in that case. It reserves `None` for a valid pair of scans in the same order.

In the paper’s [Example 8](https://www.labri.fr/perso/anca/Publications/bdmss11.pdf#page=6), a marker separates two blocks of data and the checker can guess a pair. Here the two arguments supply the boundary. A dictionary looks up positions and finds a specific pair of neighbours. This Python program can remember the entire scan. It makes no claim to do so with a fixed number of registers.

### How much do the two scans share?

In [Example 11, p. 9](https://www.mimuw.edu.pl/~bojan/papers/notes-July3.pdf#page=15) the lists have the same length and each list has no repeats. They can share some, all or none of their IDs. With one fixed sort of ID, a tuple of positions describes the sharing exactly. Read each new ID in the second list as `None`. The no-repeats condition means two such entries stand for two different new IDs.

```pycon
>>> from examples.parcels import scan_pattern
>>> scan_pattern(inbound, outbound)
(1, 2, 0)
>>> changed_load = [codes["C"], codes["A"], other]
>>> scan_pattern(inbound, changed_load)
(2, 0, None)
>>> scan_pattern(inbound, [other, Name(), Name()])
(None, None, None)

```

Why did we get `(1, 2, 0)` for the very same scans that gave `[2, 0, 1]` above? The two questions go in opposite directions. For each parcel **loaded**, `reversed_pair` looks up where it ended up. For each parcel **unloaded**, `scan_pattern` looks up where it came from. B arrived first and started at position 1.

The second result tells us C and A reappeared, in that order, and B did not. We can study this pattern even though an incomplete delivery fails the earlier check. With three items per list there are six ways to reorder a complete delivery, and 34 patterns when partial matches are included.

## Checkpoints

[Run and edit](examples/README.md#checkpoints) · [Trail checker](examples/checkpoints.py) · [Renaming implementation](src/nominal_sets/_tree.py) · [Tests](tests/test_checkpoints.py)

Two hikers scan a tag each time they reach a checkpoint. The outward route takes them from a gate across a bridge to a hill. If they return the same way, which tag should come immediately after the hill?

```pycon
>>> from nominal_sets import Name
>>> from examples.checkpoints import is_palindrome, return_map
>>> gate, bridge, hill = Name("gate"), Name("bridge"), Name("hill")
>>> route = (gate, bridge, hill, bridge, gate)
>>> is_palindrome(route)
True
>>> is_palindrome(route, middle_is_first=True)
False
>>> is_palindrome((gate, bridge, gate, bridge, gate), middle_is_first=True)
True

```

A **palindrome** reads the same in either direction. The bridge must come first on the way back, then the gate. You can predict this with a list used as a **stack**. Record the outward visits. To check the way back, remove the most recent entry first. The program uses one iterator over the trail. It fills the stack from the first half, skips the middle scan if there is one, then compares each remaining scan with the next value popped off the stack.

```pycon
>>> visits = list(route[:2])
>>> visits.pop() == bridge, visits.pop() == gate, visits
(True, True, [])
>>> is_palindrome((gate, bridge, bridge, gate))
True
>>> is_palindrome((), middle_is_first=True)
False

```

[Examples 14 and 15, p. 35](https://www.mimuw.edu.pl/~bojan/papers/notes-July3.pdf#page=41) explain both rules. The basic test accepts an empty trail and handles even lengths without skipping a scan. The second rule needs an odd length and a middle scan equal to the first. The book’s machine can try different guesses for the midpoint. We have a complete sequence, so its length tells us where to turn.

### The scanners disagree on labels

Suppose the bridge was scanned twice on the way out. The other scanner has completely different IDs. The two visits must still receive a single consistent translation. Supply each leg separately, leaving out any unpaired midpoint.

```pycon
>>> west, east = Name("W"), Name("E")
>>> going = (gate, bridge, bridge)
>>> returning = (west, west, east)
>>> translation = return_map(going, returning)
>>> translation.apply(going[::-1]) == returning
True
>>> translation.apply((gate, bridge)) == (east, west)
True
>>> return_map(going, (west, east, west)) is None
True
>>> return_map((gate, bridge), (west, west)) is None
True

```

The library’s `unify` looks for a permutation, a one-to-one renaming. The last two cases try to split one ID into two or merge two IDs into one. Both fail. A successful match is evidence of a **possible** translation. Even two lists of completely different IDs always match if they have the same length, no repeats and the same sort. You still need independent evidence to identify physical locations. This scanner comparison is an extension of the book’s problem.

## Balances

[Run and edit](examples/README.md#balances) · [Transfer planner](examples/balances.py) · [Support and swapping](src/nominal_sets/_tree.py) · [Tests](tests/test_balances.py)

North has three spare crates. East needs one and West needs two. Use negative amounts when crates leave and positive amounts when they arrive. Each row of the request is a pair of a depot ID and a signed change. The answer gives moves of the form `(sender, receiver, number_of_crates)`.

```pycon
>>> from nominal_sets import Name, support, swap
>>> from examples.balances import plan_transfers, net_changes
>>> north, east, west, hub = Name("N"), Name("E"), Name("W"), Name("H")
>>> request = ((north, -3), (east, 1), (west, 2))
>>> moves = plan_transfers(request)
>>> moves == ((north, east, 1), (north, west, 2))
True
>>> dict(net_changes(moves)) == dict(request)
True

```

Each move subtracts the same number from one depot as it adds to another. So all changes must add up to zero. Is that enough? If every depot can send to every other one and the declared supplies are available, yes. Pair the first remaining sender with the first receiver. Transfer the smaller of the available and needed amounts. At least one depot finishes with each step. The planner reads the totals in first-seen order. It carries just one outstanding request from sender to sender. If East needs five crates and North can supply only three, the next sender supplies up to the remaining two before moving on to West.

[Example 61, equation (8.1), p. 113](https://www.mimuw.edu.pl/~bojan/papers/notes-July3.pdf#page=119) describes the mathematical reason. Think of a vector as a table containing one number per depot, with all unmentioned numbers zero. Every zero-sum vector of this kind can be built by adding scaled differences of two depot entries. Our program works with whole crates, the integer-valued case over the rationals. It chooses a concrete list of moves. The book’s [proof on p. 114](https://www.mimuw.edu.pl/~bojan/papers/notes-July3.pdf#page=120) uses a different decomposition.

### Can a depot disappear from the answer?

```pycon
>>> through_hub = ((north, hub, 3), (hub, east, 1), (hub, west, 2))
>>> hub in support(through_hub), hub in support(net_changes(through_hub))
(True, False)
>>> dict(net_changes(through_hub)) == dict(net_changes(moves))
True
>>> plan_transfers(((hub, -1), (hub, 1)))
()
>>> plan_transfers(swap(request, north, hub)) == swap(moves, north, hub)
True

```

The **support** of these tuples is the set of IDs they mention. The hub appears in the moves. Once its receipts and shipments cancel, it disappears from the net changes. The planner adds repeated entries for each ID before deciding what to move. Converting a raw request with repeats to a dictionary would discard earlier amounts. Here `dict(request)` is safe because each ID occurs once.

The order of first appearances breaks ties. Consistent renaming preserves that order. Reordering a request can change the chosen moves even when the final totals agree. A request with a nonzero total raises `ValueError`. The planner does not calculate shipping costs or model travel constraints.

## Intervals

[Run and edit](examples/README.md#intervals) · [Schedule comparison](examples/intervals.py) · [Orbit keys](src/nominal_sets/_tree.py) · [Tests](tests/test_intervals.py)

Two meetings need the same room. A booking gives a room ID, a start time and an end time. Use integers or exact Python fractions in the same units. Each meeting occupies the time **strictly between** its endpoints. Can the second meeting start at the moment the first one ends?

```pycon
>>> from fractions import Fraction
>>> from nominal_sets import Name, orbit_key
>>> from examples.intervals import conflicts, ranked, schedule_key
>>> studio, office = Name("studio"), Name("office")
>>> touching = [(studio, 9, 11), (studio, 11, 12)]
>>> conflicts(touching)
()
>>> earlier = [(studio, 9, 11), (studio, Fraction(21, 2), 12)]
>>> conflicts(earlier)
((0, 1),)

```

The first timetable works. Moving the second start to 10½ creates a conflict between rows 0 and 1. The pairs in the result are row indices, counting from zero. [Example 81, p. 174](https://www.mimuw.edu.pl/~bojan/papers/notes-July3.pdf#page=180) builds the family of bounded open intervals. We use just the two endpoints to describe each one.

### When is the answer reusable?

[Example 38, p. 68](https://www.mimuw.edu.pl/~bojan/papers/notes-July3.pdf#page=74) treats rational times as ordered atoms. Two finite lists of times have the same **order type** if every comparison, including every tie, agrees. Sort all the different times together and replace each by its position in that sorted list. A tie gets one rank.

The book asks for an increasing bijection of *all* rational times. Why can we just compare ranks? List the times from each schedule in increasing order and match equal ranks. Join successive pairs of matched points with straight lines. Each line has a positive rational slope. Extend both ends with slope one. This gives a reversible change of clock on all rational times.

```pycon
>>> ranked(touching) == ((studio, 0, 1), (studio, 1, 2))
True
>>> ranked(earlier) == ((studio, 0, 2), (studio, 1, 3))
True
>>> today = [(office, 1, 7), (office, 3, 20)]
>>> schedule_key(today) == orbit_key(ranked(earlier))
True
>>> checked = {schedule_key(earlier): conflicts(earlier)}
>>> checked[schedule_key(today)]
((0, 1),)
>>> schedule_key(touching) in checked
False
>>> separate = [(studio, 1, 7), (office, 3, 20)]
>>> schedule_key(separate) in checked, conflicts(separate)
(False, ())

```

Why does this work? `ranked` handles the order of times. Then `orbit_key` can consistently rename room IDs while keeping the integer ranks fixed. This ranking step is local to the example. The core library has equality-based names and cannot treat an arbitrary `Fraction` as an ordered name. Apply nominal operations to the ranked rows.

A conflict depends only on whether the rooms agree and whether the later start precedes the earlier end. Both survive a matching key. The checker groups bookings by room and scans each group in start-time order. Once a booking starts at or after the current booking’s end, all later starts are safe too. The result uses the original row numbers in row order, so a matching key identifies the same clashes. Different keys can still give the same answer. A cache miss means we must check again. The key forgets durations and cannot price an hourly rental.

For two bookings there are 13 possible arrangements of the four endpoints once we require each start to precede its end. The bookings can share a room or use different rooms. We can check all 26 possibilities with four sample times. Every pattern uses at most four different points.

```pycon
>>> from itertools import combinations, product
>>> windows = list(combinations(range(4), 2))
>>> pairs = product(windows, windows, (studio, office))
>>> len({schedule_key([(studio, *one), (room, *two)]) for one, two, room in pairs})
26

```

## Testing

From the source folder, [set up a test environment](CONTRIBUTING.md#test-a-change). Run these commands with that environment’s Python.

```sh
python -m unittest tests.test_shifts tests.test_rotation tests.test_parcels -v
python -m unittest tests.test_checkpoints tests.test_balances tests.test_intervals -v
python -m unittest tests.test_book_properties -v
```

The first command checks concrete cases, including all four-slot requests over four IDs, all six-flash inputs over three colours and all permutations of five parcels. The second checks the additional lessons against concrete trails, depot requests and all 26 room and time patterns for two bookings. The [twelve Hypothesis properties](tests/test_book_properties.py) also generate longer logs, renamed schedules, colour changes, permutations, damaged scans, scanner translations, stock changes and exact rational times. Check that the last command reports twelve tests. A count of zero means you still need the test extra in that environment. These tests import the lessons, so you need the source alongside the installed library. The [wheel’s test inventory](PROPERTIES.md) counts only its own tests.

## Sources

* Mikołaj Bojańczyk, [*Slightly Infinite Sets*, 3 July 2025](https://www.mimuw.edu.pl/~bojan/papers/notes-July3.pdf). The table uses the printed pages and links into the corresponding pages of the 210-page file. The programs are teaching adaptations. The PDF is separate.
* The earlier [15 April 2017 draft](https://www.mimuw.edu.pl/~bojan/upload/main-2.pdf) is cited for the three-shift condition in [Example 1, item 5](https://www.mimuw.edu.pl/~bojan/upload/main-2.pdf#page=4) and [Exercise 1](https://www.mimuw.edu.pl/~bojan/upload/main-2.pdf#page=7). The July exercise deals with neighbours.
* Mikołaj Bojańczyk, [*Orbit-Finite Sets and Their Algorithms*](https://doi.org/10.4230/LIPIcs.ICALP.2017.1), ICALP 2017. [§3.1, Example 1, equation (2)](https://drops.dagstuhl.de/storage/00lipics/lipics-vol080-icalp2017/LIPIcs.ICALP.2017.1/LIPIcs.ICALP.2017.1.pdf#page=3) supplies the cyclic comparison. The shift planner adapts the finite-pattern argument behind [Figure 3](https://drops.dagstuhl.de/storage/00lipics/lipics-vol080-icalp2017/LIPIcs.ICALP.2017.1/LIPIcs.ICALP.2017.1.pdf#page=8) and [Theorem 13](https://drops.dagstuhl.de/storage/00lipics/lipics-vol080-icalp2017/LIPIcs.ICALP.2017.1/LIPIcs.ICALP.2017.1.pdf#page=12) to a directed search for a shortest schedule.
* Mikołaj Bojańczyk, Claire David, Anca Muscholl, Thomas Schwentick and Luc Segoufin, [*Two-Variable Logic on Data Words*](https://doi.org/10.1145/1970398.1970403), [Example 8, manuscript page 6](https://www.labri.fr/perso/anca/Publications/bdmss11.pdf#page=6). This is the direct source for the parcel problem. The lamp, staff and parcel stories are illustrations for this package.

| Lesson | July 2025 passage | What the program adds |
|---|---|---|
| [Shifts](#shifts) | [Example 13, p. 11](https://www.mimuw.edu.pl/~bojan/papers/notes-July3.pdf#page=17), [Theorem 1.9, p. 12](https://www.mimuw.edu.pl/~bojan/papers/notes-July3.pdf#page=18), [Exercise 16, p. 19](https://www.mimuw.edu.pl/~bojan/papers/notes-July3.pdf#page=25), [Example 88, p. 184](https://www.mimuw.edu.pl/~bojan/papers/notes-July3.pdf#page=190) | Solve the neighbour exercise and construct a shortest rota under the separate triple rule. |
| [Rotation](#rotation) | [Example 27, p. 53](https://www.mimuw.edu.pl/~bojan/papers/notes-July3.pdf#page=59), [Definition 4.8, p. 56](https://www.mimuw.edu.pl/~bojan/papers/notes-July3.pdf#page=62) | Compare camera recordings with or without repeated colours. |
| [Parcels](#parcels) | [Example 11, p. 9](https://www.mimuw.edu.pl/~bojan/papers/notes-July3.pdf#page=15) | Describe partial overlap, then find a reversal for the complete-scan problem in the paper. |
| [Checkpoints](#checkpoints) | [Examples 14–15, p. 35](https://www.mimuw.edu.pl/~bojan/papers/notes-July3.pdf#page=41) | Use a known midpoint and find a translation between scanner IDs. |
| [Balances](#balances) | [Example 61, pp. 113–114](https://www.mimuw.edu.pl/~bojan/papers/notes-July3.pdf#page=119) | Construct positive whole-crate transfers using a stated tie-break. |
| [Intervals](#intervals) | [Example 38, p. 68](https://www.mimuw.edu.pl/~bojan/papers/notes-July3.pdf#page=74), [Example 81, p. 174](https://www.mimuw.edu.pl/~bojan/papers/notes-July3.pdf#page=180) | Combine equal room IDs and ordered endpoints to reuse overlap checks. |
