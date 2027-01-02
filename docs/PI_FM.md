# The π-calculus in FM

**You receive two messages, each giving you a number to call. Did the sender give you the same number twice?**

Compare three possible exchanges. The numbers stand for addresses that are new to you.

| First message | Second message | Did the address repeat? |
|---|---|---|
| 712 | 712 | Yes |
| 953 | 953 | Yes |
| 712 | 953 | No |

Imagine the only question you can ask is whether two addresses are equal. Remember the first address and compare it with the second. This tells you which exchange is different, even if you have never seen any of these addresses before. The first two rows have the same pattern. The third row breaks it.

[Guided experiment](../examples/README.md#pi_fm) · [Script](../examples/pi_fm.py) · [Implementation](../src/nominal_sets/pi_fm.py) · [Property tests](../src/nominal_sets/properties/pi_fm.py) · [Sources](#sources)

Run `python3 -m examples pi_fm --shell` beside `pyproject.toml`. On Windows, use `py -3` instead of `python3`. Look for `Can a listener distinguish the two? True`. The code below asks whether the two senders behave alike, so expect `False`. Keep the prompt open for the rest of the guide.

## What can a listener observe?

The [π-calculus](PI.md) describes programs that exchange names. A channel is an address for sending and receiving messages. Both senders use a channel called `public`. The **messages** they send are addresses too. Here `new` makes a private address. `Send(public, address, next_plan)` offers `address` on `public`, then follows `next_plan`. Omitting the last argument ends the plan after the send.

Read `twice` and `two_addresses` below. Which one needs a second call to `new`?

```pycon
>>> from nominal_sets import Abs, Name, support
>>> from nominal_sets.pi import Parallel, Send, Stop, Tau, new, receive, steps
>>> from nominal_sets.pi_fm import Input, Output, Silent, transitions, early_transitions, bisimilar
>>> public = Name("public")
>>> twice = new(lambda address: Send(public, address, Send(public, address)))
>>> two_addresses = new(lambda address: Send(public, address, new(lambda s: Send(public, s))))
>>> another = new(lambda k: Send(public, k, Send(public, k)))
>>> bisimilar(twice, another)
True
>>> bisimilar(twice, two_addresses)
False

```

Both `twice` and `another` reuse a single private address. Each call to `new` creates a fresh address. The choice of local variable, `address` or `k`, has no effect on the repetition. The second `new` in `two_addresses` gives the second message a different address. `bisimilar` asks whether each program can match every step of the other and keep matching afterwards. The repeated address makes that impossible for `twice` and `two_addresses`.

What if we only ask what the programs can do by themselves, with nobody listening?

```pycon
>>> steps(twice), steps(two_addresses)
((), ())
>>> support(twice) == support(two_addresses) == {public}
True

```

The pair `((), ())` means neither sender can take a step on its own. [`pi.steps`](../src/nominal_sets/pi.py) needs a partner for each send. Both plans also have the same set of publicly visible names, their **support**. Neither test tells the two plans apart.

`transitions` includes offers to an outside listener. The comma in `move1, = ...` unpacks the only possible offer. Use `move1.open()` to inspect three things together. We get a fresh name `address` for the exported address, a description of the output, and the remaining plan. Does that plan use the same address?

```pycon
>>> move1, = transitions(twice)
>>> address, (first_output, remaining) = move1.open()
>>> first_output == Output(public, address) and remaining == Send(public, address)
True
>>> second, = transitions(remaining)
>>> unused, (again, done) = second.open()
>>> again.message == address, again.message == unused, done == Stop()
(True, False, True)

```

Yes. By the second output the listener already knows `address`. Each opening gives us a fresh name, but this time that name (`unused`) occurs nowhere in the output or the plan. The last `True` says that after the second message the sender has finished.

Now try `two_addresses`. Is the second message the address `t` we learned first, or the new address `s`? Check the mailbox as well. `Output(public, t)` says that the mailbox is `public` and the message inside is `t`.

```pycon
>>> offer1, = transitions(two_addresses)
>>> t, (initial, rest) = offer1.open()
>>> initial == Output(public, t)
True
>>> offer2, = transitions(rest)
>>> s, (last, done) = offer2.open()
>>> last.channel == initial.channel == public
True
>>> last.message == t, last.message == s, done == Stop()
(False, True, True)

```

Both messages go to `public`. This time `s` is the second message. The listener has learned a new address. If the second send used `t` as its mailbox, the messages would still differ, but someone listening only on `public` would miss the second one. The comparison uses identity. Display hints such as `"r"` play no part.

## A single binder for a whole transition

Start with [the listener example](#what-can-a-listener-observe). Keep its channel `public` and imports.

FM stands for Fraenkel–Mostowski. This case study turns §3.2 of Murdoch J. Gabbay’s [*The π-Calculus in FM*](https://doi.org/10.1007/978-94-017-0253-9_10) into an executable model. The key idea is to bind one name across **both** an action and the plan that follows it.

In [§3.2, Definitions 26 and 27](https://gabbay.org.uk/papers/picfm.html#:~:text=Definition%2026), a step from a process $P$ has a **residual** `[z](μ, Q)`. Here $μ$ describes what happens and $Q$ is the continuation. Python represents the residual by `Abs(z, (action, target))`. The same type covers every row below.

| Action after opening | Role of the parameter `z` |
|---|---|
| `Silent()` | Unused. The step is internal. |
| `Output(public, b)` with `b != z` | Unused. The listener can already refer to `b`. |
| `Output(public, z)` | The output reveals a fresh private name. The target can use that same name. |
| `Input(public, z)` | A late input. The message will replace `z` in both components. |
| `Input(public, b)` with `b != z` | An early input. The concrete message `b` has already been supplied. |

Gabbay’s [bound output example immediately after Figure 1](https://gabbay.org.uk/papers/picfm.html#:~:text=We%20model%20bound%20output) illustrates the point. There are infinitely many possible fresh representatives, all describing one residual.

```pycon
>>> one_send, = transitions(new(lambda x: Send(public, x)))
>>> u, v = Name("u"), Name("v")
>>> one_send == Abs(u, (Output(public, u), Stop())) == Abs(v, (Output(public, v), Stop()))
True
>>> support(one_send) == {public}
True

```

**What can go wrong when we inspect a step?** Try opening the same offer twice. Take the address from the first opening and the next plan from the second.

```pycon
>>> move, = transitions(twice)
>>> _, (offered, next_plan) = move.open()
>>> _, (_, other_plan) = move.open()
>>> offered.message == other_plan.message
False
>>> offered.message == next_plan.message
True

```

Neither call has advanced the program. Both inspect the *same* transition, but each chooses its own fresh name for the address. Combining parts from different openings makes a repeated address look new. **Open once** and inspect both pieces from that opening.

## How the rules work

Continue the [listener session](#what-can-a-listener-observe) through [opening a transition](#a-single-binder-for-a-whole-transition) to define `public`, `u` and `v`.

We adapt the transition rules of [Figure 1 in §3.2](https://gabbay.org.uk/papers/picfm.html#:~:text=FM%20presentation%20of%20late%20and%20early). The implementation derives late moves first. A concrete early input then amounts to instantiating a late input. Parallel composition includes both orientations of the rules.

| Rule | Effect |
|---|---|
| τ, Out, In | Consume a prefix. A late input opens its continuation at a fresh parameter. |
| Par | Let one side move, leaving its sibling in place. Fresh opening prevents capture of a sibling’s free names. |
| Res | Keep a restriction around the continuation if the action can cross it. A private channel cannot serve as the subject of a visible action. |
| Open | When an output on a public channel sends a private name, move that name to the residual binder. |
| Com | Deliver a public message to a matching input. Substitute it for the input parameter in the receiving continuation. |
| Close | A private message delivered internally stays private. Put one restriction around both continuations. |

For **Com** and **Close**, compare the substitutions in [Bengtson and Parrow’s Figure 1](https://lmcs.episciences.org/832/pdf#page=7). In both cases, Python calls `Abs(x, q).instantiate(out.message)` to deliver the message to the receiver’s continuation. Only **Close** puts a new restriction around the result.

For example, a public offer of a private address can synchronise with a local listener. With an external observer present, both individual offers and the internal communication are possible.

```pycon
>>> send = new(lambda k: Send(public, k, Send(k, u)))
>>> listen = receive(public, lambda x: Send(v, x))
>>> moves = [move.open()[1] for move in transitions(Parallel(send, listen))]
>>> [type(action).__name__ for action, _ in moves]
['Output', 'Input', 'Silent']
>>> expected = new(lambda k: Parallel(Send(k, u), Send(v, k)))
>>> (Silent(), expected) in moves
True
>>> transitions(new(lambda k: Send(k, k)))
()

```

In the final example the listener would have to know `k` already to listen on `k`. A sender cannot reveal a private address on that address’s own channel. The channel must be accessible for **Open** to apply.

## When is an input chosen?

Keep the channel `public` and the name `u` from [the transition example](#a-single-binder-for-a-whole-transition).

A late transition gives one abstract response to any compatible message. An early transition records the value actually received. The echo process below sends its argument back on `public`.

```pycon
>>> echo = receive(public, lambda x: Send(public, x))
>>> late, = transitions(echo)
>>> heard, (action, target) = late.open()
>>> action == Input(public, heard) and target == Send(public, heard)
True
>>> early, = early_transitions(echo, u)
>>> early.open()[1] == late.instantiate(u) == (Input(public, u), Send(public, u))
True
>>> early_transitions(echo, public)[0].open()[1] == (Input(public, public), Send(public, public))
True

```

The last message happens to be the channel itself. `instantiate` allows this identification. Asking for `late.open_at(public)` would raise `CaptureError`, because `public` already names the channel. [Opening and supplying a value](CORE.md#working-with-scopes) have different jobs. The message argument to `early_transitions` selects inputs of that value. All internal steps and outputs are still included.

## Comparing behaviours

Run the [listener example](#what-can-a-listener-observe) through [the input example](#when-is-an-input-chosen) in one session. The comparisons reuse `public`, `u` and `v` from those examples.

Strong bisimulation checks that every move of either process has a matching reply by the other, with related continuations. A bound output is compared at one common fresh name. A silent action must be matched by a silent action. Here a private exchange implements a single silent prefix followed by a public report.

```pycon
>>> exchange = new(lambda k: Parallel(Send(k, u), receive(k, lambda x: Send(public, x))))
>>> announcement = Send(public, u)
>>> bisimilar(exchange, Tau(announcement), mode="late")
True
>>> bisimilar(exchange, Tau(announcement), mode="early")
True
>>> bisimilar(exchange, announcement)
False

```

**What did that comparison prove?** A sender and a receiver can look just like one `Tau` to an observer. To see how `exchange` achieves this, open its private channel once. The left process sends `u` to the right one. As a check, give the receiver a different message, `v`, using `binding.instantiate`. Which message will the receiver report?

```pycon
>>> (wire,), partners = exchange.scope.open()
>>> partners.left == Send(wire, u) and partners.right.channel == wire
True
>>> partners.right.binding.instantiate(v) == Send(public, v)
True

```

If the receiver always reported `u`, both bisimulation checks against `Tau(announcement)` would still pass. The last check would fail.

Gabbay’s equation (18) defines the early comparison on early transitions. Python uses late transitions for both comparisons. It follows [equation (19) and the paragraph after it](https://gabbay.org.uk/papers/picfm.html#:~:text=Late%20bisimulation%20in%20the%20late%20transition%20system), where swapping the two quantifiers in the input clause gives the early comparison.

* In **late** mode, the default, choose one matching input that works for every message.
* In **early** mode, for every message, find a matching input. The choice may depend on the message.

Hirschkoff and Pous prove that the two tests agree for their finite, sum-free calculus π₀ in [Corollary 5.9](https://lmcs.episciences.org/823/pdf#page=18). Their [grammar in §5.1](https://lmcs.episciences.org/823/pdf#page=14) has one sort of names and only input and output prefixes. The Python model also has sorted messages and an explicit `Tau` prefix. In the example above, a private communication implements a silent step. The receiver uses the message `u` to send the report.

**Why can a finite program check every input?** The free names of the two processes form a finite support. Every name belongs to a category called its **sort**. A permutation fixing those names can exchange any two other names of the same sort. The answer must therefore agree on all such messages. The full transition search checks the supported names of that sort and one fresh representative, just as [`nominal_sets.logic.forall`](../src/nominal_sets/logic.py) does. It uses explicit loops so the search for one reply can pause while a deeper comparison runs. A joint key for the pair, as in `orbit_key((left, right))`, lets the search reuse answers while preserving names shared by both processes.

## Comparing long sequences

For a single thread the comparison can record a sequence of actions, including silent steps. The listener can supply a distinct fresh name at every input. Record each received or exported name by the position where it first became known, together with its sort. Later uses refer to that position. For example, sending one private channel twice produces a different sequence from sending two fresh channels.

A previously hidden channel cannot be used as the subject of an action until the listener learns it. Without a parallel partner the process blocks there. There is no conditional or choice in this language, so using the same value for two inputs can only identify names in the recorded sequence. Consequently two single threads agree for every input exactly when they agree on the distinct fresh inputs. Comparing their sequences in one pass avoids storing all suffixes.

With active parallel components, a received name can enable communication. The full transition search then checks the possible messages in the order required by early or late bisimulation. Both transition derivation and comparison use explicit stacks.

## Scope and verification

The process language has inactivity, silent prefixes, one-name sends and receives, parallel composition and restriction. There is no recursion, replication or choice operator. Every step consumes at least one prefix. The decision procedure consequently needs no depth cutoff. Deep nesting uses memory for the pending work. Parallel interleavings and distinct input assignments can still produce many states.

The paper uses one sort of names. Python also permits multiple sorts, requires the sort of each message to match the receiving parameter’s sort, and can group several private names in one `New`. Unused local declarations do not affect a transition. Each derivation yields a residual, even if another derivation has the same result. The labelled evaluator retains parallel branches such as `Stop()` that the internal evaluator simplifies.

### Can the listener tell which Python class I used?

Suppose `Ping` is a subclass of `Send`. A listener hears the channel and the message. Giving the operation a different Python class name adds no new action. Likewise, putting a stopped neighbour beside the sender leaves its behaviour unchanged.

```pycon
>>> from nominal_sets import Name
>>> from nominal_sets.pi import Parallel, Send, Stop
>>> from nominal_sets.pi_fm import bisimilar
>>> class Ping(Send):
...     pass
...
>>> x, y = Name(), Name()
>>> ping, send = Ping(x, y), Send(x, y)
>>> idle = Parallel(send, Stop())
>>> bisimilar(ping, idle), bisimilar(idle, send), bisimilar(ping, send)
(True, True, True)
>>> bisimilar(ping, Send(x, x))
False

```

The first two positive answers imply the third. This is **transitivity**. Changing the message in the last comparison gives the listener a real difference to observe.

### Testing the rules

Read the [worked tests for §3.2](../tests/test_pi_fm.py) to trace individual processes. With the test extra installed, run `python -m nominal_sets.properties pi_fm -v`. The properties cover exported names, early input, renaming and substitution (Lemmas 28–29), agreement with internal execution, scope extension (Definition 32), private communication, repeated messages, silent prefixes, nested restrictions and shadowed inputs. The subclass test checks transitivity across an idle neighbour and varies the message and the process that follows the send in both modes.

For output sequences, the observer recognises each public identity. Private identities can differ between processes as long as repetitions agree. For silent prefixes, Hypothesis generates two runs of up to 1,500 steps followed by the same inactive process, send or receive. These processes are strongly bisimilar exactly when the counts agree. The implementation compares shared prefixes in a loop. A remaining τ immediately distinguishes the processes if the other side can only stop, send or receive. A parallel partner can introduce a matching τ through a private exchange.

The restriction test puts an offer beneath as many as 1,200 binders reusing the same token. It checks both a blocked private subject and a public output that exposes just one private name. The input test uses up to 1,500 nested receivers and verifies that an echo returns the last input, even when each receiver shadows its predecessor.

## Sources

* Murdoch J. Gabbay, [*The π-Calculus in FM*](https://doi.org/10.1007/978-94-017-0253-9_10), in *Thirty Five Years of Automating Mathematics* (2003), pp. 247–269. In the [author’s reading edition](https://gabbay.org.uk/papers/picfm.html), start with §3.2, Definitions 26–27 for the representation of a step. In [§3.3, Definition 32 and Theorem 33](https://gabbay.org.uk/papers/picfm.html#:~:text=Structural%20congruence%20implies%20early%20bisimilarity), scope extension is one of the laws of structural congruence, which implies **early** bisimilarity. The Python test also checks the same example in **late** mode.
* Jesper Bengtson and Joachim Parrow, [*Formalising the π-calculus using nominal logic*](https://doi.org/10.2168/LMCS-5(2:16)2009) (2009). Figure 1 gives the **Comm** and **Close** rules using separate notation for free and bound actions.
* Daniel Hirschkoff and Damien Pous, [*A Distribution Law for CCS and a New Congruence Result for the π-calculus*](https://doi.org/10.2168/LMCS-4(2:4)2008) (2008). [Corollary 5.9](https://lmcs.episciences.org/823/pdf#page=18) shows that ground, early and late bisimilarity coincide in π₀.

---

[Guide index](README.md) · [All short exercises](../examples/README.md#choose-a-script) · [Project home](../README.md)
