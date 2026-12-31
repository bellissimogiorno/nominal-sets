# Eighteen experiments with names

Choose a question below. Every lesson starts with a problem you can understand using ordinary Python. The scripts build their own examples. You can start with any one of them. Each experiment links to the script you run, the Python implementation, the guide and the original paper or program. The [literature survey](../STUDIES.md) explains how the models were chosen.

## Run your first example

Open a terminal beside `pyproject.toml` in the repository or unpacked source archive. Use Python 3.10 or later. All eighteen lessons work offline without installation. The [examples package](__init__.py) is part of the source distribution. Its [runner](__main__.py) chooses the script and starts the optional Python prompt.

| What would you like to do? | macOS or Linux | Windows PowerShell |
|---|---|---|
| Watch the route lesson | `python3 -m examples` | `py -3 -m examples` |
| Change the stops yourself | `python3 -m examples --shell` | `py -3 -m examples --shell` |
| Explore a Python function | `python3 -m examples functions --shell` | `py -3 -m examples functions --shell` |
| See the choices | `python3 -m examples --list` | `py -3 -m examples --list` |
| Watch all eighteen | `python3 -m examples --all` | `py -3 -m examples --all` |

**Only have the wheel?** Try `python -m nominal_sets` and the [library recipes](../README.md#try-it-in-python). To run the lessons, get the matching source archive.

## Choose a script

Use the filename without `.py` in place of `functions` in the command above. Click a filename for the source, or click a question for a guided experiment. The final column shows a result to look for as the script runs.

| Source | Experiment | Part of the output |
|---|---|---|
| [route.py](route.py) | [Which stops change if I change the starting point?](#route) | `['home', 'park', 'home']` |
| [functions.py](functions.py) | [Can I change just the value a Python function remembers?](#functions) | `('y', 'x')` |
| [private_graph.py](private_graph.py) | [Can two paths share their endpoints and keep separate relays?](#private_graph) | `start → relay2` |
| [assembly.py](assembly.py) | [Why does a calculator double 3 and then return 3?](#assembly) | `Swap v and w, then return w → 3` |
| [automata.py](automata.py) | [Does the last event in a log repeat an earlier session ID?](#automata) | `A shortest distinguishing word is abb` |
| [shifts.py](shifts.py) | [How soon can two workers return in the opposite order?](#shifts) | `len(plan) gives 6` |
| [rotation.py](rotation.py) | [Do two cameras see the same repeating signal?](#rotation) | `accepts(first + reflected)  gives False` |
| [parcels.py](parcels.py) | [Which pair of parcels came out in the opposite order?](#parcels) | `pair == (a, b) gives True` |
| [checkpoints.py](checkpoints.py) | [Did the hikers retrace their steps?](#checkpoints) | `rename.apply((a, b)) == (y, x) gives True` |
| [balances.py](balances.py) | [How can a depot handle three crates and finish with no change?](#balances) | `support(net_changes(via)) == {a, b, c} gives True` |
| [intervals.py](intervals.py) | [Can a booking app reuse an earlier check for room clashes?](#intervals) | `cache[schedule_key(new)] gives ((0, 1),)` |
| [logic.py](logic.py) | [How can three checks cover infinitely many possible badges?](#logic) | `Is every fresh name available? True` |
| [idealised_eutxo.py](idealised_eutxo.py) | [Who checks whether a counter can jump from 7 to 9?](#idealised_eutxo) | `After funding, 0 inputs are pending.` |
| [pi.py](pi.py) | [If two senders race for one reader, which message gets through?](#pi) | `Outcome 1 leaves message b waiting.` |
| [pi_fm.py](pi_fm.py) | [Can a listener tell whether a sender reused an address?](#pi_fm) | `send r, then send r again` |
| [untyped_lambda.py](untyped_lambda.py) | [How can a local parameter steal the first input?](#untyped_lambda) | `(λx.λy.x) y → λz.y` |
| [system_f.py](system_f.py) | [How do you calculate 2 + 3 using only functions?](#system_f) | `Decoded as 5` |
| [no_lf.py](no_lf.py) | [Where was a variable declared? How many times can I use a ticket?](#no_lf) | `Final evidence OfLit(value=0)` |

## Try the experiments

With `--shell`, the program runs first, then leaves you at a real Python prompt (`>>>`). Its functions, imported classes and the objects it just made are ready. You can read the code in `main()` alongside the output. Use `dir()` to see their names. In the route lesson try `type(route)` and `help(route.instantiate)`.

Choose a lesson below. Run the **terminal** command, wait for `>>>` and type the **Python** lines one at a time. The comment after `#` gives the expected answer. You can leave the comments out. An assignment produces no output. To start again or change lessons, type `exit()` and run a new terminal command. The commands use `python` below. Use `python3` or `py -3` as above if needed.

### route

[Script](route.py) · [Implementation](../src/nominal_sets/_core.py) · [Guide](../CORE.md#names-in-python-data) · [Gabbay, abstraction (§3)](https://doi.org/10.2178/bsl/1305810911)

Run `python -m examples route --shell` in your terminal.

**Can you change only the two stops?** A `Name` marks one decision that you can use more than once. `Abs` binds that marker in a template. The button has a string for a label. What will happen to the label when you fill in the stops?

```python
route.instantiate("work")  # {'hops': ['work', 'park', 'work'], 'button': 'start'}
route.instantiate("work")["button"]  # 'start'
start == other  # False
mixed.instantiate("home") == ["home", other]  # True
support(mixed) == {other}  # True
```

The two stops used the very same marker. The list in `mixed` contains two markers, both labelled `"start"`. Only the first is bound, so the second remains free. `support` finds the markers that are still free. [Build the route from scratch](#follow-the-first-run) or [fill the addresses in a delivery](../README.md#prepare-a-delivery-for-export).

### functions

[Script](functions.py) · [Function wrappers](../src/nominal_sets/functions.py) · [Guide](../FUNCTIONS.md) · [Substitution](../src/nominal_sets/_tree.py) · [Gabbay, Theorem 2.33](https://doi.org/10.2178/bsl/1305810911)

Run `python -m examples functions --shell` in your terminal.

**Which value comes from the caller?** The Python function `pair` remembers `x`. When you call `pair(y)`, the caller supplies only the second item. The wrapper `renamed` remembers `y` instead. Predict both results before you try them.

In step 5 the script puts `pair` into a ticket form. A **callback** is a function you supply now for someone to call later. The form uses the same `x` as a placeholder for a ticket ID. Did the callback accidentally start remembering that ticket ID?

```python
renamed(y) == (y, y)  # True
pair(y) == (x, y)  # True
swap(pair(x), x, y) == (y, y)  # True
swap(pair, x, y)(x) == (y, x)  # True
Abs(x, explicit).instantiate("from me")("from you")  # ('from me', 'from you')
incoming(ticket) == (x, ticket)  # True
incoming(ticket) == (ticket, ticket)  # False
second_id, (second_marker, second_call) = filled_pair.open()
second_marker == second_id and second_id != ticket  # True
second_call(ticket) == (x, ticket)  # True
number, handler = filled_pair.instantiate(42)
number == 42 and handler(number) == (x, 42)  # True
handler("hello") == (x, "hello")  # True
support(form.instantiate(explicit)) == {x}  # True
```

Look at the parentheses in the two calls to `swap`. In one, Python builds the tuple first, then exchanges every `x` and `y` in the tuple. In the other, you change the **function** and only then pass the argument. The shell's `pair` was created inside `main()`, where `x` is local. If you type the lambda again at the prompt, it will look up the prompt's `x` each time you call it.

In the fifth line `Abs(x, explicit)` binds the value the function remembers. You can change it to `"from me"` because `explicit` keeps that value separate from the code.

In the ticket form the order is different. The inner `Abs` already binds the ticket placeholder **before** you supply `pair`. Each opening chooses a different ID. Even if you pass the first ticket to the second callback, the callback still remembers the original `x`. Both IDs can display the hint `x`. Compare the objects themselves.

If you already know the ticket number, use `instantiate(42)` in place of `open()`. The form gives you the number and a function. The number reaches that function only when you call `handler(number)`. Try passing `"hello"` instead. Compare the result with `with_number("hello")` in step 4, where the function itself remembers 42.

The final line supplies `explicit` instead of `pair` so `support` can see that the original `x` is still free. The library cannot discover an ordinary lambda's dependencies by calling it. [Follow the substitution](../FUNCTIONS.md#can-a-function-itself-fill-a-slot) or [choose a way to wrap a function](../FUNCTIONS.md#which-kind-of-function-do-i-need).

### private_graph

[Script](private_graph.py) · [Implementation](../src/nominal_sets/graph.py) · [Guide](../PROGRAMS.md#graphs-with-private-vertices) · [Original Graph.hs](https://github.com/bellissimogiorno/nominal/blob/master/src/Language/Nominal/Examples/Graph.hs)

Run `python -m examples private_graph --shell` in your terminal.

**If you reuse the very same path, will the two trips go through the same relay?** The tuple `edges` contains two pairs for each path. A pair records a source at index 0 and a destination at index 1. Compare the first edge of each path, at indices 0 and 2.

```python
edges[0][1] == edges[2][1]  # False
edges[0][0] == edges[2][0] == start  # True
edges[1][1] == edges[3][1] == end  # True
fresh_relays, fresh_edges = network.open()
fresh_relays[0] == relays[0]  # False
fresh_edges[0][1] == fresh_edges[1][0]  # True
```

The two paths share their public endpoints. Each private relay belongs to one path. Opening the network again gives its relays new identities, so compare edges from **one opening** when tracing a path. The last line checks that the path still joins up. [Try the graph operations](../PROGRAMS.md#graphs-with-private-vertices).

### assembly

[Script](assembly.py) · [Implementation](../src/nominal_sets/assembly.py) · [Guide](../PROGRAMS.md#assembly) · [Assembly1.hs](https://github.com/bellissimogiorno/nominal/blob/master/src/Language/Nominal/Examples/Assembly1.hs) and [Assembly2.hs](https://github.com/bellissimogiorno/nominal/blob/master/src/Language/Nominal/Examples/Assembly2.hs)

Run `python -m examples assembly --shell` in your terminal.

A register stores a number. In `direct`, the first register holds 1 + 2 and the second holds twice that sum. What if both registers have the label `"w"`? The helper `double` already uses that label for the second register. Give it to the first as well.

```python
direct == add(Lit(1), Lit(2), double, hint="w")  # True
twice = add(Lit(4), Lit(5), double, hint="w")
exchange = add(Lit(4), Lit(5), double_and_swap, hint="w")
evaluate(twice), evaluate(exchange)  # (18, 9)
normalise(swapped) == read_first  # True
```

Each `add` gives its sum a separate identity. With 4 and 5 the first sum is 9 and the second is 18. Exchanging the registers makes the return instruction read 9, even though both labels are identical. The last line checks the original program directly. After rewriting the exchange, it has the same instructions as the program that returns the first sum. [Explore the interpreter](../PROGRAMS.md#assembly).

### automata

[Script](automata.py) · [Implementation](../src/nominal_sets/automata.py) · [Guide](../AUTOMATA.md) · [Automata theory in nominal sets, Example 3.2](https://doi.org/10.2168/LMCS-10(3:4)2014)

Run `python -m examples automata --shell` in your terminal.

The log checker `machine` accepts three events when the last ID repeats either earlier ID. The competing checker `alternative` remembers only the first. What happens if the third ID has the **label** of the second? Try the two ways of writing it. Then compare repeating the second ID with repeating the first.

```python
machine.accepts([a, b, Name("b")])  # False
machine.accepts([a, b, b])  # True
machine.accepts([b, c, c]), alternative.accepts([b, c, c])  # (True, False)
machine.accepts([b, c, b]), alternative.accepts([b, c, b])  # (True, True)
first, second, last = witness
first != second and last == second  # True
```

A new `Name("b")` creates a third identity. Using `b` again repeats the second. The search returned a tuple called `witness`, a log on which the two checkers disagree. Its IDs can be completely different from yours. The last line checks the pattern that matters. [See how the machine searches](../AUTOMATA.md#why-the-search-finishes).

### shifts

[Script](shifts.py) · [Implementation](../src/nominal_sets/_tree.py) · [Guide](../SLIGHTLY_INFINITE.md#shifts) · [Bojańczyk, Exercise 16](https://www.mimuw.edu.pl/~bojan/papers/notes-July3.pdf#page=25) · [Earlier three-shift rule](https://www.mimuw.edu.pl/~bojan/upload/main-2.pdf#page=4) · [Reachability, Figure 3](https://drops.dagstuhl.de/storage/00lipics/lipics-vol080-icalp2017/LIPIcs.ICALP.2017.1/LIPIcs.ICALP.2017.1.pdf#page=8)

Run `python -m examples shifts --shell` in your terminal.

**Can two shifts count towards both the start and the end?** A rota is a tuple with the ID of one person per shift. Every three consecutive shifts must involve three different people. The lesson starts with Ada and Ben, `start = (a, b)`, then asks to end with Ben and Ada, `end = (b, a)`. Change the requested ending to Ben and Cal.

```python
shortest_rota(start, (b, c)) == (a, b, c)  # True
shortest_rota(start, start) == start  # True
shortest_rota(start, (c, c)) is None  # True
valid_rota((c, c))  # True
len(plan)  # 6
checker.accepts(iter(plan))  # True
adjacent.accepts((a, a)), checker.accepts((a, a))  # (False, True)
adjacent.accepts((a, b, a)), checker.accepts((a, b, a))  # (True, False)
orbit_key(shortest_rota(start, end)) == orbit_key(plan)  # True
```

The July 2025 book asks about neighbours. `adjacent` rejects an immediate repeat. The earlier draft asks about triples. `checker` and `shortest_rota` use that rule. Compare the two lines of paired results. The second worker breaks up a run, but the first worker still appears twice in three shifts.

Ben’s existing shift can do double duty. If both pairs coincide, the search is already finished. The two-shift rota `(c, c)` contains no triple. A longer rota ending that way must fail. Run the original search twice and you get new helpers with the same pattern of repeats. An `orbit_key` lets you compare that pattern. The [streaming checker](../src/nominal_sets/automata.py) can check the plan one shift at a time.

### rotation

[Script](rotation.py) · [Implementation](../src/nominal_sets/_tree.py) · [Guide](../SLIGHTLY_INFINITE.md#rotation) · [Bojańczyk, Example 27](https://www.mimuw.edu.pl/~bojan/papers/notes-July3.pdf#page=59) · [Cyclic shifts, Example 1](https://drops.dagstuhl.de/storage/00lipics/lipics-vol080-icalp2017/LIPIcs.ICALP.2017.1/LIPIcs.ICALP.2017.1.pdf#page=3)

Run `python -m examples rotation --shell` in your terminal.

**Can you recognise the signal if you miss its first flash?** The lamp repeats red, blue, green. We call those colours `a`, `b`, `c`. The first camera recorded `first = (a, b, c)`. The second camera can start anywhere in the loop. Try starting on green, then try following the colours backwards.

```python
accepts(first + (c, a, b))  # True
accepts(first + reflected)  # False
support(first) == support(reflected)  # True
len(cycle((a, a, a)))  # 1
accepts(word, distinct=True)  # True
accepts(repeated), accepts(repeated, distinct=True)  # (True, False)
accepts(swap(word, b, c))  # True
```

The book uses three distinct colours. The paper allows repeats. Here `repeated` is `(a, b, b) + (b, b, a)`. The set of colours alone loses their order. `cycle(first)` keeps all three allowed recordings. When every flash is red they coincide. Replacing blue by green and green by blue on both cameras preserves agreement even though it changes what each camera sees.

### parcels

[Script](parcels.py) · [Implementation](../src/nominal_sets/_tree.py) · [Guide](../SLIGHTLY_INFINITE.md#parcels) · [Bojańczyk, Example 11](https://www.mimuw.edu.pl/~bojan/papers/notes-July3.pdf#page=15) · [Bojańczyk and colleagues, Example 8](https://www.labri.fr/perso/anca/Publications/bdmss11.pdf#page=6)

Run `python -m examples parcels --shell` in your terminal.

**Which two parcels prove that the order changed?** The loading scan is `loaded = [a, b, c]`. Put each ID in the unloading scan exactly once. The function returns the first pair of neighbours in loading order whose relative order changed.

```python
reversed_pair(loaded, [a, c, b]) == (b, c)  # True
reversed_pair(loaded, loaded) is None  # True
reversed_pair(loaded, [b, c, a]) == (a, b)  # True
orbit_key(loaded) == orbit_key(unloaded)  # True
orbit_key(scans) == orbit_key((loaded, loaded))  # False
reversed_pair(*renamed) == (x, b)  # True
scan_pattern(loaded, unloaded)  # (1, 0, 2)
scan_pattern(loaded, partial)  # (2, 0, None)
```

In the book, the two lists may share only some IDs. With `partial = [c, a, x]`, the first two IDs appeared at positions 2 and 0 in the first list. `None` means x is new. The paper’s reversal question requires a complete match.

Each list on its own contains three different IDs. Comparing the lists together keeps the connection between the two sightings of each parcel. Try `reversed_pair(loaded, [b, a, a])`. The resulting `ValueError` flags a duplicate. You can correct the scan at the same prompt.

### checkpoints

[Script](checkpoints.py) · [Implementation](../src/nominal_sets/_tree.py) · [Guide](../SLIGHTLY_INFINITE.md#checkpoints) · [Bojańczyk, Examples 14 and 15](https://www.mimuw.edu.pl/~bojan/papers/notes-July3.pdf#page=41)

Run `python -m examples checkpoints --shell` in your terminal.

**Did the hikers come back the same way?** The gate, bridge and hill have IDs `a`, `b` and `c`. Read the tuple backwards. Does it match the original? Now impose an extra rule. The single middle scan must show the gate where this trip began.

```python
is_palindrome((a, b, c, b, a), middle_is_first=True)  # False
is_palindrome((a, b, c, b, a))  # True
is_palindrome(trail, middle_is_first=True)  # True
is_palindrome((a, b, b, a))  # True
rename.apply(outward[::-1]) == homeward  # True
return_map(outward, (x, y, x)) is None  # True
```

The hill is in the middle of the first trip. In `trail` it is the gate. For scanners with different IDs, `return_map` tries one consistent translation of every visit. It cannot translate the same bridge to both x and y.

### balances

[Script](balances.py) · [Implementation](../src/nominal_sets/_tree.py) · [Guide](../SLIGHTLY_INFINITE.md#balances) · [Bojańczyk, Example 61](https://www.mimuw.edu.pl/~bojan/papers/notes-July3.pdf#page=119)

Run `python -m examples balances --shell` in your terminal.

**Which depots actually gained or lost crates?** A negative number means stock leaves. A positive number means stock arrives. The planner turns those changes into moves of the form `(sender, receiver, count)`.

```python
plan_transfers(((a, -4), (b, 4))) == ((a, b, 4),)  # True
plan_transfers(((a, -1), (a, 1)))  # ()
d in support(via)  # True
d in support(net_changes(via))  # False
dict(net_changes(via)) == dict(changes)  # True
plan_transfers(renamed) == swap(plan, a, d)  # True
```

The hub d appears in the route. All three crates leave it again, so the final changes contain no reference to d. Try `plan_transfers(((a, -4), (b, 3)))`. A `ValueError` points out the missing crate. Correct the numbers at the same prompt.

### intervals

[Script](intervals.py) · [Implementation](../src/nominal_sets/_tree.py) · [Guide](../SLIGHTLY_INFINITE.md#intervals) · [Bojańczyk, Example 38](https://www.mimuw.edu.pl/~bojan/papers/notes-July3.pdf#page=74) and [Example 81](https://www.mimuw.edu.pl/~bojan/papers/notes-July3.pdf#page=180)

Run `python -m examples intervals --shell` in your terminal.

**Can we reuse yesterday’s conflict check?** Each row gives a room ID and two times. Look at the order in which bookings begin and end. Two meetings in the same room can share a boundary without overlapping.

```python
conflicts([(hall, 9, 11), (hall, 11, 12)])  # ()
conflicts([(hall, 9, 11), (hall, 10, 12)])  # ((0, 1),)
conflicts([(hall, 9, 11), (lab, 10, 12)])  # ()
schedule_key(old) == schedule_key(new)  # True
cache[schedule_key(new)]  # ((0, 1),)
schedule_key(apart) in cache  # False
```

The pair `(0, 1)` identifies the two rows that clash. `schedule_key` keeps room sharing, endpoint order and ties. The actual times can change, so the same key can cover meetings with different durations.

### logic

[Script](logic.py) · [Implementation](../src/nominal_sets/logic.py) · [Guide](../LOGIC.md) · [Gabbay, Corollary 9.4.4](https://gabbay.org.uk/papers/theida.pdf#page=41) and [Theorem 6.5](https://doi.org/10.2178/bsl/1305810911)

Run `python -m examples logic --shell` in your terminal.

Two badges, `guest` and `admin`, are reserved. The function `different(guest)` asks one specific question about its next argument. Is the badge you offer different from `guest`? Predict which badges pass. Then compare that rule with `available`, which checks both reservations.

```python
different(guest)(guest), different(guest)(admin)  # (False, True)
other = answers(different(guest))
guest in other, admin in other  # (False, True)
guest in result, admin in result  # (False, False)
spare = Name("guest")
spare in other, spare in result  # (True, True)
```

Here `other` describes every badge except `guest`, while `result` describes all the available badges. Both include `spare`, which we created **after** computing the answers. Neither test cares about the lettering on a badge. A rule that inspected lettering would break the reasoning that lets one fresh badge stand for every other fresh badge. [See why three checks suffice](../LOGIC.md#what-makes-the-calculation-finite).

### idealised_eutxo

[Script](idealised_eutxo.py) · [Implementation](../src/nominal_sets/eutxo.py) · [Guide](../EUTXO.md) · [Algebras of UTxO blockchains, §3](https://doi.org/10.1017/S0960129521000438) · [Original Haskell](https://github.com/bellissimogiorno/nominal/blob/master/src/Language/Nominal/Examples/IdealisedEUTxO.hs)

Run `python -m examples idealised_eutxo --shell` in your terminal.

**What goes wrong if you rejoin the wrong pieces?** A counter moves from 7 to 8. The original fragments are `start` and `later`. Splitting that history gives another pair, `issue` and `spend`, with a fresh name for the connection. Try mixing the first piece of one pair with the second piece of the other. A blockchain here is a valid history with every input accounted for.

```python
e.is_blockchain(issue.then(later))  # False
mixed = issue.then(later)
e.is_chunk(mixed), len(mixed.utxis)  # (True, 1)
issue.utxos[0].position == later.utxis[0].position  # False
issue.then(spend) == start.then(later)  # True
history.utxos[0].datum  # 8
```

`mixed` is a valid fragment. Its input is still waiting for an earlier output at the right position. The two correctly matched pairs each pass the spending rule and leave the same new value available. Changing a private name preserves the history when you change both ends together. See [checking a spend](../EUTXO.md#checking-a-spend).

### pi

[Script](pi.py) · [Implementation](../src/nominal_sets/pi.py) · [Guide](../PI.md) · [A Calculus of Mobile Processes, I](https://doi.org/10.1016/0890-5401(92)90008-4)

Run `python -m examples pi --shell` in your terminal.

**Can you finish the delivery?** The client sends a private return address on a public channel. The server uses that address to reply. At this point `final` is a `Send` offering the answer on `report`. A send needs a reader. Predict what happens if the reader uses the same label on a new address.

```python
steps(Parallel(final, receive(report, lambda _: Stop())))  # (Stop(),)
other = Name("report")
steps(Parallel(final, receive(other, lambda _: Stop())))  # ()
other == report  # False
[pending.message.hint for pending in outcomes(race)]  # ['b', 'a']
```

`steps` returns a tuple of possible next states. `(Stop(),)` means one move finishes the job. The empty tuple means the message is still waiting here. The two addresses have the same label but different identities. In the race, both senders use the reader’s actual address. Each entry in the list shows the losing message in a different run. See [how communication works](../PI.md).

### pi_fm

[Script](pi_fm.py) · [Implementation](../src/nominal_sets/pi_fm.py) · [Guide](../PI_FM.md) · [The π-Calculus in FM, §3.2](https://doi.org/10.1007/978-94-017-0253-9_10)

Run `python -m examples pi_fm --shell` in your terminal.

**Can we tell that two programs did different things before reporting?** In `handshake`, one participant sends a message to another on a private channel. In `report`, the public message is ready immediately. `bisimilar` compares every possible step and what can happen afterwards. Predict whether the private exchange matters.

```python
bisimilar(handshake, report)  # False
steps(handshake) == (report,)  # True
bisimilar(handshake, Tau(report))  # True
another, (action, remainder) = first.open()
action.message == another == remainder.message  # True
another == r  # False
repeats_channel(shared), repeats_channel(separate)  # (True, False)
```

The private exchange counts as one silent step, just like `Tau`. The next three lines revisit the sender called `shared`. Each opening of its first offer supplies a fresh address. Within **one** opening the offered message and the next send agree on that address. This is why the listener can recognise a repeat.

The helper `repeats_channel` compares the two **addresses sent**. Both senders use the same public mailbox `a`. The question is whether the address inside the second message matches the first. Why would `repeats_channel(handshake)` fail? It starts with a silent step, so there is no first address to compare. See [what an observer can learn](../PI_FM.md).

### untyped_lambda

[Script](untyped_lambda.py) · [Implementation](../src/nominal_sets/untyped_lambda.py) · [Guide](../PROGRAMS.md#untyped-lambda-calculus) · [Original UntypedLambda.hs](https://github.com/bellissimogiorno/nominal/blob/master/src/Language/Nominal/Examples/UntypedLambda.hs)

Run `python -m examples untyped_lambda --shell` in your terminal.

A function takes two inputs one at a time and keeps the first. After you supply `y`, the function called `result` is waiting for the second input. The function called `captured` is what you would get by replacing letters carelessly. Which one remembers `y` when you supply `x`?

`App` builds a call, `Var(x)` represents a use of the variable `x`, and `whnf` evaluates enough of the call to reveal the answer. Read the returned name’s spelling with `.name.hint`, then check the identity directly.

```python
whnf(App(result, Var(x))).name.hint  # 'y'
whnf(App(captured, Var(x))).name.hint  # 'x'
whnf(App(result, Var(x))) == Var(y)  # True
whnf(App(result, Var(x))) == Var(Name("y"))  # False
```

The first function remembers the original `y`. The last line makes another variable with the same spelling. Equality tells the two apart. [Follow the evaluation rules](../PROGRAMS.md#untyped-lambda-calculus) to see where `whnf` stops.

### system_f

[Script](system_f.py) · [Implementation](../src/nominal_sets/system_f.py) · [Guide](../SYSTEM_F.md) · [Original SystemF.hs](https://github.com/bellissimogiorno/nominal/blob/master/src/Language/Nominal/Examples/SystemF.hs)

Run `python -m examples system_f --shell` in your terminal.

In System F, a function can take a type before it takes a value. A **Church numeral** takes a type, a step function for values of that type and a starting value. The numeral says how often to repeat the step. `add(m, n)` uses “add one” as the step and starts at `n`.

`three` is a program. `decode_church` runs the counting experiment and gives you a Python integer. What happens if you change only the starting value? What if you make the number of steps zero instead?

```python
decode_church(add(three, three))  # 6
decode_church(add(three, church(0)))  # 3
decode_church(add(church(0), three))  # 3
pretty(normalise(church(0)))  # 'ΛX. λs:X → X. λz:X. z'
```

Both experiments give three for different reasons. The first counts up from zero. The second leaves the starting value alone. In the last line, read from the final dot. The body returns the starting value `z` without ever calling the step function `s`. [Trace the two kinds of function call](../SYSTEM_F.md).

### no_lf

[Script](no_lf.py) · [Implementation](../src/nominal_sets/no_lf.py) · [Type checker](../src/nominal_sets/no_core.py) · [Guide](../NO_LF.md) · [Edward Kmett’s No](https://github.com/ekmett/no) · [Ticket example](https://github.com/ekmett/no/blob/2a85f5034f6df69f534b0028106ecd1628b6190a/examples/ticket.lno#L12-L32)

Run `python -m examples no_lf --shell` in your terminal.

In No, a reference can be a distance. `#0` means the nearest declaration. `#1` skips one declaration. The Python object `applied` describes a function that calls the outside function `x` on its own input. Read `(λ. (#1 #0))` as “take an input and pass it to the function one place further out”.

Give `to_indices` a list of outside names, nearest first. The local input is already inside `applied`. Which number changes if you insert an extra name between that input and the outside `x`?

```python
display(to_indices(applied, [Name("extra"), x]))  # '(λ. (#2 #0))'
display(to_indices(applied, [x]))  # '(λ. (#1 #0))'
support(applied) == {x}  # True
verify(term, proof) == verify(final_term, final_proof) == BASE  # True
all(verify(t, p) == BASE for t, p in trace)  # True
free_counts(choices)[ticket]  # 2
refund = lf.whnf(lf.Proj("snd", choices))
free_counts(refund)[ticket]  # 1
```

The two calls to `verify` compare the starting program and its result. The next line checks the whole trace, one program and proof at a time. Each has type `BASE`, the type of numbers in this example.

The index of the outside function changes with the list. The original `x` stays the same. `support` finds the outside names and `free_counts` counts each use. In the ticket example, the offer `choices` has two branches. `"snd"` picks the second and `lf.whnf` evaluates that choice. Try `"fst"` for a seat. Either decision spends one ticket. [Follow the program, its proof and the ticket rules](../NO_LF.md).

## Build two examples from scratch

### Follow the first run

The first command opens [`examples/__main__.py`](__main__.py), which selects [route.py](route.py). Find `make_route()` in that file. It makes one marker called `start` and uses it twice. The spelling inside quotation marks on the button is an ordinary Python string.

| In the program | What Python has | What to try |
|---|---|---|
| `start` | A `Name` object that marks a place to fill in | Compare it to another `Name("start")`. |
| `route` | An `Abs` that binds this marker in a dictionary | Give it a new place with `instantiate`. |
| `route.instantiate("work")` | A dictionary containing a list and a string | Read the `"hops"` and `"button"` entries separately. |

Run `python -m examples route --shell` beside `pyproject.toml`. Wait for the Python prompt (`>>>`). The lesson’s `start` and `route` are ready. For the first experiment, type `route.instantiate("work")["hops"]` and press Enter. Try the next two expressions below.

The first three lines of this transcript show how to create the same objects in a fresh Python session. In the lesson shell you can start at line four. Type the text after each `>>>`. The other lines show the answers.

```pycon
>>> from nominal_sets import Abs, Name
>>> start = Name("start")
>>> route = Abs(start, {"hops": [start, "park", start], "button": "start"})
>>> route.instantiate("work")["hops"]
['work', 'park', 'work']
>>> route.instantiate("work")["button"]
'start'
>>> start == Name("start")
False

```

Try `"station"` next. The button is still marked `"start"`. Type `exit()` to return to your terminal.

For a practical next step, [prepare a delivery for export](../README.md#prepare-a-delivery-for-export). If you want to understand why the same idea matters in programming languages, try the function below.

### Follow the lambda lesson

Run `python -m examples untyped_lambda` beside `pyproject.toml`. Open [untyped_lambda.py](untyped_lambda.py) alongside the output. The four steps in `main()` go from ordinary Python to a function represented as data.

**Make a prediction.** Imagine that you give a function the word `"y"` and get back a second function. When you give that second function `"z"`, which word will it return? Try this in any Python prompt.

```pycon
>>> pick = lambda x: lambda y: x
>>> waiting = pick("y")
>>> waiting("z")
'y'

```

Read the Python from right to left. The final `x` says which value comes back. The inner `lambda y` accepts a second argument. The outer `lambda x` supplies the value the inner function remembers.

**Build a value you can inspect.** The script now represents the program as a tree. This lets you inspect its parts and safely change variable names. The strings above were ordinary Python inputs. In the tree, a variable has its own identity.

| Code in the script | Python value | What it represents |
|---|---|---|
| `x = Name("x")` | `Name` | One particular variable. Reuse this object wherever you mean that variable. |
| `Var(x)` | `Var` | A place where the program reads x. |
| `lam(y, Var(x))` | `Lam` | A function with parameter y that returns x. Its `binding` field holds an `Abs` pairing the parameter with the body. |
| `lam(x, lam(y, Var(x)))` | `Lam` | The two functions nested together, just like `pick`. |
| `App(keep_first, Var(y))` | `App` | An instruction to supply y as the first argument. |
| `whnf(...)` | Here, another `Lam` | Evaluate the application until the function waiting for the next input is visible. |

**Read the result.** The script prints `(λx.λy.x) y → λz.y`. Each λ starts a function, the dot separates its parameter from its body, and the arrow shows a calculation. The y after the closing parenthesis comes from outside. It happens to have the same name as the second parameter. The program can call that parameter z and keep the outside y untouched.

The result `λz.y` means “take any second input and return the original y”. A mistaken rewrite would give `λy.y`, which returns the **second** input. That mistake is called *capture*. The final check asks whether the original y is still **free**, meaning it still refers to a name outside this function. `support(result)` gives the set of such names.

### Try changing just one leaf

Use `python -m examples untyped_lambda --shell` or [install the library](#install-for-your-own-programs) and start Python. Copy the text after each `>>>` or `...` prompt. Keep the indentation and press Enter on the empty `...` line. In this experiment both functions take two arguments. Compare the final `Var(x)` with `Var(y)` and predict the answers before entering the last two lines.

```pycon
>>> from nominal_sets import Name, support
>>> from nominal_sets.untyped_lambda import App, Var, lam, whnf
>>> x, y, z = Name("x"), Name("y"), Name("z")
>>> keep_first = lam(x, lam(y, Var(x)))
>>> keep_second = lam(x, lam(y, Var(y)))
>>> result = whnf(App(keep_first, Var(y)))
>>> support(result) == {y}
True
>>> def try_both(function):
...     answer = whnf(App(App(function, Var(y)), Var(z)))
...     return answer.name.hint
...
>>> try_both(keep_first)
'y'
>>> try_both(keep_second)
'z'

```

The outer `App` gives z to the result of the inner one. The returned `Var` has a `name` field, and its `hint` is the spelling used for display. For exact identity, compare the `Name` objects themselves.

Type `exit()` to return to the terminal. Try `python -m examples functions --shell` next to see how an actual Python function remembers a name.

## Install for your own programs

This step lets you import `nominal_sets` from your own code. Stay in the folder with `pyproject.toml`. These commands create a virtual environment and install the library from this source tree. The install may download build tools. Keep the final dot, which tells pip to use the current folder.

**macOS or Linux**

```sh
python3 -m venv .venv
.venv/bin/python -m pip install .
.venv/bin/python -m nominal_sets --version
.venv/bin/python
```

**Windows PowerShell**

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install .
.\.venv\Scripts\python.exe -m nominal_sets --version
.\.venv\Scripts\python.exe
```

Look for `Nominal Sets` and the version, then `>>>`. Type `exit()` to get back to the terminal. Use this same interpreter in your editor or for [the delivery script](../README.md#prepare-a-delivery-for-export).

### Which library will my script use?

| Command | Library used |
|---|---|
| `python -m examples route --shell` | The local `src/` folder. Use this when editing the library. |
| `python examples/route.py --shell` or `python -m examples.route --shell` | An installation matching `VERSION` when available, otherwise the local `src/` folder. |

Run either command beside `pyproject.toml`. To select your virtual environment, replace `python` with `.venv/bin/python` on macOS or Linux, or `.\.venv\Scripts\python.exe` on Windows. If a script reports that your installation has a different version, you can continue the lesson. Your own programs will still use the version you installed. To update that environment, repeat the install command above.

Each command leaves the same exercise ready at `>>>`. Omit `--shell` to watch the example and exit, or use `--help` to see the options. If a change seems to have no effect, try `print(nominal_sets.__file__)` at the exercise prompt. This shows exactly which copy of the library is in use.

## Try a variation

The scripts can also be imported without printing anything. Stay in the project directory. Start a Python prompt with `.venv/bin/python` on macOS or Linux or `.\.venv\Scripts\python.exe` on Windows. Enter the lines marked `>>>`, omitting the prompt itself.

Both machines below accept `aba`. Changing just the last letter to `b` lets you see which machine remembers the second letter.

```pycon
>>> from nominal_sets import Name
>>> from examples.automata import first_only, third_repeats
>>> a, b = Name("a"), Name("b")
>>> machines = first_only(), third_repeats()
>>> [machine.accepts([a, b, a]) for machine in machines]
[True, True]
>>> [machine.accepts([a, b, b]) for machine in machines]
[False, True]

```

Type `exit()` to return to the terminal. Try `pi.py` and then `pi_fm.py` for two views of the same process language. The first explores internal communication. The second shows what an outside listener can observe.

## If a command fails

* **NameError** at the Python prompt — double-check which lesson ran. If you see `route.py` and wanted `pi.py`, type `exit()` and run `python -m examples pi --shell`. A new run also restores any variables you reassigned.
* **The same label gave a different result** — reuse the existing variable. Every call to `Name("x")` creates a distinct identity.
* **Cannot open file** or **No module named examples** — check that you are one level above `examples/`. Use `ls` on macOS or Linux, or `Get-ChildItem` in PowerShell.
* **No module named nominal_sets** — use the `--shell` command above to experiment without installing. For your own scripts, [install into the interpreter you are using](#install-for-your-own-programs).
* **SyntaxError** at `python -m` or `pip install` — if you see `>>>`, you are inside Python. Type `exit()` and run the command in your terminal.
* **UnicodeEncodeError** — keep `-X utf8` before the script path. If you set `PYTHONIOENCODING`, use `utf-8` for that setting too.
