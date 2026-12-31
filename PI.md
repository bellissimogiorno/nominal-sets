# Passing private channels in the π-calculus

A client creates a private reply channel, sends its name on a shared request channel and waits for the answer. In this example the server is the only receiver on the request channel. Communication extends the private name's scope to include the server, which can now reply. This is **scope extrusion**. A competing receiver on the request channel could win the race and learn the private name instead.

[Guided experiment](examples/README.md#pi) · [Script](examples/pi.py) · [Implementation](src/nominal_sets/pi.py) · [Property tests](src/nominal_sets/properties/pi.py) · [Sources](#sources-and-scope)

Run `python -m examples pi` beside `pyproject.toml` to see the exchange. Look for `Do both parties now use the same private address? True`. The second half of the demonstration lets two senders compete and shows which one stays waiting in each possible outcome.

Follow the exchange in Python. `new` creates a private address, `Send` carries a name on a channel and `receive` says what to do with the name that arrives. `Parallel` puts the client and server together. Each call to `steps` lists the possible next states after one interaction.

```pycon
>>> from nominal_sets import Name, support
>>> from nominal_sets.pi import New, Parallel, Send, Stop, Tau, new, outcomes, receive, steps
>>> request, report, value = Name("request"), Name("report"), Name("value")
>>> client = new(lambda reply: Send(request, reply,
...     receive(reply, lambda answer: Send(report, answer))))
>>> server = receive(request, lambda address: Send(address, value))
>>> waiting, = steps(Parallel(client, server))
>>> isinstance(waiting, New)
True
>>> support(waiting) == {report, value}
True
>>> (private,), pair = waiting.scope.open()
>>> pair.left.channel == private == pair.right.channel
True
>>> steps(waiting) == (Send(report, value),)
True

```

The first step sends an address. The remaining input and output share one private name, which is why we inspect them in a **single opening**. The second step sends the answer. The client offers it on the report channel and then waits for a receiver. That final send is blocked, a different outcome from successful completion at `Stop()`.

## Reading and building a process

| Calculus | Python | Effect |
|---|---|---|
| 0 | `Stop()` | Do nothing. |
| τ.P | `Tau(P)` | Take a silent step and continue as P. `Tau()` steps to `Stop()`. |
| ā⟨b⟩.P | `Send(a, b, P)` | Wait to send b on a, then continue as P. Omit P to stop afterwards. |
| a(x).P | `Receive(a, Abs(x, P))` | Wait on a, then substitute the received name for x in P. |
| P ∥ Q | `Parallel(P, Q)` | Make both sides available to communicate. |
| (νx)P | `New(Nom((x,), P))` | Keep x private to P. One scope can bind several names. |

`receive(a, lambda x: ...)` and `new(lambda x: ...)` call the builder once, when constructing the syntax. Each supplies a fresh name. Both accept `hint=` and `sort=` keyword arguments. The standard one-sort calculus uses the default sort throughout. With several sorts, a receiver can take only a message of its parameter's sort.

## Silent steps, races and blocked states

Continue from [the client and server](#passing-private-channels-in-the-π-calculus). Keep the same `request` and `report` objects so the processes can communicate.

A `Tau` prefix can advance on its own. Its continuation can communicate only after that first step. For example, delaying the server adds one step to the client exchange.

```pycon
>>> delayed = Parallel(client, Tau(server))
>>> ready, = steps(delayed)
>>> steps(ready) == (waiting,)
True
>>> steps(Tau()) == (Stop(),)
True

```

`steps` lists enabled τ prefixes from left to right, then communicating pairs by sender position and receiver position. Each choice gives one successor, even if two choices give the same result. Here the losing sender remains blocked.

```pycon
>>> a, b = Name("a"), Name("b")
>>> offers = Parallel(Send(request, a), Send(request, b))
>>> race = Parallel(offers, receive(request, lambda received: Stop()))
>>> steps(race) == (Send(request, b), Send(request, a))
True
>>> list(outcomes(race)) == [Send(request, b), Send(request, a)]
True
>>> duplicate = Parallel(Send(request, a), Send(request, a))
>>> same = Parallel(duplicate, receive(request, lambda received: Stop()))
>>> len(steps(same)), len(list(outcomes(same)))
(2, 1)

```

`steps` exposes only unguarded prefixes. It first opens each active restriction at fresh names, so moving its scope across other parallel processes cannot capture their free names. A matching pair releases both continuations. The receiving continuation uses `Abs.instantiate`, which protects the message from capture by nested inputs or restrictions.

`outcomes` explores schedules depth first. It carries the private names and a left-to-right list of active prefixes. Until the first choice there is only one path. Once paths can meet, it compares the lists under their private binders, so renaming a private name cannot introduce a second outcome. Swapping two parallel components can still change the order. Only when returning an outcome does it drop unused restrictions and build a balanced tree, keeping wide systems shallow. A silent step from `Tau` removes one prefix. Communication removes two. Search therefore terminates on finite syntax, although the number of states can grow quickly.

The evaluator uses an explicit stack for nested restrictions and parallel components. It freshens all binders in a restricted subtree in one pass. If the only active prefix is a τ, `outcomes` follows its continuation immediately. This avoids keeping a copy of every suffix of a long sequence. `steps` still advances exactly once, and `outcomes` still explores every choice when more than one prefix is active.

```pycon
>>> long_wait = Send(report, value)
>>> for _ in range(1500):
...     long_wait = Tau(long_wait)
...
>>> isinstance(steps(long_wait)[0], Tau)
True
>>> list(outcomes(long_wait)) == [Send(report, value)]
True

```

## Sources and scope

In [*A Calculus of Mobile Processes, I*](https://doi.org/10.1016/0890-5401(92)90008-4) (1992), Robin Milner, Joachim Parrow and David Walker explain [how a message can change which processes can communicate](https://www.pure.ed.ac.uk/ws/portalfiles/portal/16426053/A_Calculus_of_Mobile_Processes_I.pdf#page=2). Here the server learns where to reply from the client's first message.

Jesper Bengtson and Joachim Parrow give a nominal account of binding in [*Formalising the π-calculus using nominal logic*](https://doi.org/10.2168/LMCS-5(2:16)2009) (2009). Their [Figure 2, law (4)](https://lmcs.episciences.org/832/pdf#page=21) allows a restriction to move across a parallel component when the restricted name is fresh for that component.

This implementation uses a finite synchronous fragment with one name per message. Replication, recursive definitions and sums are outside its scope. The Hypothesis group `python -m nominal_sets.properties pi` checks message races against permutations, private reply delivery, scope independence, sort matching and the effect of renaming. The nested delivery property reuses one private token in up to 1,200 nested scopes. The receiver must keep its own public report channel even when that channel was written with the same token.

In Murdoch J. Gabbay’s [*The π-Calculus in FM*](https://doi.org/10.1007/978-94-017-0253-9_10), §3.1, equation (11) defines the process datatype. The silent prefix `Tau` corresponds to the τ case of the [recursion scheme in equation (12)](https://gabbay.org.uk/papers/picfm.html#:~:text=primitive%20recursion%20scheme). The [FM case study](PI_FM.md) uses this syntax to model labelled transitions and compare processes by bisimulation. For example, a send waiting on a public channel can still offer a visible output to its environment.
