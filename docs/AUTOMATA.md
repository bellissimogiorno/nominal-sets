# Recognising words over an infinite alphabet

**Which log catches the mistake?** A website records a session ID for each visit. Accept a log if it has exactly three entries and the last ID repeats **either** of the first two. A programmer saves memory by keeping only the first ID for comparison.

| Log | What the last ID repeats | Should we accept? | Keeping only the first ID |
|---|---|---|---|
| `[17, 42, 17]` | The first | Yes | Yes |
| `[17, 42, 53]` | Neither | No | No |
| `[17, 42, 42]` | The second | Yes | No |

The third log exposes the bug. A test suite containing just the first two would miss it. Would changing 17 to 8 and both 42s to 91 change the verdict? No. For a log of three visits both checkers care only about **which entries agree**.

Call the first ID `a`, the next distinct one `b` and so on. Both `[17, 42, 42]` and `[8, 91, 91]` have the pattern `abb`. This way of thinking lets us search for a disagreement even when there is no limit on the number of possible IDs.

[Guided experiment](../examples/README.md#automata) · [Script](../examples/automata.py) · [Implementation](../src/nominal_sets/automata.py) · [Property tests](../src/nominal_sets/properties/automata.py) · [Sources](#reading-and-tests)

Run `python3 -m examples automata --shell` beside `pyproject.toml`. On Windows, use `py -3` instead of `python3`. Look for `A shortest distinguishing word is abb`. No shorter log could separate these two checkers because they both reject everything shorter than three entries. Keep the Python prompt open for the experiments below.

## Try the recogniser

Our **automaton** is a checker that reads one entry at a time. An ID is one letter of its alphabet. In the code, supply a `Name` for each distinct ID. Reuse it whenever that session returns. In this test even the display labels are identical, so guessing by label would give the wrong result.

```pycon
>>> from nominal_sets import Name
>>> from nominal_sets.automata import Automaton, State
>>> from examples.automata import third_repeats as build_checker
>>> x, y, z = Name("id"), Name("id"), Name("id")
>>> x == y, y == Name("id")
(False, False)
>>> check = build_checker()
>>> check.accepts([x, y, y]), check.accepts([x, y, z])
(True, False)
>>> check.accepts([x, x, x]), check.accepts([x, x, x, x])
(True, False)
>>> check.run([z, y]) == State("two", (z, y))
True

```

Both lines that call `check.accepts` produce `(True, False)`, for different reasons. In the first test, `[x, y, y]` has the pattern `abb`, whereas `[x, y, z]` has three distinct IDs. In the second test, three copies of `x` are accepted but a fourth makes the word too long.

A **word** is a finite sequence of events in order. Supply a list, tuple or iterator of names. For example, `check.accepts(iter([x, y, y]))` reads the three events once. Passing a set, dictionary or string directly raises `TypeError`. A set would already have lost the second visit to `y`. For the empty word use `()`.

The call to `check.run` looks inside the checker after two entries. Its **state** contains a label (`"two"`) and two storage slots, called **registers**. The first holds `z` and the second holds `y`. The order matters when a rule refers to a particular slot.

How many different kinds of state can we reach after two entries? Imagine renaming IDs consistently, keeping distinct IDs distinct. Some IDs may keep their names. Every pair of equal IDs can be turned into every other equal pair this way. Every pair of distinct IDs can be turned into every other distinct pair. We call each such family an **orbit**.

That explains the six rules in [`third_repeats`](../examples/automata.py), which we imported as `build_checker`. One rule stores the first ID. Two rules record whether the second matches the first. If they matched, there is one way to repeat an ID at the third visit. If they differed, there are two. Every missing case rejects the log.

## Compare two specifications

Use the [recogniser session](#try-the-recogniser) above. It defines `check`, the letters `x` and `y` and the constructors for the second machine.

Build the faulty one-register checker from the opening table. Read each row as “given this state and this next ID, move to this new state”. For example, `(one, y, two)` means that a different ID has arrived. Look at the definition of `two`. Which ID survives?

```pycon
>>> start, yes = State("start"), State("yes")
>>> one, two = State("one", (x,)), State("two", (x,))
>>> faulty = Automaton(start, [
...     (start, x, one),
...     (one, x, two),
...     (one, y, two),
...     (two, x, yes),
... ], accepting=[yes])
>>> faulty.run([x, y]) == State("two", (x,))
True
>>> word = check.distinguish(faulty)
>>> i, j, k = word
>>> i != j and j == k
True
>>> check.accepts(word), faulty.accepts(word)
(True, False)
>>> check.distinguish(build_checker()) is None
True

```

The register still holds `x`. In the third row `y` stands for **any** letter distinct from the stored `x`. Even the names returned by `distinguish` can be new. We recognise `abb` by checking `i != j and j == k`, then replay the actual word on both machines.

**Would keeping only the second ID fix it?** Try `[x, y, x]`. Keeping only `y` now loses a match. The full checker needs to handle both ways to repeat an ID.

The transition table specialises the idea behind [`OrbitMap`](../src/nominal_sets/_orbit.py). Number the distinct IDs in the registers and the new input in order of first use. For example, registers `(x, x)` and input `y` give the pattern `(0, 0, 1)`. To store `(y, x)`, copy slots `(1, 0)`. The same rule on `(a, a)` and `b` stores `(b, a)` whenever `a != b`.

A transition can only store letters it reads or already remembers. The constructor rejects duplicate patterns, even if the placeholders have different names. A missing transition enters a permanent rejecting state, shown by `run` as `None`. The initial state must have no registers. Each accepting state stands for its entire orbit.

To give IDs their own category, called a **sort**, pass `sort="session"` to `Automaton` or `build_checker` and create every letter with `Name(sort="session")`. Both machines in a comparison must use the same sort.

## Why the search finishes

* `shortest_word()` searches for a state that accepts. It returns `None` if the language is empty.
* `distinguish(other)` searches pairs of states for a disagreement. It returns `None` if both machines accept exactly the same words.
* The empty tuple `()` is a real witness whenever the initial state already satisfies the search.

At any step, try each distinct letter currently in a register of **either** machine and one **fresh** letter, different from every remembered letter. A swap exchanging any two fresh choices fixes the current registers, so both choices lead to the same orbit. There is no need to test a fixed sample of the infinite alphabet.

The search tries short words before long ones. This is called breadth-first search. It visits each orbit at most once and skips branches where both machines have permanently rejected. A finite table fixes the possible control labels and bounds the number of registers. Only finitely many equality patterns fit into them.

**Why compare a pair of states together?** Imagine two checkers each remembering one ID. Taken separately, each has just one kind of one-ID memory. Together they might remember the same ID or two different ones. The next visit could match both or just one. Try both ways of computing a key.

```pycon
>>> from nominal_sets import orbit_key
>>> left, right = State("one", (x,)), State("one", (y,))
>>> orbit_key(left) == orbit_key(right)
True
>>> orbit_key((left, left)) == orbit_key((left, right))
False

```

The search uses the second method, a **single key for the pair**. Nominal Sets assigns the same key to states that agree up to a uniform renaming of their IDs. Each queued path stores its last letter and a link to its prefix. Two continuations can share that prefix. On finding a witness the search follows the links backwards and reverses the letters once.

The decision procedure is exact for this deterministic model with equality tests and no distinguished constants. The number of equality patterns can grow quickly with the register count.

## Reading and tests

- Mikołaj Bojańczyk, Bartek Klin and Sławomir Lasota, [Automata theory in nominal sets](https://doi.org/10.2168/LMCS-10(3:4)2014), 2014. [Example 3.2](https://www.cs.ox.ac.uk/people/bartek.klin/papers/lmcs14.pdf#page=8) supplies the three-letter language. Our missing-rule convention implements its rejecting state.
- Mikołaj Bojańczyk and Szymon Toruńczyk, [Imperative Programming in Sets with Atoms](https://doi.org/10.4230/LIPIcs.FSTTCS.2012.4), 2012. [Examples 5 and 6](https://drops.dagstuhl.de/storage/00lipics/lipics-vol018-fsttcs2012/LIPIcs.FSTTCS.2012.4/LIPIcs.FSTTCS.2012.4.pdf#page=10) explain reachability and an emptiness test for nondeterministic automata. The Python search uses deterministic machines with equality tests. It also records shortest witnesses for acceptance and disagreement.

Run `python tests/test_automata.py` from the project root to check both recognisers on every word of length zero through four over four letters. That covers every equality pattern up to length four.

With the test extra installed, run `python -m nominal_sets.properties automata -v`. The Hypothesis tests vary which two-letter equality patterns a machine accepts. They also generate pairs of one-register machines. A separate interpreter searches their concrete product using three integers. Two registers can remember at most two different letters between them, leaving a third available for every fresh transition. The tests compare shortest distances and replay every reported witness.

A further property builds a machine that remembers an entire prefix and accepts exactly one word up to renaming. It compares the positions at which each letter first appears. For example, both `abacb` and `xyxzy` give `[0, 1, 0, 3, 1]`. A shortest word must reproduce that pattern, even when the repeated letters are far apart.

---

[Guide index](README.md) · [All short exercises](../examples/README.md#choose-a-script) · [Project home](../README.md)
