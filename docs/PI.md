# Passing private channels in the π-calculus

**How can a server reply to an address it has never seen?** Suppose you ring a help desk and say “Call me back on 712”. The operator can use 712 only after hearing your first message.

Here is the same exchange as a tiny program. We call the two parties the *client* and the *server*. A **channel** is an address where one party can send a message to another.

| Step | Where do the parties meet? | What changes hands? |
|---|---|---|
| 1 | The help desk’s public channel, `desk` | The client gives the server its private reply address. |
| 2 | The reply address they now share | The server gives the client its answer. |

The reply address changes roles. In step 1 it is **the message**. In step 2 it is **the channel**. That is the essential idea of name passing in the π-calculus. The Python objects below describe plans for this exchange. They make no calls over a network.

[Guided experiment](../examples/README.md#pi) · [Script](../examples/pi.py) · [Implementation](../src/nominal_sets/pi.py) · [Property tests](../src/nominal_sets/properties/pi.py) · [Sources](#sources-and-scope)

Run `python3 -m examples pi --shell` beside `pyproject.toml`. On Windows, use `py -3` instead of `python3`. Look for `Do both parties now use the same private address? True`. Keep the prompt open to try the following steps.

Start with the server, the help desk operator. `receive` waits on a channel. Its second argument describes the plan for whatever arrives. Each call to `Name` creates a new identity. Here the operator will send `answer` to the incoming address. The function `steps` returns a tuple of possible next states. Can the server do anything on its own?

```pycon
>>> from nominal_sets import Name, support
>>> from nominal_sets.pi import New, Parallel, Send, Stop, Tau, new, outcomes, receive, steps
>>> desk, notice, answer = Name("desk"), Name("notice"), Name("answer")
>>> operator = receive(desk, lambda address: Send(address, answer))
>>> steps(operator)
()

```

The empty tuple `()` means that the server has to wait. Give it a client, the caller. `new` makes a fresh address, initially private to the client. `Send(channel, message, next_plan)` waits to hand over the message before continuing with `next_plan`. The client will forward the answer on a public channel called `notice` so we can check what came back.

```pycon
>>> def ask(reply):
...     wait = receive(reply, lambda message: Send(notice, message))
...     return Send(desk, reply, wait)
...
>>> caller = new(ask)
>>> connected, = steps(Parallel(caller, operator))
>>> isinstance(connected, New)
True
>>> support(connected) == {notice, answer}
True

```

`Parallel` puts the two plans side by side. There is exactly one possible first step. The comma in `connected, = ...` unpacks that single result. The server has now received the address.

Why does `support(connected)` omit that address? It lists the names that are still visible from outside. The state `connected` is a `New`, meaning that a private scope now encloses both parties. The client and server can use the address inside that scope. This extension of a private name’s scope is called **scope extrusion**.

Open the scope once to look at both parties together. The first part of the answer is a one-element tuple containing a fresh name for the private address. The second part holds the two plans.

```pycon
>>> (line,), both = connected.scope.open()
>>> both.left.channel == line == both.right.channel
True
>>> outgoing, = steps(connected)
>>> outgoing == Send(notice, answer)
True
>>> steps(outgoing)
()

```

The two parties agree on the channel, so step 2 delivers the answer. Now the client wants to report it. Why does it stop here? Nobody is listening on `notice`. Give it a listener, first at a new address that happens to have the same label, then at the actual address.

```pycon
>>> wrong = receive(Name("notice"), lambda message: Stop())
>>> steps(Parallel(outgoing, wrong))
()
>>> collector = receive(notice, lambda message: Stop())
>>> steps(Parallel(outgoing, collector)) == (Stop(),)
True

```

`()` means no step was possible. `(Stop(),)` means one step was possible and it finished the work. The distinction matters whenever you check whether a message was delivered.

**Did the client really forward the reply?** The collector ignores what it receives. Even our earlier check `outgoing == Send(notice, answer)` would pass if the caller always reported the fixed name `answer`. Keep the caller and replace just the operator. The new operator replies with a different name that has the same label. Predict which report the caller will make.

```pycon
>>> revised_answer = Name("answer")
>>> revised_answer.hint == answer.hint, revised_answer == answer
(True, False)
>>> substitute_operator = receive(desk, lambda address: Send(address, revised_answer))
>>> reconnected, = steps(Parallel(caller, substitute_operator))
>>> new_report, = steps(reconnected)
>>> new_report == Send(notice, revised_answer), new_report == outgoing
(True, False)

```

The channel is still `notice`. Only the message changed. Its identity tells us which reply came through.

In this example the server is the only listener on `desk`. A competing listener could receive the first message and learn the private address instead. Privacy here describes which processes can refer to a name at each step.

## Reading and building a process

| Calculus | Python | Effect |
|---|---|---|
| 0 | `Stop()` | Do nothing. |
| τ.P | `Tau(P)` | Take a silent step and continue as P. `Tau()` steps to `Stop()`. |
| ā⟨b⟩.P | `Send(a, b, P)` | Wait to send b on a, then continue as P. Omit P to stop afterwards. |
| a(x).P | `Receive(a, Abs(x, P))` | Wait on a, then substitute the received name for x in P. |
| P ∥ Q | `Parallel(P, Q)` | Make both sides available to communicate. |
| (νx)P | `New(Nom((x,), P))` | Keep x private to P. One scope can bind several names. |

The two forms of [scope in Nominal Sets](CORE.md#working-with-scopes) have different jobs here. In the input row, `Abs(x, P)` marks the places in the next plan `P` where the incoming message will go. In the last row, `Nom((x,), P)` keeps the name `x` private to `P`.

`receive(a, lambda x: ...)` and `new(lambda x: ...)` build these objects for you. Each calls its function once when constructing the plan, supplying a fresh name. Both accept `hint=` and `sort=` keyword arguments. A sort is a category of names. The standard calculus uses the default sort throughout. With several sorts, a receiver can take only a message of its parameter’s sort.

## Silent steps, races and blocked states

Continue from [the client and server](#passing-private-channels-in-the-π-calculus). Keep the same `desk` and `notice` objects so the processes can communicate.

A **prefix** is an action waiting at the front of a plan. A `Tau` prefix is a silent action that can advance on its own. Its continuation can communicate only after that first step. For example, delaying the server adds one step to the client exchange.

```pycon
>>> delayed = Parallel(caller, Tau(operator))
>>> ready, = steps(delayed)
>>> steps(ready) == (connected,)
True
>>> steps(Tau()) == (Stop(),)
True

```

Suppose two senders compete for a single reader. If the reader takes `red`, who is left waiting? Try the same race with two copies of `red`. We can ask for every possible next step with `steps`, or for distinct final states with `outcomes`.

```pycon
>>> red, blue = Name("red"), Name("blue")
>>> messages = Parallel(Send(desk, red), Send(desk, blue))
>>> listener = receive(desk, lambda received: Stop())
>>> competition = Parallel(messages, listener)
>>> steps(competition) == (Send(desk, blue), Send(desk, red))
True
>>> list(outcomes(competition)) == [Send(desk, blue), Send(desk, red)]
True
>>> duplicate = Parallel(Send(desk, red), Send(desk, red))
>>> same = Parallel(duplicate, listener)
>>> len(steps(same)), len(list(outcomes(same)))
(2, 1)

```

In the first race the losing sender still holds either `blue` or `red`. In the second there are two ways to make a move, both leaving the same message waiting. This is why the last line gives `(2, 1)`.

`steps` lists enabled τ prefixes from left to right, then communicating pairs by sender position and receiver position. It considers only actions that are ready now. It opens each active private scope at fresh names, so moving its boundary across a neighbouring process leaves that neighbour’s free names untouched. A matching pair releases both continuations. The receiving continuation uses `Abs.instantiate`, which protects the message from capture by nested inputs or restrictions.

`outcomes` explores schedules depth first. It carries the private names and a left-to-right list of active prefixes. Until the first choice there is only one path. Once paths can meet, it compares the lists under their private binders, so renaming a private name cannot introduce a second outcome. Swapping two parallel components can still change the order. To return an outcome it drops unused restrictions and builds a balanced tree, keeping wide systems shallow. A silent step from `Tau` removes one prefix. Communication removes two. Search therefore terminates on finite syntax, although the number of states can grow quickly.

The evaluator uses an explicit stack for nested restrictions and parallel components. It freshens all binders in a restricted subtree in one pass. If the only active prefix is a τ, `outcomes` follows its continuation immediately. This avoids keeping a copy of every suffix of a long sequence. `steps` still advances exactly once, and `outcomes` still explores every choice when more than one prefix is active.

```pycon
>>> long_wait = Send(notice, answer)
>>> for _ in range(1500):
...     long_wait = Tau(long_wait)
...
>>> isinstance(steps(long_wait)[0], Tau)
True
>>> list(outcomes(long_wait)) == [Send(notice, answer)]
True

```

## Sources and scope

In [*A Calculus of Mobile Processes, I*](https://doi.org/10.1016/0890-5401(92)90008-4) (1992), Robin Milner, Joachim Parrow and David Walker explain [how a message can change which processes can communicate](https://www.pure.ed.ac.uk/ws/portalfiles/portal/16426053/A_Calculus_of_Mobile_Processes_I.pdf#page=2). Here the server learns where to reply from the client's first message.

Jesper Bengtson and Joachim Parrow give a nominal account of binding in [*Formalising the π-calculus using nominal logic*](https://doi.org/10.2168/LMCS-5(2:16)2009) (2009). Their [Figure 2, law (4)](https://lmcs.episciences.org/832/pdf#page=21) allows a restriction to move across a parallel component when the restricted name is fresh for that component.

This implementation uses a finite synchronous fragment with one name per message. Replication, recursive definitions and sums are outside its scope. The Hypothesis group `python -m nominal_sets.properties pi` checks message races against permutations, private reply delivery, scope independence, sort matching and the effect of renaming. The nested delivery property reuses one private token in up to 1,200 nested scopes. The receiver must keep its own public report channel even when that channel was written with the same token.

In Murdoch J. Gabbay’s [*The π-Calculus in FM*](https://doi.org/10.1007/978-94-017-0253-9_10), §3.1, equation (11) defines the process datatype. The silent prefix `Tau` corresponds to the τ case of the [recursion scheme in equation (12)](https://gabbay.org.uk/papers/picfm.html#:~:text=primitive%20recursion%20scheme). The [FM case study](PI_FM.md) uses this syntax to model labelled transitions and compare processes by bisimulation. For example, a send waiting on a public channel can still offer a visible output to its environment.

---

[Guide index](README.md) · [All short exercises](../examples/README.md#choose-a-script) · [Project home](../README.md)
