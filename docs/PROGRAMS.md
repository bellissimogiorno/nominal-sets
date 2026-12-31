# Three small languages for names

**A calculator adds 1 and 2, doubles the result, then returns 3. Where did the 6 go?**

The calculator has two places to keep numbers. Once it has 3 in one place and 6 in the other, it matters which one the last instruction reads. Follow the [two registers](#assembly) to see how a single exchange changes the answer.

The same question comes up in functions and networks. Which input does a function remember? Which vertices can a new edge reach? Choose a question and run its command beside `pyproject.toml`. On Windows, replace `python3` with `py -3`. The command leaves you at `>>>`. Type the examples from that section in order. With [the library installed](../examples/README.md#install-for-your-own-programs), you can also start any section in a fresh Python session.

| Question | Run without installing |
|---|---|
| [Which of two inputs comes back?](#untyped-lambda-calculus) | `python3 -m examples untyped_lambda --shell` |
| [Can exchanging two registers change the answer?](#assembly) | `python3 -m examples assembly --shell` |
| [Can a new edge reach a private vertex?](#graphs-with-private-vertices) | `python3 -m examples private_graph --shell` |

These examples come from Murdoch J. Gabbay’s [Nominal Haskell](https://github.com/bellissimogiorno/nominal). For the shared idea of a local name, see §3 of his [*Foundations of nominal techniques*](https://doi.org/10.2178/bsl/1305810911).

## Untyped lambda calculus

[Guided experiment](../examples/README.md#untyped_lambda) · [Script](../examples/untyped_lambda.py) · [Implementation](../src/nominal_sets/untyped_lambda.py) · [Property tests](../src/nominal_sets/properties/programs.py) · Haskell [UntypedLambda.hs](https://github.com/bellissimogiorno/nominal/blob/master/src/Language/Nominal/Examples/UntypedLambda.hs)

For a Python prompt, run `python3 -m examples untyped_lambda --shell` beside `pyproject.toml`. On Windows replace `python3` with `py -3`.

**How can the second input steal the place of the first?** The script names its inputs `x` and `y`. Here we use `a` and `b` to keep the two examples separate. Try this in Python. `choose` takes a first input `a`, then gives you a second function. Whatever you supply for `b`, that function returns `a`.

```pycon
>>> choose = lambda a: lambda b: a
>>> waiting = choose("first")
>>> waiting("second")
'first'

```

The little language here represents that function as `λa.λb.a`. Read `λa.` as “take an input called `a`”. We can write functions and calls without assigning types to their inputs. That is what *untyped* means here.

This time supply a **variable** called `b` first. It belongs to the caller. Inside `λb.a`, changing just the last letter to `b` would give `λb.b`. That returns the second input! To keep the outside `b`, we can call the waiting parameter `c` and write `λc.b`.

`a = Name("a")` creates a marker. `Var(a)` represents a use of that marker, `lam` binds a parameter and `App` builds a call. Here `whnf` evaluates until the function is waiting for its second input. `support` tells us which names it still reads from outside.

```pycon
>>> from nominal_sets import Name, support
>>> from nominal_sets.untyped_lambda import App, Var, lam, whnf
>>> a, b, c = Name("a"), Name("b"), Name("c")
>>> term = App(lam(a, lam(b, Var(a))), Var(b))
>>> waiting_term = whnf(term)
>>> waiting_term == lam(c, Var(b)) and support(waiting_term) == {b}
True
>>> wrong_term = lam(b, Var(b))
>>> whnf(App(waiting_term, Var(c))) == Var(b)
True
>>> whnf(App(wrong_term, Var(c))) == Var(c)
True

```

The two calls get the same second argument, `c`. The correct function returns the outside `b`. The faulty one returns `c`. We say the waiting parameter has **captured** the reference that used to belong to the caller.

### How much evaluation is enough?

If you jumped here, run the [first example](#untyped-lambda-calculus) for `lam`, `whnf` and the names `a`, `b` and `c`.

`whnf` stands for **weak head normal form**. Evaluation stops at an unapplied lambda or a variable followed by zero or more arguments. Here `loop` reproduces itself at each step, so it could never finish. There is no function to apply at `Var(b)`. We can return the whole call unchanged in zero steps.

```pycon
>>> duplicate = lam(a, App(Var(a), Var(a)))
>>> loop = App(duplicate, duplicate)
>>> whnf(App(Var(b), loop), max_steps=0) == App(Var(b), loop)
True

```

Supplying a lambda’s argument in place of its parameter counts as one **beta step**. The default budget is 100 such steps. If another step is needed, `whnf` raises `RuntimeError`. The [System F normaliser](SYSTEM_F.md) also reduces inside function bodies and arguments. Run `python3 -m examples untyped_lambda --shell` for a [guided comparison with a Python function](../examples/untyped_lambda.py). Its `haskell_examples` function reproduces `example1` and `example2` from [UntypedLambda.hs](https://github.com/bellissimogiorno/nominal/blob/master/src/Language/Nominal/Examples/UntypedLambda.hs).

**Where the evaluators differ.** In [`nom` 0.1.0.2](https://hdiff.luite.com/diff/nom/0.1.0.1/0.1.0.2), `whnf` reduces a call only when its function is already a lambda. Consider `((λa.a) (λb.b)) c`. The function of the outer call is itself a call, so the Haskell rule leaves the expression unchanged. Python first evaluates the inner call, exposing the second identity function, then applies it to `c`.

```pycon
>>> nested = App(App(lam(a, Var(a)), lam(b, Var(b))), Var(c))
>>> whnf(nested, max_steps=2) == Var(c)
True

```

Depth and reduction count measure different things. Substituting `b` for `a` below takes a single beta step. It passes through 1,200 binders, all of which must leave the incoming `b` free. Build the term in a loop so that constructing it also uses a bounded Python call stack.

```pycon
>>> deep = Var(a)
>>> for _ in range(1200):
...     deep = lam(b, deep)
...
>>> deep_result = whnf(App(lam(a, deep), Var(b)), max_steps=1)
>>> support(deep_result) == {b}
True

```

## Assembly

[Guided experiment](../examples/README.md#assembly) · [Script](../examples/assembly.py) · [Implementation](../src/nominal_sets/assembly.py) · [Property tests](../src/nominal_sets/properties/programs.py) · Haskell [Assembly1.hs](https://github.com/bellissimogiorno/nominal/blob/master/src/Language/Nominal/Examples/Assembly1.hs) and [Assembly2.hs](https://github.com/bellissimogiorno/nominal/blob/master/src/Language/Nominal/Examples/Assembly2.hs)

For a Python prompt, run `python3 -m examples assembly --shell` beside `pyproject.toml`. On Windows replace `python3` with `py -3`.

**Why does doubling 3 give us 3 back?** A register is a named place to store a number. The calculator has two of them, `v` and `w`. Read down the table and cover the last row. What will `return w` give after the two additions? What if we run the last row too?

| Instruction | Value in `v` | Value in `w` |
|---|---:|---:|
| Store `1 + 2` in `v` | 3 | empty |
| Store `v + v` in `w` | 3 | 6 |
| Exchange the contents of `v` and `w` | 6 | 3 |

Here is the [assembly interpreter](../src/nominal_sets/assembly.py) in use. `Lit` holds a number. `add` builds an instruction and gives the next function a **reference** to its result register. `Ret` says which register to read at the end. Only `evaluate` does the arithmetic.

```pycon
>>> from nominal_sets import assembly as asm
>>> def calculate(finish):
...     def double(v):
...         return asm.add(v, v, lambda w: finish(v, w))
...     return asm.add(asm.Lit(1), asm.Lit(2), double)
...
>>> direct = calculate(lambda v, w: asm.Ret(w))
>>> exchanged = calculate(lambda v, w: asm.Swp(v, w, asm.Ret(w)))
>>> asm.evaluate(direct), asm.evaluate(exchanged)
(6, 3)

```

What if the calculator simply returns `v` without any exchange? We still get 3. If we checked only the answer, we could accidentally omit the very instruction we came to study. Compare the two programs first as written and then after `normalise` has removed the exchange by rewriting the read that follows it.

```pycon
>>> read_first = calculate(lambda v, w: asm.Ret(v))
>>> asm.evaluate(exchanged) == asm.evaluate(read_first)
True
>>> exchanged == read_first
False
>>> asm.normalise(exchanged) == read_first
True
>>> asm.normalise(exchanged) == direct
False

```

Every call to `calculate` allocates new names for the two registers. The comparison allows consistent changes to those names. It still distinguishes the register that received the first sum from the one that received the second. Run `python3 -m examples assembly --shell` to trace the [same programs](../examples/assembly.py).

In the Haskell files, compare `example1` in each. The second program inserts `Swp` immediately before `Ret`. Both `evalProg` definitions supply a computed literal to the rest of the program by substitution. The Python interpreter combines the two languages. `add` binds the sum to a fresh register for subsequent instructions. `Swp` exchanges the registers used by the remaining instructions. `normalise` keeps track of the accumulated permutation as it scans the program. If there are no swaps, it returns the same program after a constant-space scan. Otherwise each exchange changes two entries. Both declarations and reads follow the current permutation, so a local binding cannot capture a free register.

`evaluate` swaps the register contents directly. An unassigned register carries its original name. Swapping it is allowed. A later read of that missing value raises `NameError` and identifies the original unassigned register. The evaluator needs no normalised copy. Both operands see the old value before a new binding takes effect. In this straight-line language each binding extends to the end of the program, so the evaluator can update the register table without copying the remaining instructions at every step.

With the test extra installed, `python -m nominal_sets.properties programs.AssemblyLaws -v` also checks long sequences of exchanges. The test follows one register backwards through more than a thousand swaps. It then checks that the normalised program reads the expected free register, even when a local addition originally bound that same name.

## Graphs with private vertices

[Guided experiment](../examples/README.md#private_graph) · [Script](../examples/private_graph.py) · [Implementation](../src/nominal_sets/graph.py) · [Property tests](../src/nominal_sets/properties/programs.py) · Haskell [Graph.hs](https://github.com/bellissimogiorno/nominal/blob/master/src/Language/Nominal/Examples/Graph.hs)

For a Python prompt, run `python3 -m examples private_graph --shell` beside `pyproject.toml`. On Windows replace `python3` with `py -3`.

**Does hiding a relay delete its existing link?** Imagine a network with just one wire, from a source to a relay. Make the relay private. Now attach a target to every visible vertex. Draw the arrows you expect. Does the source still reach the relay? Can the relay reach the target?

In the [graph algebra](../src/nominal_sets/graph.py), `Vertex(x)` makes a one-vertex graph. `Overlay` takes the union of two graphs. Public vertices coincide when their labels agree under [`alpha_eq`](CORE.md#equality-permutations-and-unification). For example, the labels `1` and `True` give distinct vertices even though Python considers the values equal. `Connect` also adds directed edges from each exposed left vertex to each exposed right vertex. `Nom((y,), inside)` marks `y` as local to `inside`. `Restrict` uses this scope to hide the relay from later connections.

```pycon
>>> from nominal_sets import Name, Nom, graph as g
>>> x, y, z = Name("source"), Name("relay"), Name("target")
>>> inside = g.Connect(g.Vertex(x), g.Vertex(y))
>>> private = g.Restrict(Nom((y,), inside))
>>> diagram = g.Connect(private, g.Vertex(z))
>>> g.public_vertices(diagram) == (x, z)
True
>>> (relay_id,), opened_network = g.to_network(diagram).open()
>>> opened_network.edges == ((x, relay_id), (x, z))
True
>>> (relay_id, z) in opened_network.edges
False

```

The source still reaches the relay. It also reaches the new target. The relay gains no outgoing edge. As a check, leave out the hiding step and use `inside` directly.

```pycon
>>> public = g.Connect(inside, g.Vertex(z))
>>> _, visible_network = g.to_network(public).open()
>>> (y, z) in visible_network.edges
True

```

Open each network once and use the names returned by that opening. The private relay gets a fresh identity. Testing for the original `y` in the private network could miss an erroneous edge.

**Would the same edge test work with mixed labels?** Give vertex `1` an edge to `z` and leave vertex `True` isolated. The graph keeps the vertices distinct. Python's `in` uses ordinary tuple equality, so it reports an edge from `True` as well.

```pycon
>>> from nominal_sets import alpha_eq
>>> mixed = g.Overlay(g.Connect(g.Vertex(1), g.Vertex(z)), g.Vertex(True))
>>> _, mixed_network = g.to_network(mixed).open()
>>> alpha_eq(mixed_network.vertices, (1, z, True))
True
>>> (True, z) in mixed_network.edges
True
>>> any(alpha_eq((True, z), edge) for edge in mixed_network.edges)
False

```

Use the last test when the label type matters. Converting the vertices to a Python set would also merge `1` and `True`.

The [Haskell source added in 0.1.0.2](https://hdiff.luite.com/diff/nom/0.1.0.1/0.1.0.2) defines the graph constructors and `foldg`. Its comments sketch how to connect only free vertices. Python’s `to_network` implements that interpretation. Use `g.fold` for other interpretations. The restriction handler receives the result under a `Nom`.

The fold gives every occurrence of a restriction its own fresh names in one pass, then combines results from the leaves upwards using an explicit stack. This also works when a deeply nested graph reuses the same token at several levels. The nearest enclosing restriction binds each occurrence. A large `Connect` can still create many edges. Use `public_vertices` when only the exposed labels matter.

Run `python3 -m examples private_graph --shell` to see the [two copies of a relay path](../examples/private_graph.py).

---

[Guide index](README.md) · [All short exercises](../examples/README.md#choose-a-script) · [Project home](../README.md)
