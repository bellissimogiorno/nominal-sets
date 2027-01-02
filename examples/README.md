# Twenty experiments with names

A journey starts at home, goes to the park and ends at home. Your app also has a button marked `"start"`. If you change the starting point to work, the return trip should end at work too. How do you tell Python which two entries go together and which text to leave alone?

## Run your first example

Open a terminal in the folder containing `pyproject.toml`. It is one level above this file’s `examples/` folder. With Python 3.10 or later you can run all twenty lessons offline without installing anything.

1. Run `python3 -m examples route --shell` on macOS or Linux, or `py -3 -m examples route --shell` on Windows.
2. The lesson runs, then Python waits at `>>>`. Type `route.instantiate("work")` and press Enter.
3. Look for `['work', 'park', 'work']` and `'button': 'start'` in the result. Try `"school"` in place of `"work"`. Which parts change?

[Explore this route](#route) at the same prompt, [build it yourself](#follow-the-first-run) or type `exit()` to return to the terminal.

| What would you like to do? | macOS or Linux | Windows PowerShell |
|---|---|---|
| Watch the route lesson | `python3 -m examples` | `py -3 -m examples` |
| Change the stops yourself | `python3 -m examples --shell` | `py -3 -m examples --shell` |
| Explore a Python function | `python3 -m examples functions --shell` | `py -3 -m examples functions --shell` |
| Try the loop puzzle | `python3 -m examples loop --shell` | `py -3 -m examples loop --shell` |
| Try the SQL puzzle | `python3 -m examples aliases --shell` | `py -3 -m examples aliases --shell` |
| See the choices | `python3 -m examples --list` | `py -3 -m examples --list` |
| Watch all twenty | `python3 -m examples --all` | `py -3 -m examples --all` |

Choose by name or number in the `--list` catalogue. For example, `python3 -m examples 2 --shell` opens the same lesson as `python3 -m examples functions --shell`.

**Already installed Nominal Sets?** The wheel gives you the library. Try `python -m nominal_sets --demo` for a round trip, `python -m nominal_sets` for help and the [library recipes](../README.md#try-it-in-python). For these lessons use the repository or matching source archive, which includes the [examples package](__init__.py) and [lesson runner](__main__.py).

## Choose a script

Click a question to try a lesson. Each has its own starting data, so you can jump straight in. The last column shows part of the script’s output. For more detail, see the [guide index](../docs/README.md) and [literature survey](../docs/STUDIES.md).

| Source | Experiment | Part of the output |
|---|---|---|
| [route.py](route.py) | [Which stops change if I change the starting point?](#route) | `['home', 'park', 'home']` |
| [functions.py](functions.py) | [Can I change just the value a Python function remembers?](#functions) | `('y', 'x')` |
| [private_graph.py](private_graph.py) | [Can two paths share their endpoints and keep separate relays?](#private_graph) | `start → relay2` |
| [assembly.py](assembly.py) | [Why does a calculator double 3 and then return 3?](#assembly) | `Swap v and w, then return w → 3` |
| [automata.py](automata.py) | [Does the third event repeat either of the first two session IDs?](#automata) | `machine.accepts([a, b, b]) gives True` |
| [shifts.py](shifts.py) | [How soon can two workers return in the opposite order?](#shifts) | `len(plan) gives 6` |
| [rotation.py](rotation.py) | [Do two cameras see the same repeating signal?](#rotation) | `accepts(first + reflected)  gives False` |
| [parcels.py](parcels.py) | [Which pair of parcels came out in the opposite order?](#parcels) | `pair == (a, b) gives True` |
| [checkpoints.py](checkpoints.py) | [Could these two scans describe the same walk in reverse?](#checkpoints) | `rename.apply((a, b)) == (y, x) gives True` |
| [balances.py](balances.py) | [How can three crates pass through a depot and leave its stock unchanged?](#balances) | `support(net_changes(via)) == {a, b, c} gives True` |
| [intervals.py](intervals.py) | [Can a booking app reuse an earlier check for room clashes?](#intervals) | `cache[schedule_key(new)] gives ((0, 1),)` |
| [logic.py](logic.py) | [How can three checks cover infinitely many possible badges?](#logic) | `Is every fresh name available? True` |
| [idealised_eutxo.py](idealised_eutxo.py) | [Who checks whether a counter can jump from 7 to 9?](#idealised_eutxo) | `Rejected increment from 7 to 9` |
| [pi.py](pi.py) | [If two senders race for one reader, which message gets through?](#pi) | `Outcome 1 leaves message b waiting.` |
| [pi_fm.py](pi_fm.py) | [Can a listener tell whether a sender reused an address?](#pi_fm) | `send r, then send r again` |
| [untyped_lambda.py](untyped_lambda.py) | [How can a local parameter steal the first input?](#untyped_lambda) | `(λx.λy.x) y → λz.y` |
| [system_f.py](system_f.py) | [How do you calculate 2 + 3 using only functions?](#system_f) | `Decoded as 5` |
| [no_lf.py](no_lf.py) | [How can two offers share a ticket that you may use only once?](#no_lf) | `Ticket uses on this path = 1` |
| [loop.py](loop.py) | [Which 2 stops the loop?](#loop) | `alpha_eq(before, captured)  gives False` |
| [aliases.py](aliases.py) | [Who manages whom?](#aliases) | `Binding Check accepts ['baba']` |

## Try the experiments

Each exercise gives a **terminal** command. If you already have the right lesson open at `>>>`, go straight to the Python lines. If you have changed or deleted its objects, type `exit()` and run the command again for a fresh start. Use `python3` on macOS or Linux or `py -3` on Windows in place of `python` below. With `--shell`, the script explains the example and leaves its objects ready at the **Python** prompt (`>>>`).

Type one line from the exercise at a time. An assignment such as `spare = Name("guest")` produces no output. The comments after `#` show the expected answers. Try predicting one before you read it. Use `dir()` to see which names are available. Type `exit()` to return to the terminal before starting another lesson.

A `Name` is an ID. Reuse the same object each time you mean the same person, place or variable. Calling `Name("x")` twice gives you two different IDs with the same label.

### route

**How does the return trip know where to end?** In `[start, "park", start]` both stops use the same marker, `start`. The button carries ordinary text, `"start"`. The template `route` lets you fill in the marker with `instantiate`.

Now look at `mixed`. It contains `[start, other]`. Both markers have the label `"start"`. What happens if the template only fills places marked with the first one?

Run `python -m examples route --shell` in your terminal.

```python
route.instantiate("work")  # {'hops': ['work', 'park', 'work'], 'button': 'start'}
route.instantiate("work")["button"]  # 'start'
start.hint == other.hint  # True
start == other  # False
mixed.instantiate("home") == ["home", other]  # True
support(route) == set()  # True
support(mixed) == {other}  # True
```

The two uses of `start` in the route change together. In `mixed` the marker `other` stays in the list. We say `Abs(start, ...)` **binds** `start`, making it a replaceable slot. The other marker remains **free**. Here `support` tells you which markers are free.

[Build the route from scratch](#follow-the-first-run) or [fill the addresses in a delivery](../README.md#prepare-a-delivery-for-export).

[Script](route.py) · [Implementation](../src/nominal_sets/_core.py) · [Guide](../docs/CORE.md#names-in-python-data) · [Gabbay, abstraction (§3)](https://doi.org/10.2178/bsl/1305810911) · [All lessons](#choose-a-script)

### functions

**How can you change just the first item of `(x, x)`?** The script calls `pair = remember(x)`. That call builds a function that keeps `x` as the sender. You supply the second item when you call it. The wrapper `renamed` makes the first item `y`.

Try the first five lines. Compare swapping `x` and `y` in the finished pair with swapping them in the function before you call it.

The sixth line supplies the remembered value and the input separately. After that, try the ticket form. A **callback** is a function you supply now for someone to call later. In step 5 of the script the form receives `pair` as that callback. The form uses `x` as its ticket placeholder too. Will giving the ticket a new ID make the callback forget its original `x`?

Run `python -m examples functions --shell` in your terminal.

```python
renamed(y) == (y, y)  # True
pair(y) == (x, y)  # True
pair(x) == (x, x)  # True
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
with_number("hello")  # (42, 'hello')
support(form.instantiate(explicit)) == {x}  # True
```

In `swap(pair(x), x, y)` the call has already produced `(x, x)`. Both items change. In `swap(pair, x, y)(x)` you call the new function with the original `x`. Only the remembered item changes. You can retype `pair = remember(x)` at the prompt. The resulting function keeps the sender you supplied. Writing `pair = lambda recipient: (x, recipient)` directly at the prompt gives a different result if you later reassign `x`. That version reads the current `x` on every call. [Try both versions](../docs/FUNCTIONS.md#start-with-an-ordinary-lambda).

The ticket form already has a slot for the ticket ID when `pair` arrives. Each `open()` gives that slot a fresh ID. Even the second callback can receive the first ticket and still remember the original `x`. Passing `42` to `filled_pair.instantiate` sets the ticket number. The number reaches `handler` when you call `handler(number)`.

Compare the two calls with `"hello"`. Step 4 built `with_number` by setting the **remembered** item to 42. The explicit version of the function (`explicit`) keeps that item separate from the code. That also lets `support` find `x` in the last line. You cannot generally discover an ordinary lambda’s dependencies by calling it.

[Follow the substitution](../docs/FUNCTIONS.md#can-a-function-itself-fill-a-slot) or [choose a way to wrap a function](../docs/FUNCTIONS.md#which-kind-of-function-do-i-need).

[Script](functions.py) · [Function wrappers](../src/nominal_sets/functions.py) · [Guide](../docs/FUNCTIONS.md) · [Substitution](../src/nominal_sets/_tree.py) · [Gabbay, Theorem 2.33](https://doi.org/10.2178/bsl/1305810911) · [All lessons](#choose-a-script)

### private_graph

**If you use a route twice, do you share its middle stop?** Each trip goes from `start` to a relay, then from the relay to `end`. We want different relays for the two trips. The script uses the same route twice in `parallel(path, path)`.

Each entry in `edges` is a pair `(source, destination)`. Entries 0 and 1 form the first trip, 2 and 3 the second. Compare the destination of the first step in each trip. Then check that each trip joins up in the middle.

Run `python -m examples private_graph --shell` in your terminal.

```python
edges[0][1] == edges[2][1]  # False
edges[0][1] == edges[1][0]  # True
edges[2][1] == edges[3][0]  # True
edges[0][0] == edges[2][0] == start  # True
edges[1][1] == edges[3][1] == end  # True
fresh_relays, fresh_edges = network.open()
fresh_relays[0] == relays[0]  # False
fresh_edges[0][1] == fresh_edges[1][0]  # True
set(relays) == {edges[0][1], edges[2][1]}  # True
set(fresh_relays) == {fresh_edges[0][1], fresh_edges[2][1]}  # True
set(relays).isdisjoint(fresh_relays)  # True
```

The two trips share the public endpoints. Each relay belongs to just one trip. Opening the network again gives its private relays new identities. To trace a trip, compare steps from **one opening**. The last three lines check that each opening gives us the private names for its own middle stops and that neither name from the first opening reappears in the second.

[Script](private_graph.py) · [Implementation](../src/nominal_sets/graph.py) · [Guide](../docs/PROGRAMS.md#graphs-with-private-vertices) · [Original Graph.hs](https://github.com/bellissimogiorno/nominal/blob/master/src/Language/Nominal/Examples/Graph.hs) · [All lessons](#choose-a-script)

### assembly

**How can a calculator double 3 and still return 3?** A register stores a number. In `direct`, the first register `v` holds 1 + 2. The second, `w`, holds twice that sum. The program returns `w`. In `swapped`, the program exchanges the names in the return instruction just before reading it.

`read_first` does the same two additions but returns the first sum directly. The helper `double` labels its register `"w"`. Try giving the first register that label too. Will the program still know which sum to return?

Run `python -m examples assembly --shell` in your terminal.

```python
direct == add(Lit(1), Lit(2), double, hint="w")  # True
evaluate(direct), evaluate(swapped)  # (6, 3)
twice = add(Lit(4), Lit(5), double, hint="w")
exchange = add(Lit(4), Lit(5), double_and_swap, hint="w")
evaluate(twice), evaluate(exchange)  # (18, 9)
swapped == read_first  # False
v_id, second_add = swapped.continuation.open()
w_id, last_two = second_add.continuation.open()
last_two == Swp(Var(v_id), Var(w_id), Ret(Var(w_id)))  # True
normalise(swapped) == read_first  # True
```

Each `add` gives its sum a separate identity. With 4 and 5 the sums are 9 and 18. Exchanging the names makes the return instruction read 9, even though both labels are `"w"`.

**Would returning the first sum directly fool a test that only checked the answer?** Both `swapped` and `read_first` give 3. Only one contains an exchange. Each addition has a `continuation`, the rest of the program with the new register bound. Open it to get the register ID together with the instructions that use it. After two openings we can read the last two instructions. `Var` refers to a register by its ID. We see an exchange of the two registers followed by a read of the second.

Now look at the last line. `normalise` removes the exchange by changing that read to a read of the first register. Only then do the two programs have the same instructions.

[Script](assembly.py) · [Implementation](../src/nominal_sets/assembly.py) · [Guide](../docs/PROGRAMS.md#assembly) · [Assembly1.hs](https://github.com/bellissimogiorno/nominal/blob/master/src/Language/Nominal/Examples/Assembly1.hs) and [Assembly2.hs](https://github.com/bellissimogiorno/nominal/blob/master/src/Language/Nominal/Examples/Assembly2.hs) · [All lessons](#choose-a-script)

### automata

**Which log will expose a forgotten ID?** A log must contain exactly three events. The last session ID must repeat the first or the second. The checker `machine` remembers both earlier IDs. Its rival `alternative` remembers only the first. Think about `[a, b, a]` and `[a, b, b]`. On which log will the two disagree?

Run `python -m examples automata --shell` in your terminal.

```python
machine.accepts([a, b, Name("b")])  # False
machine.accepts([a, b, b])  # True
machine.accepts([a, b, a]), alternative.accepts([a, b, a])  # (True, True)
machine.accepts([a, b, b]), alternative.accepts([a, b, b])  # (True, False)
machine.accepts([b, c, c]), alternative.accepts([b, c, c])  # (True, False)
machine.accepts([a, b, b, b])  # False
machine.accepts(witness), alternative.accepts(witness)  # (True, False)
first, second, last = witness
first != second and last == second  # True
```

A new `Name("b")` gives you a third ID. Reusing `b` repeats the second. Only the checker that remembers both IDs can recognise the second ID returning. Swap in `b` and `c` and the same pattern still works. Adding a fourth event fails the length rule. The search found an example called `witness`. Its IDs can differ from yours. The last line checks the pattern that matters, two distinct IDs followed by a repeat of the second.

[Script](automata.py) · [Implementation](../src/nominal_sets/automata.py) · [Guide](../docs/AUTOMATA.md) · [Automata theory in nominal sets, Example 3.2](https://doi.org/10.2168/LMCS-10(3:4)2014) · [All lessons](#choose-a-script)

### shifts

**Can Ben’s shift do double duty?** Ada and Ben worked the first two shifts, `start = (a, b)`. You want the final two shifts to be Ben and Cal, `(b, c)`. Every three consecutive shifts need three different people. Try `(a, b, c)`. Then try ending with Ben and Ada instead, `end = (b, a)`.

The script calls the solution ending with Ben and Ada `plan`. The search can call on as many helpers as needed. It returns a shortest rota including both pairs, or `None` if there is no solution.

Run `python -m examples shifts --shell` in your terminal.

```python
shortest_rota(start, (b, c)) == (a, b, c)  # True
shortest_rota(start, start) == start  # True
shortest_rota(start, (c, c)) is None  # True
valid_rota((c, c))  # True
len(plan)  # 6
plan[:2] == start and plan[-2:] == end and len(set(plan)) == 4  # True
checker.accepts(iter(plan))  # True
adjacent.accepts((a, a)), checker.accepts((a, a))  # (False, True)
adjacent.accepts((a, b, a)), checker.accepts((a, b, a))  # (True, False)
again = shortest_rota(start, end)
again == plan, orbit_key(again) == orbit_key(plan)  # (False, True)
```

In `(a, b, c)` Ben works just once. Asking for the original starting pair as the ending needs no extra shifts at all. Even `(c, c)` on its own contains no triple to check. But if you start with Ada and Ben, ending with Cal twice would put two Cals in the last triple.

To finish with Ben and Ada, we need two different helpers between the pairs. Ben needs two other people before he can return. The six shifts are Ada, Ben, helper 1, helper 2, Ben, Ada. Each search creates fresh IDs for the helpers. The two plans differ, but `orbit_key` records the same pattern of repeats.

The 2017 draft uses triples, as `checker` and `shortest_rota` do here. The July 2025 book exercise forbids consecutive repeats, the rule in `adjacent`. Compare their answers on two Adas, then on Ada, Ben, Ada. Ben separates Ada’s two shifts, yet she still appears twice in one group of three. Each checker reads one shift at a time.

[Script](shifts.py) · [Implementation](../src/nominal_sets/_tree.py) · [Guide](../docs/SLIGHTLY_INFINITE.md#shifts) · [Checker](../src/nominal_sets/automata.py) · [Bojańczyk, Exercise 16](https://www.mimuw.edu.pl/~bojan/papers/notes-July3.pdf#page=25) · [Earlier three-shift rule](https://www.mimuw.edu.pl/~bojan/upload/main-2.pdf#page=4) · [Reachability, Figure 3](https://drops.dagstuhl.de/storage/00lipics/lipics-vol080-icalp2017/LIPIcs.ICALP.2017.1/LIPIcs.ICALP.2017.1.pdf#page=8) · [All lessons](#choose-a-script)

### rotation

**Do two cameras see the same lamp?** It flashes red, blue, green on a loop. Call the colours `a`, `b` and `c`. One camera records `first = (a, b, c)`. If the other starts on green it should see green, red, blue. Could it ever see red, green, blue, the recording `reflected`?

Here `+` joins two recordings. `accepts` asks if the second could come from starting the first at a different point or replaying it from the start.

Run `python -m examples rotation --shell` in your terminal.

```python
accepts(first + (c, a, b))  # True
accepts(first + reflected)  # False
support(first) == support(reflected)  # True
reflected in cycle(first)  # False
len(cycle((a, a, a)))  # 1
accepts(word, distinct=True)  # True
accepts(repeated), accepts(repeated, distinct=True)  # (True, False)
accepts(swap(word, b, c))  # True
```

Both recordings use the same colours, as `support` shows. Their order still matters. Red is followed by blue in every turn of the original cycle. The set `cycle(first)` keeps all three valid starts. When every flash is red, all starts give the same recording.

For the final three checks, `word` joins `first` to `(b, c, a)`. The book requires three different colours. The paper allows repeats, such as `repeated = (a, b, b) + (b, b, a)`. Exchanging blue and green on **both** cameras preserves agreement.

[Script](rotation.py) · [Implementation](../src/nominal_sets/_tree.py) · [Guide](../docs/SLIGHTLY_INFINITE.md#rotation) · [Bojańczyk, Example 27](https://www.mimuw.edu.pl/~bojan/papers/notes-July3.pdf#page=59) · [Cyclic shifts, Example 1](https://drops.dagstuhl.de/storage/00lipics/lipics-vol080-icalp2017/LIPIcs.ICALP.2017.1/LIPIcs.ICALP.2017.1.pdf#page=3) · [All lessons](#choose-a-script)

### parcels

**Which two parcels prove the order changed?** A van loads `[a, b, c]`. The parcel labelled `b` comes out last, after `c`. The function `reversed_pair` looks at neighbours in the loading list and returns the first pair that came out in reverse order. This check requires each parcel exactly once in each list.

Next try the script’s own scans, `loaded = [a, b, c]` and `unloaded = [b, a, c]`. In `renamed` we replace `a` with `x` in both lists.

Run `python -m examples parcels --shell` in your terminal.

```python
reversed_pair(loaded, [a, c, b]) == (b, c)  # True
reversed_pair(loaded, loaded) is None  # True
reversed_pair(loaded, [b, c, a]) == (a, b)  # True
orbit_key(loaded) == orbit_key(unloaded)  # True
orbit_key(scans) == orbit_key((loaded, loaded))  # False
reversed_pair(*renamed) == (x, b)  # True
scan_pattern(loaded, unloaded)  # (1, 0, 2)
scan_pattern(loaded, partial)  # (2, 0, None)
scan_pattern(loaded, [b, c, a])  # (1, 2, 0)
```

Each list alone contains three different IDs. Its `orbit_key` only sees that pattern. Combining the two lists in `scans` keeps the connection between sightings of each parcel. The star in `*renamed` passes the two renamed lists as separate arguments.

The book also considers partial overlap. `scan_pattern` reads each unloading ID and gives its loading position, counting from zero. For `partial = [c, a, x]` we get 2 for `c`, 0 for `a` and `None` for the new `x`. Compare this with `reversed_pair(loaded, partial)`. That deliberately raises `ValueError` because `b` is missing and `x` is extra. Try `reversed_pair(loaded, [b, a, a])` for a duplicate. You can keep using the same prompt.

[Script](parcels.py) · [Implementation](../src/nominal_sets/_tree.py) · [Guide](../docs/SLIGHTLY_INFINITE.md#parcels) · [Bojańczyk, Example 11](https://www.mimuw.edu.pl/~bojan/papers/notes-July3.pdf#page=15) · [Bojańczyk and colleagues, Example 8](https://www.labri.fr/perso/anca/Publications/bdmss11.pdf#page=6) · [All lessons](#choose-a-script)

### checkpoints

**Did the hikers retrace their steps?** The scans are gate, bridge, hill, bridge, gate, written `(a, b, c, b, a)`. A palindrome reads the same forwards and backwards. Now require a single middle scan showing the starting gate. Which test does the walk pass? Compare `trail = (a, b, a, b, a)`.

On another walk two scanners use different IDs. Going out, the scans are `(a, b, b)`. Coming back, they are `(x, x, y)`. Could the records match if we translate the IDs?

Run `python -m examples checkpoints --shell` in your terminal.

```python
is_palindrome((a, b, c, b, a), middle_is_first=True)  # False
is_palindrome((a, b, c, b, a))  # True
is_palindrome(trail, middle_is_first=True)  # True
is_palindrome((a, b, b, a))  # True
is_palindrome((a, b, b, a), middle_is_first=True)  # False
rename.apply(outward[::-1]) == homeward  # True
return_map(outward, (x, y, x)) is None  # True
return_map(outward, (x, x, x)) is None  # True
```

The first trip has the hill in the middle. In `trail` the middle scan is the gate. A trip with four scans can read the same backwards but has no single middle scan.

For the two scanners, `outward[::-1]` reads the outward scans backwards. The translation `rename` pairs the bridge with `x` and the gate with `y`. Changing the return to `(x, y, x)` would give the bridge two IDs. Changing it to `(x, x, x)` would merge two checkpoints. Both fail. A successful match only shows that a translation is possible. To identify the physical checkpoints you still need a map.

[Script](checkpoints.py) · [Implementation](../src/nominal_sets/_tree.py) · [Guide](../docs/SLIGHTLY_INFINITE.md#checkpoints) · [Bojańczyk, Examples 14 and 15](https://www.mimuw.edu.pl/~bojan/papers/notes-July3.pdf#page=41) · [All lessons](#choose-a-script)

### balances

**Where did the hub go?** North (`a`) sends three crates to a hub (`d`). The hub sends one to East (`b`) and two to West (`c`). The script calls this route `via`. Which depots should appear in a report of changes to stock?

The script calls the target stock changes `changes` and the direct deliveries `plan`. Try two smaller cases first. In the list of changes, negative means crates leave and positive means crates arrive. The planner produces moves of the form `(sender, receiver, count)`.

Run `python -m examples balances --shell` in your terminal.

```python
plan_transfers(((a, -4), (b, 4))) == ((a, b, 4),)  # True
plan_transfers(((a, -1), (a, 1)))  # ()
via == ((a, d, 3), (d, b, 1), (d, c, 2))  # True
d in support(via)  # True
d in support(net_changes(via))  # False
dict(net_changes(via)) == dict(changes)  # True
plan_transfers(renamed) == swap(plan, a, d)  # True
```

The hub receives three crates and sends three. Its stock finishes unchanged, so `net_changes` drops it. Here `support` gives the IDs still present. We compare totals as dictionaries to ignore the order of the rows.

In `renamed` the hub supplies the crates instead of North. The planner considers depots in order of appearance, so exchanging those two IDs before planning has the same effect as exchanging them afterwards. Try `plan_transfers(((a, -4), (b, 3)))`. This deliberately raises `ValueError` because one crate is unaccounted for. Change 3 to 4 to balance the stock.

[Script](balances.py) · [Implementation](../src/nominal_sets/_tree.py) · [Guide](../docs/SLIGHTLY_INFINITE.md#balances) · [Bojańczyk, Example 61](https://www.mimuw.edu.pl/~bojan/papers/notes-July3.pdf#page=119) · [All lessons](#choose-a-script)

### intervals

**Can we reuse yesterday’s check for double bookings?** The hall was booked from 9 to 11 and from 10 to 12. Today the lab is booked from 2 to 5 and from 4 to 8. Which two rows clash each day? What if one meeting ends just as the next begins?

Each row gives a room ID, a start and an end. The script saves yesterday’s answer in `cache`, a dictionary. The two schedules are `old` and `new`.

Run `python -m examples intervals --shell` in your terminal.

```python
conflicts([(hall, 9, 11), (hall, 11, 12)])  # ()
conflicts([(hall, 9, 11), (hall, 10, 12)])  # ((0, 1),)
conflicts([(hall, 9, 11), (lab, 10, 12)])  # ()
schedule_key(old) == schedule_key(new)  # True
cache[schedule_key(new)]  # ((0, 1),)
cache[schedule_key(new)] == conflicts(new)  # True
schedule_key(apart) in cache  # False
conflicts(apart)  # ()
```

The pair `(0, 1)` means the first two rows clash. Sharing a boundary leaves no time in common. The key keeps row order, which rows share rooms, and how all the start and end times compare, including ties. That is enough to reuse the clash result. A bill based on hours needs the original times. The first booking grew from two hours to three.

In `apart` the same lab is booked from 2 to 4 and from 5 to 8. There are still four different times, but the first meeting now ends before the second begins.

[Script](intervals.py) · [Implementation](../src/nominal_sets/_tree.py) · [Guide](../docs/SLIGHTLY_INFINITE.md#intervals) · [Bojańczyk, Example 38](https://www.mimuw.edu.pl/~bojan/papers/notes-July3.pdf#page=74) and [Example 81](https://www.mimuw.edu.pl/~bojan/papers/notes-July3.pdf#page=180) · [All lessons](#choose-a-script)

### logic

**Can a new badge printed with “guest” still be available?** We reserve two particular badges, `guest` and `admin`. We can compute the answer to “which badges are available?” before the new badge exists.

First try `different(guest)`. It asks whether the badge you offer differs from `guest`. The script’s `available` checks both reservations. The function `answers` describes all the badges that pass a test. The lesson leaves you `result = answers(available)`.

Run `python -m examples logic --shell` in your terminal.

```python
different(guest)(guest), different(guest)(admin)  # (False, True)
other = answers(different(guest))
guest in other, admin in other  # (False, True)
guest in result, admin in result  # (False, False)
result.cofinite, result.exceptions == {guest, admin}  # (True, True)
spare = Name("guest")
spare in other, spare in result  # (True, True)
available(spare)  # True
```

Here `other` excludes only `guest`. For the second test, `result.cofinite` means that all but finitely many badges of this kind pass. The exceptions are exactly the two reserved badges. Both `other` and `result` include `spare`, even though we made it after computing the answers.

Three checks suffice for `available`. Try each reserved ID and one ID different from both. Swapping any two unreserved IDs leaves the test unchanged. A test that inspected the printed letters could distinguish those IDs and break the argument.

[Script](logic.py) · [Implementation](../src/nominal_sets/logic.py) · [Guide](../docs/LOGIC.md) · [Why three checks suffice](../docs/LOGIC.md#what-makes-the-calculation-finite) · [Gabbay, Corollary 9.4.4](https://gabbay.org.uk/papers/theida.pdf#page=41) and [Theorem 6.5](https://doi.org/10.2178/bsl/1305810911) · [All lessons](#choose-a-script)

### idealised_eutxo

**Who checks a jump from 7 to 9?** An output in the first transaction (`start`) stores 7 and a rule permitting only an increment by one. A later transaction (`later`) asks to spend that record and create an 8. A name called a **position** links the request to its record. Only when the two positions match can the rule check the request.

Splitting the accepted history gives two pieces, `issue` and `spend`, with a fresh position for the link. What happens if you try to join `issue` to the original `later` instead?

Run `python -m examples idealised_eutxo --shell` in your terminal.

```python
e.is_blockchain(issue.then(later))  # False
mismatch = issue.then(later)
e.is_chunk(mismatch), len(mismatch.utxis)  # (True, 1)
issue.utxos[0].position == later.utxis[0].position  # False
issue.then(spend) == start.then(later)  # True
e.is_blockchain(issue.then(spend))  # True
start.then(update("increment", 8)) == history  # True
history.utxos[0].datum  # 8
```

The mismatched pieces form a valid fragment (`is_chunk`), but one input is still waiting for an output with the right position. A blockchain here is a valid fragment with no waiting inputs. `utxis` lists those inputs, `utxos` the unspent outputs.

Both correctly joined pairs pass the rule and leave 8 available. The private name can change when both ends change together. To see a matched request fail the rule, try `start.then(update("increment", 9))`. Expect `ValidationError`. Replace 9 with 8 and the join succeeds.

[Script](idealised_eutxo.py) · [Implementation](../src/nominal_sets/eutxo.py) · [Guide](../docs/EUTXO.md) · [Algebras of UTxO blockchains, §3](https://doi.org/10.1017/S0960129521000438) · [Original Haskell](https://github.com/bellissimogiorno/nominal/blob/master/src/Language/Nominal/Examples/IdealisedEUTxO.hs) · [All lessons](#choose-a-script)

### pi

**Can a second mailbox marked “report” receive the answer?** A client sends a private return address to a server and gets a reply. The client now offers that answer on the mailbox `report`. The script calls this waiting sender `final`. In a separate race (`race`), two senders compete for one reader.

`Parallel` puts a sender and reader together. The reader takes one message and then stops. Compare giving the reader the original address with giving it another one with the same label.

Now look at the message itself. The server sent a name called `value`. Would you notice if the client passed on a different name with the same label? Try a second server that replies with `replacement`. Both replies are labelled `"answer"`.

Run `python -m examples pi --shell` in your terminal.

```python
steps(Parallel(final, receive(report, lambda _: Stop())))  # (Stop(),)
other = Name("report")
steps(Parallel(final, receive(other, lambda _: Stop())))  # ()
other == report  # False
steps(final), steps(Stop())  # ((), ())
final == Send(report, value)  # True
replacement = Name("answer")
replacement.hint == value.hint, replacement == value  # (True, False)
other_server = receive(request, lambda address: Send(address, replacement))
waiting_again, = steps(Parallel(client, other_server))
reported, = steps(waiting_again)
reported == Send(report, replacement), reported == final  # (True, False)
[pending.message.hint for pending in outcomes(race)]  # ['b', 'a']
{p.message for p in outcomes(race)} == {a, b}  # True
```

`steps` lists possible next states. `(Stop(),)` means one move finishes the job. The empty tuple means there is no internal step. Here the two mailboxes have different IDs, so the message keeps waiting. Even a finished program has no next move, so inspect the state as well as the list of moves.

The reader above ignores the message. It would stop just as happily if the client sent the wrong answer. That is why we also compare the reports. The mailbox stays the same and the message changes with the server’s reply.

In `race` two senders offer `a` and `b` at the same address. The reader can take just one. Each outcome shows the message still waiting. Both outcomes are possible. The order printed by the program tells you how it explores them.

[Script](pi.py) · [Implementation](../src/nominal_sets/pi.py) · [Guide](../docs/PI.md) · [A Calculus of Mobile Processes, I](https://doi.org/10.1016/0890-5401(92)90008-4) · [All lessons](#choose-a-script)

### pi_fm

**Does an extra private exchange matter?** Imagine two programs that offer exactly the same public report. One (`handshake`) must first exchange a message in private. The other (`report`) is ready immediately. The comparison `bisimilar` asks if each can match every step the other can take, then keep matching afterwards. What happens if we add one silent step, `Tau`, before `report`?

Now compare two senders. Both put two messages in the same public mailbox `a`. Each message contains an address. One sender (`shared`) sends an address twice. The other (`separate`) sends two different addresses. Check `.channel` for the mailbox and `.message` for the address inside each message.

Run `python -m examples pi_fm --shell` in your terminal.

```python
bisimilar(handshake, report)  # False
steps(handshake) == (report,)  # True
bisimilar(handshake, Tau(report))  # True
handshake == Tau(report)  # False
fresh_address, (outgoing, remainder) = first.open()
outgoing.channel == a == remainder.channel  # True
outgoing.message == fresh_address == remainder.message  # True
fresh_address == r  # False
repeats_channel(shared), repeats_channel(separate)  # (True, False)
bisimilar(shared, separate)  # False
```

The private exchange counts as one silent step under this comparison. `handshake` makes two parties communicate. `Tau(report)` explicitly takes a silent step. They have different instructions (`==` gives `False`) but each can match the other’s actions (`bisimilar` gives `True`).

`first` describes the first offer from `shared`. Opening it gives the message and the rest of the plan together. Each opening supplies a fresh address, so `fresh_address` differs from the earlier `r`. Within one opening, the two sends use the same address. That is the repeat the listener detects.

`repeats_channel` checks the two **addresses sent**. It needs a single unambiguous send at each step. Try `repeats_channel(handshake)` to see `ValueError`. Its first move is silent, so there is no address to compare yet.

[Script](pi_fm.py) · [Implementation](../src/nominal_sets/pi_fm.py) · [Guide](../docs/PI_FM.md) · [The π-Calculus in FM, §3.2](https://doi.org/10.1007/978-94-017-0253-9_10) · [All lessons](#choose-a-script)

### untyped_lambda

**Can a local parameter steal the first input?** Try a function that takes two inputs one at a time and keeps the first. If you give it `y` and then `x`, it should return `y`. But suppose its second parameter is also called `y`.

After supplying the first input, the script gives you two functions to compare. The correct one is `result`. A careless rewrite gave `captured`. Supply the same second input to both. `App` builds a call, `Var(x)` stands for a use of the name `x` and `whnf` evaluates the call far enough to see which variable comes back.

Run `python -m examples untyped_lambda --shell` in your terminal.

```python
whnf(App(result, Var(x))).name.hint  # 'y'
whnf(App(captured, Var(x))).name.hint  # 'x'
whnf(App(result, Var(x))) == Var(y)  # True
whnf(App(captured, Var(x))) == Var(x)  # True
whnf(App(result, Var(y))) == whnf(App(captured, Var(y)))  # True
whnf(App(result, Var(x))) == Var(Name("y"))  # False
```

`result` remembers the outside `y`. In `captured` the second parameter has taken over that use, so the function returns the second input. If you supply `y` twice, the mistake becomes invisible in the answers.

The field `.name.hint` gives you the spelling. The last line creates a new variable with the same spelling, and equality tells the two apart. [Build this example from ordinary Python](#follow-the-lambda-lesson).

[Script](untyped_lambda.py) · [Implementation](../src/nominal_sets/untyped_lambda.py) · [Guide](../docs/PROGRAMS.md#untyped-lambda-calculus) · [Original UntypedLambda.hs](https://github.com/bellissimogiorno/nominal/blob/master/src/Language/Nominal/Examples/UntypedLambda.hs) · [All lessons](#choose-a-script)

### system_f

**What does it mean for a function to be the number 3?** Give it a step `s` and a starting value `z`. It must apply the step three times, giving `s(s(s(z)))`. This way of representing a number is called a **Church numeral**. In System F we first choose the type of value the step works on.

The script uses `three = church(3)` to build that program and `total = add(church(2), three)` for 2 + 3. Its `add(m, n)` starts at `n` and repeats the step “add one” `m` times. `decode_church` counts the steps represented by the result. Predict what happens if you put zero in each position in turn.

Run `python -m examples system_f --shell` in your terminal.

```python
decode_church(add(three, three))  # 6
decode_church(total)  # 5
reverse_sum = add(three, church(2))
decode_church(reverse_sum)  # 5
total == reverse_sum  # False
total.argument == three  # True
reverse_sum.argument == church(2)  # True
decode_church(add(three, church(0)))  # 3
decode_church(add(church(0), three))  # 3
pretty(normalise(church(0)))  # 'ΛX. λs:X → X. λz:X. z'
```

**Which number did we start at?** The answer 5 cannot tell us. Look at the program before evaluating it. Its outermost call supplies the starting value, stored in `.argument`. In `total` we start at three and count up twice. In `reverse_sum` we start at two and count up three times. The two programs differ even though their answers agree.

`add(three, church(0))` starts at zero and counts up three times. `add(church(0), three)` starts at three and takes no steps. Both give three for different reasons.

The last line simplifies the program for zero and prints it. Read from the final dot. The body returns the starting value `z` without ever calling the step function `s`.

[Script](system_f.py) · [Implementation](../src/nominal_sets/system_f.py) · [Guide](../docs/SYSTEM_F.md) · [Original SystemF.hs](https://github.com/bellissimogiorno/nominal/blob/master/src/Language/Nominal/Examples/SystemF.hs) · [All lessons](#choose-a-script)

### no_lf

**How far back must we look to find a name?** In `lambda item: x(item)` the input `item` comes from this function. The function `x` comes from outside. The language No can represent each use by its distance from its declaration, counting from zero. Here `#0` finds the input. `#1` looks past that input to find `x`. Read `(λ. (#1 #0))` as “take one input and call the outside function on it”.

In the script’s `applied` the local and outside names both carry the label `"x"`. Calling the local one `item` here makes the two roles easier to see. Give `to_indices` a list of outside names, nearest first. If you insert an extra name in front of `x`, which distance changes?

The rest of the exercise follows two other examples from the script. A program evaluates to zero. Then a passenger chooses a seat or a refund using one ticket.

Run `python -m examples no_lf --shell` in your terminal.

```python
display(to_indices(applied, [Name("extra"), x]))  # '(λ. (#2 #0))'
display(to_indices(applied, [x]))  # '(λ. (#1 #0))'
support(applied) == {x}  # True
[t for t, p in trace] == [term, App(term.argument, Lit(0)), Lit(0)]  # True
len(trace) == 3 and trace[-1] == (final_term, final_proof)  # True
verify(term, proof) == verify(final_term, final_proof) == BASE  # True
all(verify(t, p) == BASE for t, p in trace)  # True
free_counts(choices)[ticket]  # 2
refund_request = lf.whnf(lf.Proj("snd", choices))
free_counts(refund_request)[ticket]  # 1
seat_request = lf.whnf(lf.Proj("fst", choices))
free_counts(seat_request)[ticket]  # 1
```

Only the distance to the outside function changed. `support` still finds the same outside name `x`.

The display omits parameter types. For the calculation, inspect `trace`. Each entry pairs a program `t` with a proof `p`. Read the programs in order. We start with `term`. Its argument, `term.argument`, is the identity function. After one step we have just that function applied to zero. The next step gives zero. Checking all three programs catches a missing step even if the final answer is right.

The two `verify` checks ask a different question. Does each proof establish the type `BASE`, the type of numbers here? A program returning 1 could pass those type checks too.

For the ticket, `free_counts` counts uses in the written offer. Both alternatives mention the ticket. `lf.Proj` picks one and `lf.whnf` evaluates the choice. Each request mentions the ticket once. In the longer guide, `seat` and `refund` are the types of the two possible results. The counts describe the expressions. The script also checks the service against its type, which requires one ticket use on either path.

[Script](no_lf.py) · [Implementation](../src/nominal_sets/no_lf.py) · [Type checker](../src/nominal_sets/no_core.py) · [Guide](../docs/NO_LF.md) · [Edward Kmett’s No](https://github.com/ekmett/no) · [Ticket example](https://github.com/ekmett/no/blob/2a85f5034f6df69f534b0028106ecd1628b6190a/examples/ticket.lno#L12-L32) · [All lessons](#choose-a-script)

### loop

**Which 2 stops the loop?** [Two short Python functions](../docs/LOOP.md) both end with `return p_N`. In `old_limit` this reads a fixed 2. In `new_limit` it reads your input. Giving both functions 2 hides the difference. Try 3.

Start at 2 and double on every pass. Passes are numbered from 0. For the inputs below, each function chooses the number of the last pass. `before` and its correct rename `renamed` use the fixed 2. The faulty edit `captured` uses your input. Which loop doubles once more?

Try stopping just before the line beginning `fixed =`. The faulty version is `condition("p_N", "p_p_N", "p_N")`. The first two arguments name the input and the fixed 2. The last names the one to read. How would you repair that last argument?

Run `python -m examples loop --shell` in your terminal. You need only Python.

```python
run(before, 1), run(captured, 1)  # (16, 8)
run(renamed, 1)  # 16
run(renamed, 3), run(captured, 3)  # (16, 32)
old_limit(3), new_limit(3)  # (2, 3)
old_limit(2), new_limit(2)  # (2, 2)
run(renamed, 2), run(captured, 2)  # (16, 16)
alpha_eq(before, renamed), alpha_eq(before, captured)  # (True, False)
fixed = condition("p_N", "p_p_N", "p_p_N")
spellings(fixed)  # ('p_N', 'p_p_N', 'p_p_N')
alpha_eq(before, fixed)  # True
run(fixed, 3), run(captured, 3)  # (16, 32)
run(fixed, 0), run(captured, 0)  # (16, 4)
```

Passes 0, 1 and 2 produce 4, 8 and 16. At input 1 the faulty loop stops on pass 1 at 8. At input 3 the faulty loop also runs pass 3 and reaches 32. At input 0 it still doubles once, on pass 0.

The two checks after `fixed =` answer different questions. Did we keep the new names? `spellings` reads back the labels of the input, the constant and the use. Did we keep the original connection? `alpha_eq` checks which definition the loop uses. Try `fixed = before` and repeat the two checks. The connection will be right, but the names will be the old ones. [Follow the binding](../docs/LOOP.md#compare-the-bindings) or [try the same change on an ONNX model](../optional/onnx_loop/README.md).

[Script](loop.py) · [Names and binders](../src/nominal_sets/_core.py) · [Comparison](../src/nominal_sets/_tree.py) · [Guide](../docs/LOOP.md) · [ONNX discussion](https://github.com/onnx/onnx/pull/9241) · [All lessons](#choose-a-script)

### aliases

**Who manages whom?** The same staff table plays two roles, employee and manager. One person can play both. Exchange their aliases. A missed edit swaps the two output columns even though the labels still say employee and manager.

Run `python -m examples aliases --shell` in your terminal. The two declarations are now `b`, then `a`. Read the four letters before the dots, first the two in `SELECT`, then the two in `ON`. Try changing just one letter of `abba` before repairing both mistaken reads.

```python
alpha_eq(original_term, missed_term), alpha_eq(original_term, fixed_term)  # (False, True)
candidate("abba") == missed  # True
"Read 2 " in explain("bbba")  # True
alpha_eq(original_term, term(candidate("bbba")))  # False
candidate("baba") == renamed  # True
survivors()  # ['baba']
check_rewrite(swap) == renamed  # True
```

Try `print(explain("bbba"))` to locate the remaining error. The assertion in `check_rewrite` checks both the new names and the sources of the four reads. It needs no database. When SQLite is available, the lesson also compares the rows on three small datasets. The guide offers two more without management cycles. [How did an ONNX loop inspire this SQL puzzle?](../docs/ALIASES.md#where-did-this-example-come-from)

[Script](aliases.py) · [Alpha-equivalence](../src/nominal_sets/_tree.py) · [Guide](../docs/ALIASES.md) · [Gabbay, abstraction (§3)](https://doi.org/10.2178/bsl/1305810911) · [All lessons](#choose-a-script)

## Build two examples from scratch

### Follow the first run

The command `python -m examples` runs [`examples/__main__.py`](__main__.py), which selects [route.py](route.py). Find `make_route()` in that file. It makes one marker called `start` and uses it twice. The spelling inside quotation marks on the button is an ordinary Python string.

When you follow `main()`, look for two kinds of `print` call. In `print('route.instantiate("home")')` the quotes tell Python to display the code so you can try it. The next line, `print(route.instantiate("home"))`, runs the calculation and shows its result. Longer explanations use `sep="\n"` to display each string on a separate line.

| In the program | What Python has | What to try |
|---|---|---|
| `start` | A `Name` object that marks a place to fill in | Compare it to another `Name("start")`. |
| `route` | An `Abs` that binds this marker in a dictionary | Give it a new place with `instantiate`. |
| `route.instantiate("work")` | A dictionary containing a list and a string | Read the `"hops"` and `"button"` entries separately. |

Run `python -m examples route --shell` beside `pyproject.toml`. Wait for the Python prompt (`>>>`). The lesson’s `start` and `route` are ready. For the first experiment, type `route.instantiate("work")["hops"]` and press Enter. Try the next two expressions below.

If you [installed the library](#install-for-your-own-programs), start a fresh Python session and type all six commands. **In the route lesson’s shell, start with the fourth command.** The first three lines would replace two of the lesson’s objects. Reusing the existing ones keeps everything connected. Type the text after each `>>>`. The other lines show the answers.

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

Try `route.instantiate("station")` next. The button is still marked `"start"`. Type `exit()` to return to your terminal.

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

**Build a value you can inspect.** The script represents the program as a tree of Python objects. This lets you inspect its parts and safely change variable names. The strings above were ordinary Python inputs. In the tree, a variable has its own identity.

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

Use `python -m examples untyped_lambda --shell` or [install the library](#install-for-your-own-programs) and start Python. Use the new variable names below so that your lesson objects stay intact. Copy the text after each `>>>` or `...` prompt. Keep the indentation and press Enter on the empty `...` line. In this experiment both functions take two arguments. Compare the final `Var(first)` with `Var(second)` and predict the answers before entering the last two lines.

```pycon
>>> from nominal_sets import Name, support
>>> from nominal_sets.untyped_lambda import App, Var, lam, whnf
>>> first, second, extra = Name("x"), Name("y"), Name("z")
>>> take_first = lam(first, lam(second, Var(first)))
>>> take_second = lam(first, lam(second, Var(second)))
>>> waiting = whnf(App(take_first, Var(second)))
>>> support(waiting) == {second}
True
>>> def try_both(function):
...     answer = whnf(App(App(function, Var(second)), Var(extra)))
...     return answer.name.hint
...
>>> try_both(take_first)
'y'
>>> try_both(take_second)
'z'

```

The inner `App` supplies the variable labelled `y`. The outer `App` then supplies the one labelled `z`. The returned `Var` has a `name` field, and its `hint` is the spelling used for display. For exact identity, compare the `Name` objects themselves.

Type `exit()` to return to the terminal. Try `python -m examples functions --shell` next to see how an actual Python function remembers a name.

## Install for your own programs

**Using a handover ZIP?** Copy `repository/` outside the extracted handover and open a terminal in the copy before continuing. Keep your programs there. Adding a script such as `delivery.py` to the original folder will prevent the handover from passing its file checks.

This step lets you import `nominal_sets` from your own code. Run the commands beside `pyproject.toml`. These commands create a virtual environment and install the library from this source tree. Use a fresh folder for the environment. If `.venv` already exists, choose a different name and use it throughout. The install may download build tools. Keep the final dot, which tells pip to use the current folder.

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
| `python examples/route.py --shell` or `python -m examples.route --shell` | An installation if its version matches `VERSION` and Python finds the package in that installation. Otherwise the local `src/` folder. |

Run either command beside `pyproject.toml`. To select your virtual environment, replace `python` with `.venv/bin/python` on macOS or Linux, or `.\.venv\Scripts\python.exe` on Windows. If a script reports that your installation has a different version, you can continue the lesson. The lesson leaves your installation unchanged. To update that environment, repeat the install command above.

If you see “The import path does not match the installed package metadata”, Python may be finding code from an older checkout on `PYTHONPATH`. An editable installation can also keep the code and version information in different places. The lesson uses its own `src/` in either case. If a Python startup hook has already loaded a different copy, the launcher restarts the lesson in an isolated Python process using the local `src/` folder.

Each command leaves the same exercise ready at `>>>`. Omit `--shell` to watch the example and exit, or use `--help` to see the options. If a change seems to have no effect, try `print(nominal_sets.__file__)` at the exercise prompt. This shows exactly which copy of the library is in use.

## Try a variation

The scripts can also be imported without printing anything. From the folder containing `pyproject.toml` run `python -m examples automata --shell`. Alternatively, if you completed the installation above, start `.venv/bin/python` on macOS or Linux or `.\.venv\Scripts\python.exe` on Windows in the same folder. Enter the lines marked `>>>`, omitting the prompt itself.

Both machines below accept `aba`. Changing just the last letter to `b` lets you see which machine remembers the second letter.

```pycon
>>> from nominal_sets import Name
>>> from examples.automata import first_only, third_repeats
>>> left, right = Name("a"), Name("b")
>>> machines = first_only(), third_repeats()
>>> [machine.accepts([left, right, left]) for machine in machines]
[True, True]
>>> [machine.accepts([left, right, right]) for machine in machines]
[False, True]

```

Type `exit()` to return to the terminal. Try `pi.py` and then `pi_fm.py` for two views of the same process language. The first explores internal communication. The second shows what an outside listener can observe.

## Reuse a lesson in your own project

**Want a program to run as a file?** Use [`trip.py` and its run command](../README.md#run-the-first-program). To run a lesson, keep the entire source tree. Beside `pyproject.toml` run `python examples/route.py` or `python -m examples route --shell`. Copying only `examples/` leaves out the version file, library and SQL checker.

**Want to import the builder into your own code?** With [the library installed](#install-for-your-own-programs), copy [route.py](route.py) into your project folder outside the handover. Open the Python interpreter that has Nominal Sets installed, starting in that folder. If you used the handover’s installation commands, leave off `-I` for this step so that Python can find the local `route.py`. Import the function that builds the journey.

```python
from route import make_route
marker, journey = make_route()
print(journey.instantiate("library"))
```

You should see `{'hops': ['library', 'park', 'library'], 'button': 'start'}`. The import itself prints nothing. To watch the whole demonstration in the same session, type `import route` and then `objects = route.main()`.

You can import 16 lessons this way. Keep the checkout for `shifts.py`, `rotation.py` and `checkpoints.py`, which share a name checker, and for `aliases.py`, which uses Binding Check.

## If a command fails

* **NameError** at the Python prompt — double-check which lesson ran. If you see `route.py` and wanted `pi.py`, type `exit()` and run `python -m examples pi --shell`. A new run also restores any variables you reassigned.
* **The same label gave a different result** — reuse the existing variable. Every call to `Name("x")` creates a distinct identity.
* **Cannot open file** or **No module named examples** — the wheel provides `python -m nominal_sets --demo`. For the lessons, [get the source](../README.md#get-started) and run `python -m examples --list` in the folder containing both `pyproject.toml` and `examples/`. Check with `ls` on macOS or Linux, or `Get-ChildItem` in PowerShell. For isolated Python, `-P` or `PYTHONSAFEPATH`, run `python -I examples/__main__.py --list` and then `python -I examples/__main__.py route --shell` from the same folder. In the handover, use `python3 try_it.py --list` beside `START-HERE.txt` instead.
* **A copied lesson asks for the full source tree** — [import its builder](#reuse-a-lesson-in-your-own-project) or run the original lesson in the full source tree.
* **Partially initialised module**, **partially initialized module** or **cannot import name** — make sure your own script or project folder does not replace the package. Rename any local `nominal_sets.py` you wrote, restart Python and check `import nominal_sets; print(nominal_sets.__file__)`.
* **No module named nominal_sets** — use the `--shell` command above to experiment without installing. For your own scripts, [install into the interpreter you are using](#install-for-your-own-programs).
* **SyntaxError** at `python -m` or `pip install` — if you see `>>>`, you are inside Python. Type `exit()` and run the command in your terminal.
* **UnicodeEncodeError** — keep `-X utf8` before the script path. If you set `PYTHONIOENCODING`, use `utf-8` for that setting too.
