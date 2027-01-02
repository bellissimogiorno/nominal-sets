# Three uses of nominal sets beyond syntax

**Read two logs, `A B B` and `X Y Y`.** Does the final session ID repeat an earlier one? Yes in both. What about `X Y Z`? No. You can erase the spelling of each ID as long as you preserve which entries match.

That idea also helps a listener recognise a private address when it is used again, or a registration desk describe every badge still available. Each case study asks which names the program must remember and which it can change together.

Murdoch J. (Jamie) Gabbay’s [*Foundations of nominal techniques*](https://doi.org/10.2178/bsl/1305810911) develops permutations and support (§2.4), abstraction (§3) and the fresh-name quantifier (§6). The [author’s PDF](https://gabbay.org.uk/papers/fountl.pdf) includes the definitions and proofs. These ideas suggest a practical question for each example. Which names must we remember, and which can we rename together without changing the answer?

Each Python case study implements a small part of the model in the cited papers. The last column links to tests that check the results independently on small inputs.

| Example | Question answered | Main nominal operation | Independent test |
|---|---|---|---|
| [Automata](AUTOMATA.md) · [script](../examples/automata.py) · [implementation](../src/nominal_sets/automata.py) | What is the shortest input that distinguishes two specifications? | Product states up to a single renaming | [Three concrete letters for two one-register machines](../src/nominal_sets/properties/automata.py) |
| [π-calculus](PI.md) · [script](../examples/pi.py) · [implementation](../src/nominal_sets/pi.py) | Who can use a channel after it has been sent? | Restriction, fresh opening and capture-avoiding substitution | [Count enabled pairs and enumerate assignments in a race](../src/nominal_sets/properties/pi.py) |
| [π-calculus in FM](PI_FM.md) · [script](../examples/pi_fm.py) · [implementation](../src/nominal_sets/pi_fm.py) | Can an observer recognise a second use of a private name? | One abstraction covers the action and continuation | [Equality patterns of sequences of integers](../src/nominal_sets/properties/pi_fm.py) |
| [Logic](LOGIC.md) · [script](../examples/logic.py) · [implementation](../src/nominal_sets/logic.py) | Which of infinitely many names satisfy a predicate? | Finite support and one fresh representative | [Truth tables with two extra names for nested binary queries](../src/nominal_sets/properties/logic.py) |

For a first experiment, run `python -m examples automata` beside `pyproject.toml` with Python 3.10 or later. Look for `abb`. Two machines disagree because only one remembers the second letter. Follow the links in the first column to try the other experiments.

For an engineering example, try [Which 2 stops the loop?](LOOP.md). A changed reference survives a numerical test. See how abstraction makes the difference visible before either program runs. Use `python -m examples loop --shell`. The [ONNX extension](../optional/onnx_loop/README.md) is optional.

## 1. Automata over an infinite alphabet

In [*Automata theory in nominal sets*](https://doi.org/10.2168/LMCS-10(3:4)2014), Mikołaj Bojańczyk, Bartek Klin and Sławomir Lasota give a particularly small deterministic machine in [Example 3.2](https://www.cs.ox.ac.uk/people/bartek.klin/papers/lmcs14.pdf#page=8). A word has to contain exactly three letters. Its last letter must repeat either the first or the second. The recogniser needs to remember concrete letters, yet it needs only two patterns for the pair it remembers. The letters coincide or they differ.

Nominal Sets specialises the `OrbitMap` idea to a table of register patterns. Its search adapts the reachability and emptiness constructions in Bojańczyk and Szymon Toruńczyk's [*Imperative Programming in Sets with Atoms*](https://doi.org/10.4230/LIPIcs.FSTTCS.2012.4), [Examples 5 and 6](https://drops.dagstuhl.de/storage/00lipics/lipics-vol018-fsttcs2012/LIPIcs.FSTTCS.2012.4/LIPIcs.FSTTCS.2012.4.pdf#page=10). The Python version compares two deterministic machines. In their product, a letter may be stored by both. One joint orbit key preserves that information. Separate keys could lose it. Breadth-first traversal records enough information to replay a shortest witness. An empty tuple is a genuine witness when the machines disagree before reading any input.

The search decides equivalence in this finite-rule deterministic model with equality, one sort and no distinguished constants. An arbitrary Python transition callback would provide no guarantee that the state space has finitely many orbits.

Run `python -m examples automata`. The [guide](AUTOMATA.md) shows how to compare two similar specifications.

## 2. A private reply channel

Robin Milner, Joachim Parrow and David Walker's [*A Calculus of Mobile Processes, I*](https://doi.org/10.1016/0890-5401(92)90008-4) models systems in which [communicating a name changes which processes can interact](https://www.pure.ed.ac.uk/ws/portalfiles/portal/16426053/A_Calculus_of_Mobile_Processes_I.pdf#page=2). Jesper Bengtson and Parrow's [*Formalising the π-calculus using nominal logic*](https://doi.org/10.2168/LMCS-5(2:16)2009) gives a nominal account of the binding rules. Their [Figure 2](https://lmcs.episciences.org/832/pdf#page=21) includes the freshness condition for moving a restriction across parallel composition.

The Python example sends a private reply address to a server. Both parties need the same address for the next communication. A sibling process that happened to use the original Python token must remain independent. Opening each restriction freshly before combining active processes makes that distinction explicit. An input binds the received name only in its continuation.

The implementation enumerates internal synchronisations in finite synchronous processes and can explore the terminal states of a race. Each communication consumes two prefixes. An explicit silent step consumes one. The search keeps parallel order observable and compares states up to bound renaming.

Run `python -m examples pi`. The [guide](PI.md) inspects the intermediate scope and the effect of a competing receiver.

### A second view of communication in FM

In [*The π-Calculus in FM*](https://doi.org/10.1007/978-94-017-0253-9_10) (2003), Murdoch J. Gabbay puts the action and the resulting process under one name abstraction. A private channel sent to the outside world may recur in the next action. An observer can now tell whether two messages carry the same channel. That information is absent from a search limited to internal communication.

The [FM case study](PI_FM.md) uses the same process syntax as the private reply example. In [§3.2 of the author’s reading edition](https://gabbay.org.uk/papers/picfm.html), see Figure 1 for the labelled transitions. Equations (18) and (19) and the paragraph after (19) explain the early and late comparisons. The quantifier over possible input names connects this construction to the next example. Run `python -m examples pi_fm`.

## 3. Queries over infinitely many names

Eryk Kopczyński and Szymon Toruńczyk's [*LOIS: Syntax and Semantics*](https://doi.org/10.1145/3009837.3009876) ([POPL 2017 abstract](https://popl17.sigplan.org/details/POPL-2017-papers/3/LOIS-syntax-and-semantics)) shows how finite descriptions can make computation with infinite sets possible. This example specialises that idea to equality atoms and unary predicates.

If a finite set supports a predicate, swapping any two names of the same sort outside that set leaves the predicate unchanged. Both names must receive the same Boolean answer. The answer set is therefore finite or has finite complement, as in [Gabbay’s Cambridge thesis, Corollary 9.4.4](https://gabbay.org.uk/papers/theida.pdf#page=41). His [some/any theorem, Theorem 6.5](https://gabbay.org.uk/papers/fountl.pdf#page=26), explains why one fresh name suffices to determine the answer outside the support.

The example reserves two badges. Every *fresh* badge is available, yet *some* badges are taken.

The full calculation takes at most one call per declared name of the query sort plus one. A predicate must terminate, respect the declared support and return a Boolean. The implementation uses ordinary Python predicates. It does not implement the full LOIS language or depend on a solver.

Run `python -m examples logic`. The [guide](LOGIC.md) also demonstrates how reversing the order of two quantifiers can change the answer.

## Six experiments from Slightly Infinite Sets

The [reading guide](SLIGHTLY_INFINITE.md) maps six programs to Mikołaj Bojańczyk’s [3 July 2025 draft](https://www.mimuw.edu.pl/~bojan/papers/notes-July3.pdf). Compare what a checker must remember in a [shift pattern](../examples/shifts.py), a [loop of coloured flashes](../examples/rotation.py) or [two parcel scans](../examples/parcels.py).

Three other examples use different kinds of structure. A [checkpoint trail](../examples/checkpoints.py) needs a stack to match the return in reverse order in a single pass once the midpoint is known. [Stock transfers](../examples/balances.py) show how a depot can disappear from the support when its gains and losses cancel. [Room bookings](../examples/intervals.py) combine IDs with ordered times. Renaming rooms preserves every clash. Changing the order of two times can introduce one.

## Other candidates

* Fernández and Gabbay's [*Nominal Rewriting*](https://doi.org/10.1016/j.ic.2006.12.002) distinguishes [unknown terms in rewrite patterns from atoms in the program](https://gabbay.org.uk/papers/nomr-jv.pdf#page=9). It would support a useful future case study in compiling rules. Here it would overlap with the existing examples of rewriting, matching and reduction.
* Abramsky, Ghica, Murawski, Ong and Stark's [*Nominal Games and Full Abstraction for the Nu-Calculus*](https://doi.org/10.1109/LICS.2004.1319609) studies fresh names in plays and strategies. [Remark 4.5](https://homepages.inf.ed.ac.uk/stark/nominalgames.pdf#page=6) explains which names must stay fixed when comparing two plays. An executable treatment that explains the underlying game semantics would need a larger interface and more mathematical background than the three examples above.

The [scripts](../examples/README.md) run from the unpacked project root without installation. With the test extra, run `python -m nominal_sets.properties` followed by `automata`, `pi`, `pi_fm`, `logic` or `functions` to check one group.

---

[Guide index](README.md) · [All short exercises](../examples/README.md#choose-a-script) · [Project home](../README.md)
