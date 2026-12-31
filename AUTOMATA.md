# Recognising words over an infinite alphabet

A stream contains session identifiers. Can you recognise a burst of exactly three events in which the third identifier repeats one of the first two? A table listing every identifier would never be complete. A table listing how identifiers can coincide needs just six rules.

[Guided experiment](examples/README.md#automata) · [Script](examples/automata.py) · [Implementation](src/nominal_sets/automata.py) · [Property tests](src/nominal_sets/properties/automata.py) · [Sources](#reading-and-tests)

From the unpacked project root, run `python -m examples automata`. Look for `A shortest distinguishing word is abb`. The script tests two recognisers. One remembers both earlier identifiers and accepts `abb`. The other forgets the second identifier, so it misses the repeated `b`.

[Install the library](examples/README.md#install-for-your-own-programs) and start Python in that same directory to follow the session.

## Try the recogniser

Reuse a `Name` to repeat an identifier. Two names with the same display hint are still distinct letters.

```pycon
>>> from nominal_sets import Name
>>> from nominal_sets.automata import Automaton, State
>>> from examples.automata import third_repeats
>>> a, b, c = Name("id"), Name("id"), Name("id")
>>> machine = third_repeats()
>>> machine.accepts([a, b, b]), machine.accepts([a, b, c])
(True, False)
>>> machine.accepts([a, a, a]), machine.accepts([a, a, a, a])
(True, False)
>>> machine.run([c, b]) == State("two", (c, b))
True

```

The pair `(True, False)` has two different explanations. In the first test, `b` repeats and `c` is new. In the second test, three copies of `a` are accepted but a fourth makes the word too long.

A **word** is a finite sequence of events in order. Supply a list, tuple or iterator of names. For example, `machine.accepts(iter([a, b, b]))` reads the three events once. Passing a set, dictionary or string directly raises `TypeError`. A set would already have lost the second visit to `b`. For the empty word use `()`.

A state consists of a control label and a tuple of registers, the places where the machine remembers earlier letters. At the second event the machine can remember any ordered pair. Under uniform renaming there are just two kinds of pair, equal and distinct. Each kind is called an *orbit*. The two registers must preserve both equality and order.

## Compare two specifications

Use the [recogniser session](#try-the-recogniser) above. It defines `machine`, the letters `a` and `b` and the constructors for the second machine.

Suppose a developer interprets the specification as “the last identifier must match the first”. This needs just one register.

```pycon
>>> start, yes = State("start"), State("yes")
>>> one, two = State("one", (a,)), State("two", (a,))
>>> first_only = Automaton(start, [
...     (start, a, one),
...     (one, a, two),
...     (one, b, two),
...     (two, a, yes),
... ], accepting=[yes])
>>> word = machine.distinguish(first_only)
>>> x, y, z = word
>>> x != y and y == z
True
>>> machine.accepts(word), first_only.accepts(word)
(True, False)
>>> machine.distinguish(third_repeats()) is None
True

```

Each row gives a current state, a letter and the next state. The names in a row serve as placeholders for an equality pattern. In the third row, `b` means any letter distinct from the stored `a`. The next state keeps the old letter in its register.

The transition table uses [`OrbitMap`](src/nominal_sets/_orbit.py) to transport the result to the actual input names. A transition can only store letters it reads or already remembers. The constructor rejects duplicate patterns, even if the placeholders have different names. A missing transition enters a permanent rejecting state, shown by `run` as `None`. The initial state must have no registers. Each accepting state stands for its entire orbit.

For a sorted alphabet pass `sort="session"` to `Automaton` or `third_repeats` and create every letter with `Name(sort="session")`. Both machines in a comparison must use the same sort.

## Why the search finishes

* `shortest_word()` searches for a state that accepts. It returns `None` if the language is empty.
* `distinguish(other)` searches pairs of states for a disagreement. It returns `None` if both machines accept exactly the same words.
* The empty tuple `()` is a real witness whenever the initial state already satisfies the search.

At any step, try each distinct letter currently in a register and one fresh letter. A swap exchanging any two fresh choices fixes the current registers, so both choices lead to the same orbit. There is no need to test a fixed sample of the infinite alphabet.

Breadth-first search visits each reachable orbit once. A finite table gives finitely many controls and a bound on the number of registers. There are finitely many equality patterns across those registers. This argument also works for a pair of machines, provided we take a **single** `orbit_key((left, right))`. Computing two keys separately would lose whether the machines remember the same letter. Each queued path stores its last letter and a link to its prefix. Two continuations can share that prefix. On finding a witness the search follows the links backwards and reverses the letters once.

The decision procedure is exact for this deterministic model with equality tests and no distinguished constants. The number of equality patterns can grow quickly with the register count.

## Reading and tests

- Mikołaj Bojańczyk, Bartek Klin and Sławomir Lasota, [Automata theory in nominal sets](https://doi.org/10.2168/LMCS-10(3:4)2014), 2014. [Example 3.2](https://www.cs.ox.ac.uk/people/bartek.klin/papers/lmcs14.pdf#page=8) supplies the three-letter language. Our missing-rule convention implements its rejecting state.
- Mikołaj Bojańczyk and Szymon Toruńczyk, [Imperative Programming in Sets with Atoms](https://doi.org/10.4230/LIPIcs.FSTTCS.2012.4), 2012. [Examples 5 and 6](https://drops.dagstuhl.de/storage/00lipics/lipics-vol018-fsttcs2012/LIPIcs.FSTTCS.2012.4/LIPIcs.FSTTCS.2012.4.pdf#page=10) explain reachability and an emptiness test for nondeterministic automata. The Python search uses deterministic machines with equality tests. It also records shortest witnesses for acceptance and disagreement.

Run `python tests/test_automata.py` from the project root to check both recognisers on every word of length zero through four over four letters. That covers every equality pattern up to length four.

With the test extra installed, run `python -m nominal_sets.properties automata -v`. The Hypothesis tests vary which two-letter equality patterns a machine accepts. They also generate pairs of one-register machines. A separate interpreter searches their concrete product using three integers. Two registers can remember at most two different letters between them, leaving a third available for every fresh transition. The tests compare shortest distances and replay every reported witness.

A further property builds a machine that remembers an entire prefix and accepts exactly one word up to renaming. It compares the positions at which each letter first appears. For example, both `abacb` and `xyxzy` give `[0, 1, 0, 3, 1]`. A shortest word must reproduce that pattern, even when the repeated letters are far apart.
