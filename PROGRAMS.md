# Three small languages for names

These examples come from Murdoch J. Gabbay’s [Nominal Haskell](https://github.com/bellissimogiorno/nominal). For the shared idea of a local name, see §3 of his [*Foundations of nominal techniques*](https://doi.org/10.2178/bsl/1305810911).

What changes when you give something a local name? Pick a question and run its command in the folder containing `pyproject.toml`. Each section also works in a fresh Python session with [the library installed](examples/README.md#install-for-your-own-programs).

| Question | Run without installing |
|---|---|
| [Which of two inputs comes back?](#untyped-lambda-calculus) | `python -m examples untyped_lambda` |
| [Can exchanging two registers change the answer?](#assembly) | `python -m examples assembly` |
| [Can a new edge reach a private vertex?](#graphs-with-private-vertices) | `python -m examples private_graph` |

## Untyped lambda calculus

[Guided experiment](examples/README.md#untyped_lambda) · [Script](examples/untyped_lambda.py) · [Implementation](src/nominal_sets/untyped_lambda.py) · [Property tests](src/nominal_sets/properties/programs.py) · Haskell [UntypedLambda.hs](https://github.com/bellissimogiorno/nominal/blob/master/src/Language/Nominal/Examples/UntypedLambda.hs)

Read `λx.λy.x` like Python’s `lambda x: lambda y: x`. It takes two inputs in turn and returns the first. Try supplying `y` first. Does it matter that the next parameter is also called `y`?

`Var(x)` is a use of a variable, `lam` builds a function and `App` supplies an argument. Here `whnf` evaluates until it reaches a function waiting for its next input.

```pycon
>>> from nominal_sets import Name, support
>>> from nominal_sets.untyped_lambda import App, Var, lam, whnf
>>> x, y, z = Name("x"), Name("y"), Name("z")
>>> term = App(lam(x, lam(y, Var(x))), Var(y))
>>> result = whnf(term)
>>> result == lam(z, Var(y)) and support(result) == {y}
True
>>> whnf(App(result, Var(z))) == Var(y)
True

```

We can call the waiting parameter `z`. The first input `y` stays free, so the answer is still `y` when we supply `z` second.

### How much evaluation is enough?

`whnf` stands for **weak head normal form**. Evaluation stops at an unapplied lambda or a variable followed by zero or more arguments. Here `loop` would run forever if evaluated, but there is no function to apply at `Var(y)`. We can return the whole call unchanged in zero steps.

```pycon
>>> duplicate = lam(x, App(Var(x), Var(x)))
>>> loop = App(duplicate, duplicate)
>>> whnf(App(Var(y), loop), max_steps=0) == App(Var(y), loop)
True

```

The default budget is 100 beta steps. If another step is needed, `whnf` raises `RuntimeError`. The [System F normaliser](SYSTEM_F.md) also reduces inside function bodies and arguments. Run `python -m examples untyped_lambda` for a [guided comparison with a Python function](examples/untyped_lambda.py). Its `haskell_examples` function reproduces `example1` and `example2` from [UntypedLambda.hs](https://github.com/bellissimogiorno/nominal/blob/master/src/Language/Nominal/Examples/UntypedLambda.hs).

**Where the evaluators differ.** In [`nom` 0.1.0.2](https://hdiff.luite.com/diff/nom/0.1.0.1/0.1.0.2), `whnf` reduces a call only when its function is already a lambda. Consider `((λx.x) (λy.y)) z`. The function of the outer call is itself a call, so the Haskell rule leaves the expression unchanged. Python first evaluates the inner call, exposing the second identity function, then applies it to `z`.

```pycon
>>> nested = App(App(lam(x, Var(x)), lam(y, Var(y))), Var(z))
>>> whnf(nested, max_steps=2) == Var(z)
True

```

Depth and reduction count measure different things. Substituting `y` for `x` below takes a single beta step. It passes through 1,200 binders, all of which must leave the incoming `y` free. Build the term in a loop so that constructing it also uses a bounded Python call stack.

```pycon
>>> deep = Var(x)
>>> for _ in range(1200):
...     deep = lam(y, deep)
...
>>> result = whnf(App(lam(x, deep), Var(y)), max_steps=1)
>>> support(result) == {y}
True

```

## Assembly

[Guided experiment](examples/README.md#assembly) · [Script](examples/assembly.py) · [Implementation](src/nominal_sets/assembly.py) · [Property tests](src/nominal_sets/properties/programs.py) · Haskell [Assembly1.hs](https://github.com/bellissimogiorno/nominal/blob/master/src/Language/Nominal/Examples/Assembly1.hs) and [Assembly2.hs](https://github.com/bellissimogiorno/nominal/blob/master/src/Language/Nominal/Examples/Assembly2.hs)

Think of a register as a named place to store a number. First add 4 and 1. The [assembly interpreter](src/nominal_sets/assembly.py) gives the sum a fresh register, `r`, and passes its name to the next instruction. Reusing `r` in both operand positions adds 5 to itself. `Ret` returns that sum.

```pycon
>>> from nominal_sets import assembly as asm
>>> twice = asm.add(asm.Lit(4), asm.Lit(1), lambda r: asm.add(r, r, asm.Ret))
>>> asm.evaluate(twice)
10

```

Run `python -m examples assembly` to compare [two programs](examples/assembly.py). Both compute 3 and then 6. Exchanging the registers just before returning changes the result from 6 to 3.

In the Haskell files, compare `example1` in each. The second program inserts `Swp` immediately before `Ret`. Both `evalProg` definitions supply a computed literal to the rest of the program by substitution. The Python interpreter combines the two languages. `add` binds the sum to a fresh register for subsequent instructions. `Swp` exchanges the registers used by the remaining instructions. `normalise` keeps track of the accumulated permutation as it scans the program. If there are no swaps, it returns the same program after a constant-space scan. Otherwise each exchange changes two entries. Both declarations and reads follow the current permutation, so a local binding cannot capture a free register.

`evaluate` swaps the register contents directly. An unassigned register carries its original name, so swapping it is harmless and reading it still identifies the right missing register. The evaluator needs no normalised copy. Both operands see the old value before a new binding takes effect. In this straight-line language each binding extends to the end of the program, so the evaluator can update the register table without copying the remaining instructions at every step.

With the test extra installed, `python -m nominal_sets.properties programs.AssemblyLaws -v` also checks long sequences of exchanges. The test follows one register backwards through more than a thousand swaps. It then checks that the normalised program reads the expected free register, even when a local addition originally bound that same name.

## Graphs with private vertices

[Guided experiment](examples/README.md#private_graph) · [Script](examples/private_graph.py) · [Implementation](src/nominal_sets/graph.py) · [Property tests](src/nominal_sets/properties/programs.py) · Haskell [Graph.hs](https://github.com/bellissimogiorno/nominal/blob/master/src/Language/Nominal/Examples/Graph.hs)

Start with an edge from a source to a relay. Make the relay private, then connect the graph to a new target. Predict which vertices will have an edge to the target.

In the [graph algebra](src/nominal_sets/graph.py), `Vertex(x)` makes a one-vertex graph. `Overlay` takes the union of two graphs. Public vertices coincide when their labels agree under [`alpha_eq`](CORE.md#equality-permutations-and-unification). For example, the labels `1` and `True` give distinct vertices even though Python considers the values equal. `Connect` also adds directed edges from each exposed left vertex to each exposed right vertex. `Nom((y,), inside)` marks `y` as local to `inside`. `Restrict` uses this scope to hide the relay from later connections.

```pycon
>>> from nominal_sets import Name, Nom, graph as g
>>> x, y, z = Name("source"), Name("relay"), Name("target")
>>> inside = g.Connect(g.Vertex(x), g.Vertex(y))
>>> private = g.Restrict(Nom((y,), inside))
>>> diagram = g.Connect(private, g.Vertex(z))
>>> g.public_vertices(diagram) == (x, z)
True
>>> (relay,), network = g.to_network(diagram).open()
>>> network.edges == ((x, relay), (x, z))
True

```

The [Haskell source added in 0.1.0.2](https://hdiff.luite.com/diff/nom/0.1.0.1/0.1.0.2) defines the graph constructors and `foldg`. Its comments sketch how to connect only free vertices. Python’s `to_network` implements that interpretation. The internal edge to the relay survives. Only the exposed source gains a new edge to the target. Use `g.fold` for other interpretations. The restriction handler receives the result under a `Nom`.

The fold gives every occurrence of a restriction its own fresh names in one pass, then combines results from the leaves upwards using an explicit stack. This also works when a deeply nested graph reuses the same token at several levels. The nearest enclosing restriction binds each occurrence. A large `Connect` can still create many edges. Use `public_vertices` when only the exposed labels matter.

Run `python -m examples private_graph` to see the [two copies of a relay path](examples/private_graph.py).
