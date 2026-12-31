# The π-calculus in FM

**Can a listener tell whether two messages carry the same private channel?** One sender transmits a private address twice. Another sends a different address each time. A listener can remember the first address and compare it with the second.

[Guided experiment](examples/README.md#pi_fm) · [Script](examples/pi_fm.py) · [Implementation](src/nominal_sets/pi_fm.py) · [Property tests](src/nominal_sets/properties/pi_fm.py) · [Sources](#sources)

This case study turns §3.2 of Murdoch J. Gabbay’s [*The π-Calculus in FM*](https://doi.org/10.1007/978-94-017-0253-9_10) into an executable model. FM stands for Fraenkel–Mostowski. The key idea is to bind one name across **both** a transition’s action and the process that follows it.

Run `python -m examples pi_fm` beside `pyproject.toml` for the demonstration. Look for `Can a listener distinguish the two? True`. The code below asks the question in reverse. `bisimilar` checks whether each sender can match the other’s behaviour, so expect `False`. Work through the examples in one Python session.

## What can a listener observe?

Both senders use the public channel `a`. The first creates one private name and sends it twice. The second creates another private name between sends.

```pycon
>>> from nominal_sets import Abs, Name, support
>>> from nominal_sets.pi import Parallel, Send, Stop, Tau, new, receive, steps
>>> from nominal_sets.pi_fm import Input, Output, Silent, transitions, early_transitions, bisimilar
>>> a = Name("public")
>>> shared = new(lambda r: Send(a, r, Send(a, r)))
>>> separate = new(lambda r: Send(a, r, new(lambda s: Send(a, s))))
>>> steps(shared), steps(separate)
((), ())
>>> support(shared) == support(separate) == {a}
True
>>> bisimilar(shared, separate)
False

```

The pair `((), ())` means that neither sender can take a step on its own. The internal evaluator [`pi.steps`](src/nominal_sets/pi.py) needs a partner for each send. The labelled evaluator `pi_fm.transitions` can describe the offer to an external partner. To see what that partner learns, follow the two sends.

```pycon
>>> first, = transitions(shared)
>>> r, (label, after) = first.open()
>>> label == Output(a, r) and after == Send(a, r)
True
>>> second, = transitions(after)
>>> unused, (again, done) = second.open()
>>> again.message == r, again.message == unused, done == Stop()
(True, False, True)
>>> first, = transitions(separate)
>>> r, (_, after) = first.open()
>>> second, = transitions(after)
>>> s, (again, done) = second.open()
>>> again.message == r, again.message == s, done == Stop()
(False, True, True)

```

On the first path, `r` is already known to the listener at the second output. On the second path, `s` is revealed for the first time. The comparison uses identity. Display hints such as `"r"` play no part.

## A single binder for a whole transition

Start with [the listener example](#what-can-a-listener-observe). Keep its channel `a` and imports.

In [§3.2, Definitions 26 and 27](https://gabbay.org.uk/papers/picfm.html#:~:text=Definition%2026), a step from a process $P$ has a **residual** $[z](μ,Q)$. Here $μ$ describes what happens and $Q$ is the continuation. Python represents the residual by `Abs(z, (action, target))`. The same type covers every row below.

| Action after opening | Role of the parameter `z` |
|---|---|
| `Silent()` | Unused. The step is internal. |
| `Output(a, b)` with `b != z` | Unused. The listener can already refer to `b`. |
| `Output(a, z)` | The output reveals a fresh private name. The target can use that same name. |
| `Input(a, z)` | A late input. The message will replace `z` in both components. |
| `Input(a, b)` with `b != z` | An early input. The concrete message `b` has already been supplied. |

Gabbay’s [bound output example immediately after Figure 1](https://gabbay.org.uk/papers/picfm.html#:~:text=We%20model%20bound%20output) illustrates the point. There are infinitely many possible fresh representatives, all describing one residual.

```pycon
>>> offer, = transitions(new(lambda x: Send(a, x)))
>>> u, v = Name("u"), Name("v")
>>> offer == Abs(u, (Output(a, u), Stop())) == Abs(v, (Output(a, v), Stop()))
True
>>> support(offer) == {a}
True

```

**Open a residual once** when inspecting the connection between its two components. Each `open()` allocates a fresh name. Taking the action from one opening and the continuation from another loses their sharing.

## How the rules work

Continue the [listener session](#what-can-a-listener-observe) through [opening a transition](#a-single-binder-for-a-whole-transition) to define `a`, `u` and `v`.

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
>>> send = new(lambda k: Send(a, k, Send(k, u)))
>>> listen = receive(a, lambda x: Send(v, x))
>>> moves = [move.open()[1] for move in transitions(Parallel(send, listen))]
>>> [type(action).__name__ for action, _ in moves]
['Output', 'Input', 'Silent']
>>> expected = new(lambda k: Parallel(Send(k, u), Send(v, k)))
>>> (Silent(), expected) in moves
True
>>> transitions(new(lambda k: Send(k, k)))
()

```

The last sender cannot advertise a private name on the private channel itself. The subject must be accessible for **Open** to apply.

## When is an input chosen?

Keep the channel `a` and the name `u` from [the transition example](#a-single-binder-for-a-whole-transition).

A late transition gives one abstract response to any compatible message. An early transition records the value actually received. The echo process below sends its argument back on `a`.

```pycon
>>> echo = receive(a, lambda x: Send(a, x))
>>> late, = transitions(echo)
>>> x, (action, target) = late.open()
>>> action == Input(a, x) and target == Send(a, x)
True
>>> early, = early_transitions(echo, u)
>>> early.open()[1] == late.instantiate(u) == (Input(a, u), Send(a, u))
True
>>> early_transitions(echo, a)[0].open()[1] == (Input(a, a), Send(a, a))
True

```

The last message happens to be the channel itself. `instantiate` allows this identification. Opening at a chosen fresh name would reject it because `a` is free. The message argument to `early_transitions` selects inputs of that value. All internal steps and outputs are still included.

## Comparing behaviours

Run the [listener example](#what-can-a-listener-observe) through [the input example](#when-is-an-input-chosen) in one session. The comparisons reuse the names created there.

Strong bisimulation checks that every move of either process has a matching reply by the other, with related continuations. A bound output is compared at one common fresh name. A silent action must be matched by a silent action. Here a private exchange implements a single silent prefix followed by a public report.

```pycon
>>> exchange = new(lambda k: Parallel(Send(k, u), receive(k, lambda x: Send(a, x))))
>>> report = Send(a, u)
>>> bisimilar(exchange, Tau(report), mode="late")
True
>>> bisimilar(exchange, Tau(report), mode="early")
True
>>> bisimilar(exchange, report)
False

```

Gabbay’s equation (18) defines the early comparison on early transitions. Python uses late transitions for both comparisons. It follows [equation (19) and the paragraph after it](https://gabbay.org.uk/papers/picfm.html#:~:text=Late%20bisimulation%20in%20the%20late%20transition%20system), where swapping the two quantifiers in the input clause gives the early comparison.

* In **late** mode, the default, choose one matching input that works for every message.
* In **early** mode, for every message, find a matching input. The choice may depend on the message.

Hirschkoff and Pous prove that the two tests agree for their finite, sum-free calculus π₀ in [Corollary 5.9](https://lmcs.episciences.org/823/pdf#page=18). Their [grammar in §5.1](https://lmcs.episciences.org/823/pdf#page=14) has one sort of names and only input and output prefixes. The Python model also has sorted messages and an explicit `Tau` prefix. In the example above, a private communication implements a silent step. The receiver uses the message `u` to send the report.

**Why can a finite program check every input?** The free names of the two processes form a finite support. A permutation fixing those names can exchange any two other names of the same sort. The answer must therefore agree on all such messages. The comparison checks the supported names of that sort and one fresh representative, just as [`nominal_sets.logic.forall`](src/nominal_sets/logic.py) does. It uses explicit loops so the search for one reply can pause while a deeper comparison runs. A joint `orbit_key((left, right))` lets the search reuse answers while preserving names shared by both processes.

## Comparing long sequences

When only one thread is present, its visible behaviour is a sequence of actions. The listener can give each input a distinct fresh name. Record each received or exported name by the position where it first became known, together with its sort. Later uses refer to that position. For example, sending one private channel twice produces a different sequence from sending two fresh channels.

A previously hidden channel cannot be used as the subject of an action until the listener learns it. Without a parallel partner the process blocks there. There is no conditional or choice in this language, so using the same value for two inputs can only identify names in the recorded sequence. Consequently two single threads agree for every input exactly when they agree on the distinct fresh inputs. Comparing their sequences in one pass avoids storing all suffixes.

With active parallel components, a received name can enable communication. The full transition search then checks the possible messages in the order required by early or late bisimulation. Both transition derivation and comparison use explicit stacks.

## Scope and verification

The process language has inactivity, silent prefixes, one-name sends and receives, parallel composition and restriction. There is no recursion, replication or choice operator. Every step consumes at least one prefix. The decision procedure consequently needs no depth cutoff. Deep nesting uses memory for the pending work. Parallel interleavings and distinct input assignments can still produce many states.

The paper uses one sort of names. Python also accepts sorted messages, requiring a matching input sort, and can group several private names in one `New`. Unused local declarations do not affect a transition. Each derivation yields a residual, even if another derivation has the same result. The labelled evaluator retains parallel branches such as `Stop()` that the internal evaluator simplifies.

### Can the listener tell which Python class I used?

Suppose `Ping` is a subclass of `Send`. A listener hears the channel and the message. Giving the operation a different Python class name adds no new action. Likewise, putting a stopped neighbour beside the sender leaves its behaviour unchanged.

```pycon
>>> from nominal_sets import Name
>>> from nominal_sets.pi import Parallel, Send, Stop
>>> from nominal_sets.pi_fm import bisimilar
>>> class Ping(Send):
...     pass
...
>>> a, b = Name(), Name()
>>> ping, send = Ping(a, b), Send(a, b)
>>> idle = Parallel(send, Stop())
>>> bisimilar(ping, idle), bisimilar(idle, send), bisimilar(ping, send)
(True, True, True)
>>> bisimilar(ping, Send(a, a))
False

```

The first two positive answers imply the third. This is **transitivity**. Changing the message in the last comparison gives the listener a real difference to observe.

### Testing the rules

Read the [worked tests for §3.2](tests/test_pi_fm.py) to trace individual processes. With the test extra installed, run `python -m nominal_sets.properties pi_fm -v`. The properties cover exported names, early input, renaming and substitution (Lemmas 28–29), agreement with internal execution, scope extension (Definition 32), private communication, repeated messages, silent prefixes, nested restrictions and shadowed inputs. The subclass test checks transitivity across an idle neighbour and varies the message and the process that follows the send in both modes.

For output sequences, the observer recognises each public identity. Private identities can differ between processes as long as repetitions agree. For silent prefixes, Hypothesis generates two runs of up to 1,500 steps followed by the same inactive process, send or receive. These processes are strongly bisimilar exactly when the counts agree. The implementation compares shared prefixes in a loop. A remaining τ immediately distinguishes the processes if the other side can only stop, send or receive. A parallel partner can introduce a matching τ through a private exchange.

The restriction test puts an offer beneath as many as 1,200 binders reusing the same token. It checks both a blocked private subject and a public output that exposes just one private name. The input test uses up to 1,500 nested receivers and verifies that an echo returns the last input, even when each receiver shadows its predecessor.

## Sources

* Murdoch J. Gabbay, [*The π-Calculus in FM*](https://doi.org/10.1007/978-94-017-0253-9_10), in *Thirty Five Years of Automating Mathematics* (2003), pp. 247–269. In the [author’s reading edition](https://gabbay.org.uk/papers/picfm.html), start with §3.2, Definitions 26–27 for the representation of a step. In [§3.3, Definition 32 and Theorem 33](https://gabbay.org.uk/papers/picfm.html#:~:text=Structural%20congruence%20implies%20early%20bisimilarity), scope extension is one of the laws of structural congruence, which implies **early** bisimilarity. The Python test also checks the same example in **late** mode.
* Jesper Bengtson and Joachim Parrow, [*Formalising the π-calculus using nominal logic*](https://doi.org/10.2168/LMCS-5(2:16)2009) (2009). Figure 1 gives the **Comm** and **Close** rules using separate notation for free and bound actions.
* Daniel Hirschkoff and Damien Pous, [*A Distribution Law for CCS and a New Congruence Result for the π-calculus*](https://doi.org/10.2168/LMCS-4(2:4)2008) (2008). [Corollary 5.9](https://lmcs.episciences.org/823/pdf#page=18) shows that ground, early and late bisimilarity coincide in π₀.
