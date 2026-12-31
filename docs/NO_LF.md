# From de Bruijn indices to names in No

**Can you erase the parameter names in a function and still tell which input it uses?**

Try this in ordinary Python. Give `wrap` a function, then give the function it returns a word. What will the last line do?

```pycon
>>> def wrap(g):
...     def apply(u):
...         return g(u)
...     return apply
...
>>> measure = wrap(len)
>>> measure("cat")
3

```

In `return g(u)`, where do `g` and `u` come from? Read upwards from that line. The nearest parameter is `u`, the word `"cat"`. Skip that one and you reach `g`, the function `len`. Suppose we wrote down just how many parameters to skip.

| What we need | Where to look | How many to skip |
|---|---|---|
| The word `u` | `def apply(u)` | 0 |
| The function `g` | `def wrap(g)` | 1 |

Edward Kmett’s [No](https://github.com/ekmett/no) is a language for describing programs and proofs. Its logical framework (LF) uses these distances, called **de Bruijn indices**, to record which parameter each use refers to. In our display, `g(u)` becomes `(#1 #0)`. Read that as “call the function one place back with the nearest input”. A plain `0` without the `#` still means the number zero.

Run `python3 -m examples no_lf --shell` beside `pyproject.toml` to try the [script](../examples/no_lf.py) without installing packages or Rust. On Windows, replace `python3` with `py -3`. Look for `(λ. (#1 #0))` in step 3. The `λ.` introduces the nearest input. The outside function in that step has the same spelling as the input. The two distances keep their roles clear. In the guide we use our own `g` and `u` so you can still try the script’s example afterwards.

[Guided experiment](../examples/README.md#no_lf) · [Script](../examples/no_lf.py) · [Index conversion](../src/nominal_sets/debruijn.py) · [Programs](../src/nominal_sets/no_lf.py) · [Proofs](../src/nominal_sets/no_preservation.py) · [Type checker](../src/nominal_sets/no_core.py) · [Tests](#check-the-correspondence) · [Rust sources](#where-the-syntax-occurs)

**What changes when you add a parameter?** At the script’s `>>>` prompt or in a new Python session with [the library installed](../examples/README.md#install-for-your-own-programs), use one `Name` marker per parameter. Write the available names in a list, nearest first. Watch what happens to `g` as we go from the body of `wrap` to the body of `apply`.

```pycon
>>> from nominal_sets import Abs, Name, debruijn as db
>>> g, u = Name("g"), Name("u")
>>> db.encode(g, [g])
Index(index=0)
>>> db.encode(g, [u, g])
Index(index=1)
>>> db.encode((g, u), [u, g])
(Index(index=1), Index(index=0))
>>> db.decode(db.Index(1), [u, g]) == g
True

```

Adding `u` changes the distance to `g`. The marker for `g` stays the same. Use `Abs` to link a parameter to its uses and `db.Scope` to record the same boundary after removing the names. The tuple below records the two references in order. We will build the actual call [a little later](#look-past-the-nearest-binder).

```pycon
>>> named = Abs(g, Abs(u, (g, u)))
>>> indexed = db.Scope(db.Scope((db.Index(1), db.Index(0))))
>>> db.encode(named) == indexed
True
>>> db.decode(indexed) == named
True

```

The decoder chooses fresh names. The comparison checks that each use still points to the same parameter position. You can start a fresh Python session at any major section below. Run its blocks in order.

| Experiment | Question | Python implementation |
|---|---|---|
| [Evaluate a program](#replay-the-example) | Why does calling the identity on zero still give a number? | [Object language](../src/nominal_sets/no_lf.py) and [derivations](../src/nominal_sets/no_preservation.py) |
| [Trace an open proof](#six-binders-two-uses-of-zero) | Which declaration does each reference reach? | [Generic index conversion](../src/nominal_sets/debruijn.py) |
| [Redeem a ticket](#one-ticket-two-choices) | Can a ticket appear in two alternatives and still be spent once? | [Quantitative LF fragment](../src/nominal_sets/no_core.py) |

## Replay the example

Here is a shorter program. In Python, `(lambda g: g(0))(lambda u: u)` passes a function to another function. The argument `lambda u: u` just returns its input. This is called the identity function. The receiving function calls it on zero.

In the notation of the example, `λu.` means “take a parameter `u`” and a space between two expressions means a call. Read `(λg. g 0) (λu. u)` as “take the identity function and call it on zero”. Expect two steps. First substitute the identity for `g`, then return its input, zero. Does the type stay the same throughout?

`Lit(0)` represents zero and `BASE` is its type. A variable is a bare `Name`. `Arrow(BASE, BASE)` describes a function that takes a number and returns a number. `Lam` binds a parameter and `App` builds a call.

```pycon
>>> from nominal_sets import Abs, Name
>>> from nominal_sets.no_lf import BASE, App, Arrow, Lam, Lit, reductions, type_of
>>> g, u = Name("g"), Name("u")
>>> fn = Arrow(BASE, BASE)
>>> call = Lam(fn, Abs(g, App(g, Lit(0))))
>>> identity = Lam(BASE, Abs(u, u))
>>> calculation = App(call, identity)
>>> terms = list(reductions(calculation))
>>> terms == [calculation, App(identity, Lit(0)), Lit(0)]
True
>>> [type_of(t) == BASE for t in terms]
[True, True, True]

```

The three `True` values correspond to the original program, the remaining call and the final number. The function is evaluated before its argument. Only when both are values does the evaluator instantiate the lambda. A lambda itself is a value, so evaluation stops at its boundary. To compare this with full normalisation under lambdas, see [System F](SYSTEM_F.md).

### Carry a proof through the same steps

Why can we say that the answer is a number before running anything? We know that the input to the identity is a number. The identity returns that same input. A **derivation** records each step of that reasoning. A **hypothesis** records what we assume about a parameter while checking its body. When we supply an actual argument, its derivation can take the place of that hypothesis.

The [rules of linear-stlc.no](https://github.com/ekmett/no/blob/2a85f5034f6df69f534b0028106ecd1628b6190a/examples/linear-stlc.no#L12-L26) introduce one erased object variable and one linear typing hypothesis for each lambda. In [the application rule](https://github.com/ekmett/no/blob/2a85f5034f6df69f534b0028106ecd1628b6190a/examples/linear-stlc.no#L28-L45), `db v dv` applies the body derivation first to a value and then to its proof. In Python this operation is `db.instantiate(v).instantiate(dv)`.

```pycon
>>> from nominal_sets.no_preservation import OfLam, derive, preservation, verify
>>> hu = Name("hu", sort="proof")
>>> derive(identity) == OfLam(Abs(u, Abs(hu, hu)))
True
>>> derivation = derive(calculation)
>>> steps = list(preservation(calculation, derivation))
>>> [subject for subject, certificate in steps] == terms
True
>>> [verify(subject, certificate) == BASE for subject, certificate in steps]
[True, True, True]
>>> steps[-1]
(Lit(value=0), OfLit(value=0))

```

The identity’s evidence uses `hu` directly. The proof retains a slot for the input `u` and a second slot for the reason we can trust its type, `hu`. The program carries all uses of `u`, so the first substitution leaves the body of a verified proof unchanged. The evaluator can skip this substitution and supply `dv` directly to the second binder. This shortcut relies on verification. It would be wrong for a general pair of nested abstractions.

Each `App` in the program corresponds to an `OfApp` in the proof. A single stepping routine can therefore find the next call in either tree, always looking in the function before the argument. In this explicitly annotated fragment every term constructor determines one typing rule. `verify` reconstructs the expected derivation and compares it up to bound renaming. A different free proof name fails even if its type matches.

`preservation` checks or derives the initial proof once. Each later proof is constructed from its predecessor. At each step `verify` rebuilds the expected evidence using the same inference rules as `derive`. This checks the transport of proofs. A mistake shared by those inference rules could still go undetected. In the source, `evApp` describes a complete evaluation. The Python trace exposes the intermediate steps. No’s [preservation query](https://github.com/ekmett/no/blob/2a85f5034f6df69f534b0028106ecd1628b6190a/examples/linear-stlc.no#L52-L55) uses the two input derivations obtained by the preceding `%synth` commands. The Python evaluator follows a deterministic trace and does not emit No proof files.

## Look past the nearest binder

In the script, `#0` denotes the nearest declaration and `0` denotes the number zero. The outer and inner variables of `λg. λu. g u` have different distances even if both are printed with the same hint. This time we can represent the call itself using `App`. Here `g` takes one number and returns another.

```pycon
>>> from nominal_sets import Abs, Name, support
>>> from nominal_sets.no_lf import BASE, App, Arrow, Lam, Index, IApp, ILam
>>> from nominal_sets.no_lf import from_indices, to_indices, type_of
>>> g, u = Name("g"), Name("u")
>>> fn = Arrow(BASE, BASE)
>>> apply = Lam(fn, Abs(g, Lam(BASE, Abs(u, App(g, u)))))
>>> tree = ILam(fn, ILam(BASE, IApp(Index(1), Index(0))))
>>> to_indices(apply) == tree
True
>>> from_indices(tree) == apply
True

```

Now substitute the very same name `u` for `g`. A naive textual replacement would give `λu. u u`. The substitution must preserve the argument as a free function. In the external context `[u]`, its index starts at zero and becomes one inside the surviving lambda.

```pycon
>>> result = apply.binding.instantiate(u)
>>> z = Name("z")
>>> result == Lam(BASE, Abs(z, App(u, z)))
True
>>> support(result) == {u}
True
>>> to_indices(result, [u]) == ILam(BASE, IApp(Index(1), Index(0)))
True
>>> type_of(result, {u: fn}) == fn
True
>>> to_indices(result, [z, u]) == ILam(BASE, IApp(Index(2), Index(0)))
True

```

The translation context is a sequence of distinct names, nearest first. Unused slots are allowed. An absent name or dangling index raises `ValueError`. Decoding allocates a fresh name of the recorded sort at each binder. Encoding remembers its declaration level and restores any shadowed declaration when leaving the body. Both traversals use explicit stacks. The nominal representation is independent of the choice of external numbering.

**Can two different functions both print as `(λ. #0)`?** One takes a number and returns it. The other takes a function and returns it. Both read the nearest parameter. The script’s `display` helper shows that distance but leaves out the parameter type and the binder’s sort. Compare the bodies first, then the complete trees.

```pycon
>>> from nominal_sets import alpha_eq
>>> on_numbers = ILam(BASE, Index(0))
>>> on_functions = ILam(fn, Index(0))
>>> alpha_eq(on_numbers.body, on_functions.body)
True
>>> alpha_eq(on_numbers, on_functions)
False

```

In the lesson shell, try `display(on_numbers), display(on_functions)` to see the matching text.

Use nested `Abs` for ordered parameters. A `Nom` scope can hide several names at once, but its equality forgets declaration order and unused private names. Those distinctions matter for argument positions. The general `alpha_key` operation also accounts for binding distance internally. Its private key format is unsuitable for exchanging terms.

## Six binders, two uses of zero

The final [openResult in linear-stlc.no](https://github.com/ekmett/no/blob/2a85f5034f6df69f534b0028106ecd1628b6190a/examples/linear-stlc.no#L57-L67) is a useful test because a proof refers past a newer block. In our version the outer declarations in order are `g, y, hg, hy`. The inner lambda adds `u, hu`. Within that lambda, the reference to `hg` crosses `hu`, `u` and `hy`, so it has index 3. The nearest `hu` has index 0. When we return to the final argument, both inner slots disappear and index 0 denotes `hy`.

```pycon
>>> from nominal_sets import Abs, Name, debruijn as db
>>> from nominal_sets.no_lf import BASE, App, Arrow, Lam
>>> from nominal_sets.no_preservation import OfApp, OfLam, derive, proof_syntax
>>> g, u, hu = Name("g"), Name("u"), Name("hu", "proof")
>>> y, hg, hy = Name("y"), Name("hg", "proof"), Name("hy", "proof")
>>> inputs = {g: (Arrow(BASE, BASE), hg), y: (BASE, hy)}
>>> subject = App(Lam(BASE, Abs(u, App(g, u))), y)
>>> certificate = derive(subject, inputs)
>>> inner = OfLam(Abs(u, Abs(hu, OfApp(hg, hu))))
>>> certificate == OfApp(inner, hy)
True
>>> db.encode((hg, hu), [hu, u, hy, hg, y, g])
(Index(index=3), Index(index=0))
>>> db.encode(hy, [hy, hg, y, g])
Index(index=0)
>>> syntax = Abs(g, Abs(y, Abs(hg, Abs(hy, proof_syntax(certificate)))))
>>> db.decode(db.encode(syntax)) == syntax
True

```

`proof_syntax` exposes LF applications of the proof constructors. It omits the implicit type arguments supplied by the annotated term. Both `openInput` and `openResult` are exercised by the [derivation tests](../tests/test_no_preservation.py).

## Change the context

The generic `debruijn` module translates `Name` to `Index` and `Abs` to `Scope`. It preserves integers and other literals. It works on ordinary lists, tuples, string-keyed dictionaries and frozen records whose constructors accept both representations. A class that requires a nominal body needs a dedicated adapter, as in `no_lf.to_indices`. Functions and unordered `Nom` scopes are rejected. Outer contexts contain distinct names, **nearest first**. A nested binder may reuse a token and shadow its outer meaning.

```pycon
>>> from nominal_sets import Abs, Name, debruijn as db
>>> u, y, z = Name("u"), Name("y"), Name("z")
>>> value = Abs(u, {"local": u, "external": y, "literal": 0})
>>> raw = db.encode(value, [y])
>>> raw.body == {"local": db.Index(0), "external": db.Index(1), "literal": 0}
True
>>> db.loose(raw)
1
>>> db.weaken(raw) == db.encode(value, [z, y])
True
>>> db.strengthen(db.weaken(raw)) == raw
True

```

The local `u` occupies slot 0. The outside `y` is one slot away. Inserting `z` between them moves `y` to slot 2. This is why `weaken` changes the index of `y` while leaving `u` and the literal zero alone.

To keep a source location when an index moves, wrap the reference in a frozen record. `Index` and `Scope` reject subclasses. The generic operations visit all the wrapper's fields and leave a literal line number alone.

```pycon
>>> from dataclasses import dataclass
>>> @dataclass(frozen=True)
... class Located:
...     reference: db.Index
...     line: int
...
>>> db.weaken(Located(db.Index(0), 17)) == Located(db.Index(1), 17)
True

```

Suppose one stored fragment appears twice outside a binder and once inside. Translating the two outside occurrences needs the same work. Inside the binder, `u` now refers to the local slot and `y` has moved one slot further away.

```pycon
>>> fragment = (u, y)
>>> indices = db.encode([fragment, Abs(u, fragment), fragment], [y, u])
>>> indices[0] == indices[2] == (db.Index(1), db.Index(0))
True
>>> indices[1] == db.Scope((db.Index(0), db.Index(1)), u.sort)
True

```

The translator starts a separate table at each binder. When substituting an indexed argument the amount to shift depends only on the number of intervening slots. Uses at the same depth can therefore share a shifted copy. Treat such results as immutable. See [the shared tree exercise](DEPTH.md#when-a-small-object-represents-a-large-tree).

The Rust [loose bound](https://github.com/ekmett/no/blob/2a85f5034f6df69f534b0028106ecd1628b6190a/src/core/lf.rs#L1336-L1357) caches one plus the highest escaping index, or zero for closed syntax. Its `fixed_under(t, d)` test can skip subtrees when the bound is at most `d`. Python’s `loose` computes the same bound on resolved trees on demand. An unresolved Rust `Symbol` has a special conservative bound. The toy has no such inference holes.

The [kernel rewrite](https://github.com/ekmett/no/blob/2a85f5034f6df69f534b0028106ecd1628b6190a/src/core/lf.rs#L1555-L1643) weakens free indices, substitutes a slot under a prefix, or drops an unused assumption. Even a reference in an erased type prevents strengthening. Python raises `ValueError` on this failure, leaving `None` available as an ordinary literal. A syntactic dependency can matter even when it costs zero at runtime.

Here is substitution under **one newer declaration**. Inside the local binder, slots 0, 1, 2 and 3 refer respectively to the local variable, the intervening input, the target and an older input. The replacement is written in the older context. Its reference to the older input must cross both the intervening and the local binder.

```pycon
>>> from nominal_sets import no_core as lf, substitute
>>> before = db.Scope(tuple(db.Index(i) for i in range(4)))
>>> replacement = lf.App(lf.Const("g"), db.Index(0))
>>> after = db.subst_under(before, 1, replacement)
>>> after == db.Scope((db.Index(0), db.Index(1), lf.App(lf.Const("g"), db.Index(2)), db.Index(2)))
True
>>> nominal = db.decode(before, [u, y, z])
>>> updated = substitute(nominal, y, db.decode(replacement, [z]))
>>> db.encode(updated, [u, z]) == after
True

```

[No’s widening pass](https://github.com/ekmett/no/blob/2a85f5034f6df69f534b0028106ecd1628b6190a/src/core/widening.rs#L31-L47) uses substitution beneath newer fields. With names the same operation needs only the identity being replaced. The order matters again on export. Comparing two raw indices without their contexts can be misleading, as the kernel’s [domain comparison](https://github.com/ekmett/no/blob/2a85f5034f6df69f534b0028106ecd1628b6190a/src/core/lf.rs#L3256-L3281) illustrates.

## Why support is insufficient

Consider two bodies whose only free name is `g`, a function from numbers to numbers. Both `g(0)` and `g(g(0))` make sense as ordinary calls. A linear checker requires that `g` be used exactly once. What information does it need?

```pycon
>>> from nominal_sets import Abs, Name, free_counts, support
>>> from nominal_sets.no_lf import BASE, App, Arrow, Lit, TypingError, type_of
>>> g, fn = Name("g"), Arrow(BASE, BASE)
>>> once = App(g, Lit(0))
>>> twice = App(g, once)
>>> support(once) == support(twice) == {g}
True
>>> free_counts(once)[g], free_counts(twice)[g]
(1, 2)
>>> free_counts(Abs(g, twice))
{}
>>> type_of(once, {g: fn}) == BASE
True
>>> try:
...     type_of(twice, {g: fn})
... except TypingError:
...     print("g has already been consumed")
...
g has already been consumed

```

Count a parameter in its **body** before closing the abstraction. For an existing abstraction, use `parameter, body = binding.open()` and `free_counts(body).get(parameter, 0)`. The linear checker has to check every parameter. It visits the tree once, consuming a variable’s type at its use and rejecting leftover or repeated inputs. This avoids recounting each nested body.

## One ticket, two choices

In [ticket.lno](https://github.com/ekmett/no/blob/2a85f5034f6df69f534b0028106ecd1628b6190a/examples/ticket.lno#L12-L32) a desk offers a seat or a refund for a particular trip. The type of the ticket depends on the trip number. A passenger may exercise exactly one of the two services. The trip number is needed only to describe the types. Give it quantity 0. Give each of the desk and the ticket quantity 1, meaning the chosen service must use each once. Here is the body of the service in an open context. The script also checks the whole three-parameter abstraction.

`lf.With` describes the two choices. `lf.Pair` offers them, and `lf.Proj` selects either the first (`"fst"`) or the second (`"snd"`). We use `counter` for the desk and `pass_id` for the ticket. The name `pass_id` appears in both branches. Would counting those appearances tell us how many tickets the passenger needs?

```pycon
>>> from nominal_sets import Abs, Name, free_counts, no_core as lf
>>> trip, counter, pass_id = Name("trip"), Name("desk"), Name("ticket")
>>> nat = lf.Const("nat")
>>> fare = lf.App(lf.Const("ticket"), trip)
>>> seat, refund = (lf.App(lf.Const(kind), trip) for kind in ("seat", "refund"))
>>> services = lf.With(lf.arrow(fare, seat), lf.arrow(fare, refund))
>>> inputs = {trip: (0, nat), counter: (1, services), pass_id: (1, fare)}
>>> board = lf.App(lf.Proj("fst", counter), pass_id)
>>> cancel = lf.App(lf.Proj("snd", counter), pass_id)
>>> offer = lf.Pair(board, cancel)
>>> free_counts(offer) == {counter: 2, pass_id: 2}
True
>>> lf.check(offer, lf.With(seat, refund), inputs)
>>> lf.whnf(lf.Proj("fst", offer)) == board
True
>>> lf.whnf(lf.Proj("snd", offer)) == cancel
True

```

Two written references to the ticket are fine. Each possible choice consumes exactly one ticket. What if the second choice simply returns zero, leaving the ticket and desk unused? We will also change the expected result of that choice to a number, so the problem is specifically the use of resources.

```pycon
>>> try:
...     lf.check(lf.Pair(board, 0), lf.With(seat, nat), inputs)
... except lf.TypingError as error:
...     print(error)
...
Alternatives consume different linear inputs

```

`check` returns normally on success and raises `TypingError` on rejection. An open context lists declarations **in introduction order** so later types may mention earlier names. This is a typing context, as distinct from the nearest-first sequence used by the index translator.

[The checker](https://github.com/ekmett/no/blob/2a85f5034f6df69f534b0028106ecd1628b6190a/src/core/checking.rs#L340-L382) starts each alternative with the same resources. [Its `agree` check](https://github.com/ekmett/no/blob/2a85f5034f6df69f534b0028106ecd1628b6190a/src/core/lf.rs#L2624-L2635) requires both to leave the same **linear** inputs available. [The separate usage tape](https://github.com/ekmett/no/blob/2a85f5034f6df69f534b0028106ecd1628b6190a/src/core/usage.rs#L69-L139) reuses identical nodes and combines demands across alternatives. With unsolved holes it can treat a missing use as provisional. The Python checker compares the linear inputs left over from each choice. It checks each possible path separately. The [argument rules](https://github.com/ekmett/no/blob/2a85f5034f6df69f534b0028106ecd1628b6190a/src/core/lf.rs#L2624-L2725) distinguish three quantities.

| Grade | Behaviour in a live term |
|---|---|
| `0` | An erased variable may occur in a type or erased argument. It cannot be used as live data. |
| `1` | Checking a linear argument can consume the caller’s remaining linear inputs. Each linear parameter must be used exactly once on every path. |
| `"many"` | An unrestricted argument must work without the caller’s linear resources. It may introduce linear parameters of its own. |

Suppose both buttons on the desk offer the very same service. In Python you can build `lf.Pair(board, board)` and check it against `lf.With(seat, seat)`. Both branches start with the same inputs, ask the same question and necessarily leave the same inputs unused. The checker only needs to do that work once. Try changing just the second type to `refund`. Now the second branch needs its own check, which fails because boarding cannot provide a refund. This shortcut applies when both branches refer to the same Python object and their checking goals also share one object, or when both goals are being inferred.

### Dependent application and reduction

A Π type describes a function whose output type may depend on its input. The input’s type, called the domain, lies outside the scope of that parameter. Giving the next function a trip number substitutes that number in the ticket type. A ticket for 17 cannot justify a claim for 18.

```pycon
>>> issue = Name("issue")
>>> family = lf.Pi(0, nat, Abs(trip, fare))
>>> lf.check(lf.App(issue, 17), lf.App(lf.Const("ticket"), 17), {issue: (1, family)})
>>> try:
...     lf.check(lf.App(issue, 17), lf.App(lf.Const("ticket"), 18), {issue: (1, family)})
... except lf.TypingError:
...     print("wrong trip")
...
wrong trip

```

No’s [normaliser](https://github.com/ekmett/no/blob/2a85f5034f6df69f534b0028106ecd1628b6190a/src/core/nbe.rs#L222-L249) evaluates syntax in environments. An unbound local in the base context becomes a [rigid level](https://github.com/ekmett/no/blob/2a85f5034f6df69f534b0028106ecd1628b6190a/src/core/nbe.rs#L138-L162). Comparing two binder bodies introduces [one shared level](https://github.com/ekmett/no/blob/2a85f5034f6df69f534b0028106ecd1628b6190a/src/core/nbe.rs#L554-L568). [Quotation](https://github.com/ekmett/no/blob/2a85f5034f6df69f534b0028106ecd1628b6190a/src/core/nbe.rs#L640-L663) computes the index as `depth - 1 - level`.

In `lf.normalise`, a delayed argument carries its lexical environment. Reading back under a binder introduces a fresh nominal identity. This lets a free argument survive a later binder with the same name. The checker uses this reduction when simple alpha comparison of types fails, for example when substitution creates a redex inside a type index.

```pycon
>>> u, y, z = Name("u"), Name("y"), Name("z")
>>> delayed = Abs(u, lf.App(Abs(y, y), u))
>>> lf.whnf(delayed) == delayed
True
>>> lf.normalise(delayed) == Abs(z, z)
True
>>> lf.normalise(lf.App(Abs(u, Abs(y, u)), y)) == Abs(z, y)
True

```

Both reducers have a finite step budget because unchecked terms can loop. For `lf.check`, the default limit is 1,000 contractions per head reduction or normalisation during conversion. An exhausted budget raises `RuntimeError` and leaves the typing question open. You can retry with `lf.check(term, goal, max_steps=5000)`. An actual type mismatch raises `TypingError`.

Sharing a piece of syntax saves work without changing the step budget. For example, set `step = lf.App(Abs(u, u), 17)`. Fully normalising `lf.Pair(step, step)` needs a budget of two, one contraction on each side. The normaliser can reuse the first answer and charge the same cost for the second occurrence. This works only within one lexical environment. The same variable under two different binders can refer to different arguments.

A free function `g` cannot reduce, but its argument can. Compare the two reducers on this open term.

```pycon
>>> g = Name("g")
>>> step = lf.App(Abs(u, u), 17)
>>> call = lf.App(g, step)
>>> lf.whnf(call, max_steps=0) == call
True
>>> lf.normalise(call, max_steps=1) == lf.App(g, 17)
True

```

The normaliser keeps an existing call, projection or pair when its children are unchanged. Here it rebuilds the call because its argument became `17`.

What if every call needs rebuilding? This wrapper puts one `g` around its input. The argument of the inner call is the outer `u`. It keeps that meaning even though the wrapper names its own parameter `u` too.

```pycon
>>> wrap = Abs(u, lf.App(g, u))
>>> twice = lf.App(wrap, lf.App(wrap, u))
>>> twice_at_17 = lf.App(Abs(u, twice), 17)
>>> lf.normalise(twice_at_17, max_steps=3) == lf.App(g, lf.App(g, 17))
True

```

There are three reductions, one for the outer function and one for each wrapper. The normaliser can set aside each `g` while it works on the argument. It keeps the caller’s scope so it can still find `17`. The [benchmark](../benchmarks/audit.py) measures peak memory with 400 wrappers, and the [regression test](../tests/test_no_core.py) checks the result and step limit with 1,200.

The checker validates declaration syntax and scope before using an expected type. Every field of a `With` and each domain and codomain of a `Pi` needs a type. You cannot use `None` as a hole. Use `db.decode` first if you have an indexed tree. The checker assumes the given type families are well kinded. It checks a lambda against an expected product and infers application heads from the context. It does not infer a type for a naked lambda in function position.

## Abstract a pattern without leaking a local

The [elaborator](https://github.com/ekmett/no/blob/2a85f5034f6df69f534b0028106ecd1628b6190a/src/core/elab.rs#L1329-L1379) can solve a pattern of the form `?F u y = rhs` when the arguments are distinct rigid locals introduced after the unknown. [Rebasing](https://github.com/ekmett/no/blob/2a85f5034f6df69f534b0028106ecd1628b6190a/src/core/elab.rs#L1089-L1118) preserves the older context and rejects an escaping younger variable. In the rigid, single-equation case a nominal solution is ordered abstraction over the allowed parameters.

```pycon
>>> from nominal_sets import CaptureError, Name, no_core as lf, support
>>> u, y = Name("u"), Name("y")
>>> older = Name("older")
>>> rhs = lf.App(lf.App(older, y), u)
>>> solution = lf.abstract_pattern(rhs, [u, y], ambient=[older])
>>> support(solution) == {older}
True
>>> lf.whnf(lf.App(lf.App(solution, 17), 18)) == lf.App(lf.App(older, 18), 17)
True
>>> try:
...     lf.abstract_pattern(rhs, [u], ambient=[older])
... except CaptureError:
...     print("y would escape")
...
y would escape

```

The caller identifies the unknown’s original context and supplies the parameters in application order. A `CaptureError` identifies the missing name. Here `y` is newer than the unknown, so pass it as an argument if the intended equation permits that. A malformed right side, such as a cyclic list, keeps its own error. Changing the scope cannot repair the data.

This operation is separate from `nominal_sets.unify`, which seeks a permutation. The toy omits flexible right sides, occurs checks between holes, pruning, deferral and backtracking.

## Where the syntax occurs

**Does counting start at zero or one?** In [§4 of the original paper](https://automath.win.tue.nl/archive/pdf/aut029.pdf#page=3), N. G. de Bruijn counts the binder you reach. The nearest binder has reference depth **1**. [No’s kernel](https://github.com/ekmett/no/blob/2a85f5034f6df69f534b0028106ecd1628b6190a/src/core/lf.rs#L3212-L3235) counts only the declarations you skip. The same binder has index **0**. For instance, the outer variable in `λu.λy.u` has reference depth 2 in [de Bruijn’s 1972 notation](https://doi.org/10.1016/1385-7258(72)90034-0) and index 1 here.

The [Rust source map](#where-the-syntax-occurs) refers to [No at commit `2a85f5034f6df69f534b0028106ecd1628b6190a`](https://github.com/ekmett/no/tree/2a85f5034f6df69f534b0028106ecd1628b6190a). If you have that source snapshot locally, use the part of a GitHub link following the commit. For example, `src/core/lf.rs#L3212-L3235` means lines 3212–3235 of `src/core/lf.rs`, counting the first line as 1. Look for `Var(i)` and the subsequent `i + 1` adjustment. Line numbers may change in other revisions.

The [Rust kernel](https://github.com/ekmett/no/blob/2a85f5034f6df69f534b0028106ecd1628b6190a/src/core/lf.rs#L714-L751) stores an arena of [syntax nodes](https://github.com/ekmett/no/blob/2a85f5034f6df69f534b0028106ecd1628b6190a/src/core/lf.rs#L135-L178). Its child addresses are distinct from its variable references. The integer in `Var(i)` counts intervening binders. The integer stored with a lambda identifies [its presentation metadata](https://github.com/ekmett/no/blob/2a85f5034f6df69f534b0028106ecd1628b6190a/src/core/lf.rs#L65-L80). [Relocating the arena](https://github.com/ekmett/no/blob/2a85f5034f6df69f534b0028106ecd1628b6190a/src/core/relocate.rs#L73-L117) changes the name address and leaves a local index alone. In Python, a `Name` combines a fresh identity with an optional display hint. A global `Const` in this study uses a unique, fixed string.

| Rust source | Binding rule | Nominal consequence |
|---|---|---|
| [Parser lookup](https://github.com/ekmett/no/blob/2a85f5034f6df69f534b0028106ecd1628b6190a/src/core/lf_parse.rs#L1098-L1126) and [aliases](https://github.com/ekmett/no/blob/2a85f5034f6df69f534b0028106ecd1628b6190a/src/core/equations.rs#L157-L168) | Search local declarations from the newest end. A local alias adds no slot. A newer binder can shadow it. | Source resolution would assign an identity at declaration time. The toy starts with resolved syntax. |
| [Grouped domains](https://github.com/ekmett/no/blob/2a85f5034f6df69f534b0028106ecd1628b6190a/src/core/expression.rs#L285-L331) and [arrows](https://github.com/ekmett/no/blob/2a85f5034f6df69f534b0028106ecd1628b6190a/src/core/expression.rs#L467-L484) | Sibling domains are parsed once and weakened at successive positions. Even an anonymous arrow adds a slot. | Reuse the original domain. Wrap every codomain in one `Abs`, even when the parameter is unused. |
| [Node children](https://github.com/ekmett/no/blob/2a85f5034f6df69f534b0028106ecd1628b6190a/src/core/lf.rs#L161-L178) and [binder forms](https://github.com/ekmett/no/blob/2a85f5034f6df69f534b0028106ecd1628b6190a/src/core/lf.rs#L113-L121) | Only a lambda body and a Π codomain add one level. Products have a quantity and visibility. | A lambda is an `Abs`. Use `Pi(grade, domain, Abs(u, result))`. The domain stays outside. Source visibility is omitted. |
| [Kernel lookup](https://github.com/ekmett/no/blob/2a85f5034f6df69f534b0028106ecd1628b6190a/src/core/lf.rs#L3212-L3235) | At depth `d`, index `i` reaches level `d - 1 - i`. The declared type moves across `i + 1` slots. | Look up the local by identity. Existing dependencies keep their names in a larger context. |
| [Application checking](https://github.com/ekmett/no/blob/2a85f5034f6df69f534b0028106ecd1628b6190a/src/core/checking.rs#L157-L163) | Substitute the argument into the dependent result type. | Instantiate the codomain, then compare types up to bound renaming and reduction. |

The raw LF stack counts **all** roles. The separate [event representation](https://github.com/ekmett/no/blob/2a85f5034f6df69f534b0028106ecd1628b6190a/src/core/events.rs#L95-L126) also has dense, role-specific indices in types. An intervening object parameter changes the raw distance but may leave such a dense index unchanged. The generic codec here implements the raw convention. Sort annotations preserve distinctions between names without creating parallel stacks.

## What transfers and what remains language specific

Ordered binding, renaming, opening, free dependencies and capture-avoiding substitution transfer directly. Keep the program nominal while editing it and convert only when an indexed consumer needs it. A kernel built around shared arena nodes may still benefit from numerical indices, cached scope bounds, cheap relocation and shared evaluation. This study makes no performance comparison with Rust.

The Python code implements selected rules on resolved syntax. It omits the surface parser, visibility and implicit argument inference, universe formation, global unfolding, general eta conversion, proof search, resource accounting for shared graphs and No’s certificate formats. The source study is based on reading the pinned Rust code and reconstructing examples and tests. It does not claim execution of the Rust kernel or agreement on arbitrary No programs.

## Check the correspondence

Read the property tests for [index conversion](../src/nominal_sets/properties/debruijn.py), [evaluation and proofs](../src/nominal_sets/properties/no_lf.py) and [the type checker](../src/nominal_sets/properties/no_core.py).

From the installed source project run `python -m unittest tests.test_debruijn tests.test_no_core tests.test_no_lf tests.test_no_preservation`. The [program tests](../tests/test_no_lf.py) exercise scope, typing and evaluation. The [kernel regressions](../tests/test_no_core.py) include the [2,048-arrow telescope](https://github.com/ekmett/no/blob/2a85f5034f6df69f534b0028106ecd1628b6190a/src/core/lf_parse.rs#L3643-L3669) and [substitution in both application children](https://github.com/ekmett/no/blob/2a85f5034f6df69f534b0028106ecd1628b6190a/src/core/lf.rs#L4187-L4219). The former checks every domain’s index and the final result index 2,050.

With the [test extra](PROPERTIES.md) installed, the following groups run directly from the wheel.

```sh
python -m nominal_sets.properties debruijn -v
python -m nominal_sets.properties no_lf -v
python -m nominal_sets.properties no_core -v
```

The [property guide](PROPERTIES.md#what-is-covered) lists the checks in each group. They compare nominal substitution with index shifting, transported evidence with reconstructed proofs and the resources spent in alternative branches.

---

[Guide index](README.md) · [All short exercises](../examples/README.md#choose-a-script) · [Project home](../README.md)
