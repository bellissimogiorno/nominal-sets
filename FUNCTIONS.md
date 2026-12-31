# Binding names in Python functions

Suppose `pair(arg)` returns `(x, arg)`. The function remembers `x` from its definition. When the caller passes that same `x`, both entries look identical. **Can you change just the one the function remembers?**

[Guided experiment](examples/README.md#functions) · [Script](examples/functions.py) · [Implementation](src/nominal_sets/functions.py) · [Property tests](src/nominal_sets/properties/functions.py) · [Sources](#correspondence-with-haskell-nom)

Run `python -m examples functions` beside `pyproject.toml`. Look for `('y', 'x')`. Those are the display hints of the two names. The caller’s argument stayed the same.

With [the library installed](examples/README.md#install-for-your-own-programs), start a fresh Python session at any major section. Run its blocks in order. Each section creates its own names. At a Python prompt, `lambda arg: (x, arg)` looks up the current `x` on every call. The [ticket example](#can-a-function-itself-fill-a-slot) shows how to keep that value local.

## Start with an ordinary lambda

Bind the remembered name with `Abs`. Its `open()` method gives you a fresh name and a function that uses it.

```pycon
>>> from nominal_sets import Abs, Name, Permutation, swap
>>> x, y, z = Name("x"), Name("y"), Name("z")
>>> pair = lambda arg: (x, arg)
>>> fresh, opened = Abs(x, pair).open()
>>> opened(x) == (fresh, x)
True
>>> pair(x) == (x, x)
True

```

`opened` uses the fresh name in the first slot. The original `pair` still uses `x`. A function can also sit inside a list or dictionary. Try swapping `x` and `y` throughout a dictionary before making the call.

```pycon
>>> moved = swap({"pair": pair}, x, y)
>>> moved["pair"](x) == (y, x)
True

```

### Which kind of function do I need?

| Goal | What to pass |
|---|---|
| Swap, permute or open at a freshly allocated name | An ordinary function, lambda, bound method or partial application |
| Fill a slot with a function, then supply a number | [`template.instantiate(fn).instantiate(42)`](#can-a-function-itself-fill-a-slot) for a two-parameter template |
| Check freshness or open at a chosen name | `supported(fn, x, y)` listing the names on which the function depends |
| Declare that renaming commutes with the function | `equivariant(fn)`, or `equivariant(fn, sort="term")` for one sort |
| Replace a captured name with arbitrary data | `closure(code, *captures)` with the environment supplied as arguments |
| Substitute into a function that reads variables from a lookup context | `substitute_context` or `substitute_term` from `nominal_sets.functions` |

The next sections explain how to [choose a replacement name](#declare-support-for-an-existing-closure) and how to [substitute a number such as 42](#instantiate-with-a-number-or-a-tree).

### Why does the caller’s argument stay the same?

Renaming just the result of `pair(x)` would change both entries to `y`. Instead, the wrapper undoes the renaming on the argument, calls the original function and then renames its result. A permutation $p$ acts on a function by **conjugation**,

$$
(p\cdot f)(v) = p\cdot f(p^{-1}\cdot v).
$$

For a derivation of this formula, see [Murdoch J. Gabbay, *Foundations of nominal techniques*](https://doi.org/10.2178/bsl/1305810911), [Theorem 2.33](https://gabbay.org.uk/papers/fountl.pdf#page=15). The inverse on the way in cancels the forward action on the way out for a value passed straight through. A three-cycle makes the distinction visible. Swapping twice would conceal a mistake about which direction to use.

```pycon
>>> cycle = Permutation.from_partial({x: y, y: z})
>>> check = lambda arg: (x, arg == x, arg)
>>> cycle.apply(check)(y) == (y, True, y)
True
>>> higher = lambda callback: lambda arg: callback(x, arg)
>>> cycle.apply(higher)(lambda a, b: (a, b))(z) == (y, z)
True

```

The wrapper defers evaluation until the call. It handles positional arguments, keyword values, callbacks, callable results and nested nominal data. Python keyword strings stay fixed. Applying another permutation composes the two actions. The original function, its defaults, globals and closure cells are left untouched.

Use ordinary synchronous functions whose arguments and results admit renaming. Equality and identity tests on names are appropriate. Depending on a hint, allocation order, a mutable global or the identity of a copied container can invalidate nominal reasoning. The wrapper leaves Python exceptions and side effects alone. It does not rename data in a traceback, captured mutable state, a generator stream or a coroutine.

Converting an abstraction to a private pair and back also works for an ordinary function. Open the result to compare calls. Comparing opaque functions by behaviour would require knowing their answers on all possible inputs.

```pycon
>>> from nominal_sets import abs_to_nom, nom_to_abs
>>> again = nom_to_abs(abs_to_nom(Abs(x, pair)))
>>> parameter, call = again.open()
>>> call(x) == (parameter, x)
True

```

The conversion puts the parameter and function in one private scope. Recovering the parameter keeps it bound, so the library can do this without inspecting the lambda. If the scope also contains a second private name, the library must establish that dropping that name is safe. Without enough information about the function this raises `TypeError`. A known dependency on the second name raises `CaptureError`.

## Declare support for an existing closure

Can we change a function that recognises one particular name so that it recognises a different one? Tell `supported` which name the function remembers.

```pycon
>>> from nominal_sets import Abs, Name, Nom, equivariant, support, supported, swap
>>> x, y = Name("x"), Name("y")
>>> def recogniser(special):
...     return supported(lambda arg: arg == special, special)
...
>>> recognise_x = recogniser(x)
>>> support(recognise_x) == {x}
True
>>> bound = Abs(x, recognise_x)
>>> support(bound) == set()
True
>>> recognise_y = bound.open_at(y)
>>> recognise_y(y), recognise_y(x)
(True, False)
>>> support(recognise_y) == {y}
True

```

A **support** is a set of names such that every permutation fixing those names leaves the function's behaviour unchanged. Give `supported` any sound finite support. Redundant names are safe but can cause extra work and conservative capture checks. Missing names can give incorrect results. The library reports the set you supplied. It never calls your function to guess its support. If you rename a supported function, the first call prepares the renaming for reuse. Each call still runs your code, including repeated calls with the same argument.

An equivariant function has empty support. Use the decorator for a function that respects all sorts. A promise about only one sort gives empty support for that sort and leaves the other sorts subject to the usual action.

```pycon
>>> @equivariant
... def same(a, b):
...     return a == b
...
>>> support(same) == set() and same(x, x) and not same(x, y)
True
>>> term = Name("t", sort="term")
>>> fixed_on_terms = equivariant(lambda arg: (x, arg), sort="term")
>>> support(fixed_on_terms, sort="term") == set()
True
>>> swap(fixed_on_terms, x, y)(term) == (y, term)
True
>>> kind = Name("K", sort="type")
>>> fixed_on_both = equivariant(fixed_on_terms, sort="type")
>>> Nom((term, kind), fixed_on_both).release()(y) == (x, y)
True

```

The last declaration adds a second sort. Neither private name can affect the result, so `release()` can remove this scope. The function still remembers `x` in the default sort.

`support(lambda arg: arg == x)` raises `TypeError`. Python code may depend on names via helper functions, globals, defaults or state outside its closure cells. There is no general procedure to recover the least support. A sort-specific promise also leaves support for other sorts unknown. In particular, it cannot justify comparing whole functions. See the [infinite-domain query](LOGIC.md) for an example where a sound declaration makes a finite algorithm possible.

## What does a binder protect?

The tuple `(x, Abs(x, pair))` contains a name and a function that remembers that name. The outer substitution reaches the first item. The inner `Abs` takes over the meaning of `x` inside `pair`. This is called **shadowing**. Supplying `[x]` forces the two meanings of `x` apart.

```pycon
>>> from nominal_sets import Abs, Name
>>> x, y, z = Name("x"), Name("y"), Name("z")
>>> pair = lambda arg: (x, arg)
>>> body = (x, Abs(x, pair))
>>> public, inner = Abs(x, body).instantiate([x])
>>> local, call = inner.open()
>>> public == [x] and local != x
True
>>> call(x) == (local, x)
True
>>> pair(x) == (x, x)
True

```

There are three roles here. The `x` in the inserted list is free. The lambda's capture follows the inner binder to `local`. The caller supplies the last `x` after substitution, so it stays unchanged.

For simultaneous substitution, **every target** must be accounted for. A binder may shadow one target while an equivariance declaration rules out a dependency on another. Here `fixed_on_terms` captures `x`, and `term` has the sort covered by the declaration.

```pycon
>>> from nominal_sets import equivariant, substitute_many
>>> term = Name("t", sort="term")
>>> fixed_on_terms = equivariant(pair, sort="term")
>>> scope = Abs(x, (term, fixed_on_terms))
>>> changed = substitute_many(scope, {term: x, x: y})
>>> local, (inserted, call) = changed.open()
>>> inserted == x and call(y) == (local, y)
True

```

The `x` inserted for `term` stays free because substitution is simultaneous. Adding `z: 42` would raise `TypeError`. No binder shadows `z`, and its sort is outside the declaration. Use an explicit environment to allow arbitrary replacements.

With the test extra, run `python -m nominal_sets.properties functions.ClosureScopes -v` for [generated variations](PROPERTIES.md#testing-a-python-closure) of these examples.

## Can a function itself fill a slot?

Yes. A ticket form has two slots. One takes a callback, a function you supply now to call later. The other takes the ticket number. The callback `pair` already remembers `x`. Put it under another binder that happens to use that same name. Only the reference written in the template should follow the inner binder.

Make the callback inside `remember` so it keeps the original `x` even if you later change what `x` means at the prompt.

```pycon
>>> from nominal_sets import Abs, Name, Nom, equivariant
>>> x, y = Name("x"), Name("y")
>>> def remember(saved):
...     return lambda arg: (saved, arg)
...
>>> pair = remember(x)
>>> slot = Name("callback")
>>> template = Abs(slot, Abs(x, (x, slot)))
>>> filled = template.instantiate(pair)
>>> local_name, (saved, callback) = filled.open()
>>> saved == local_name and saved != x
True
>>> callback(local_name) == (x, local_name)
True

```

You can now issue ticket 42. Predict what the callback will put first when you give it the number as its argument.

```pycon
>>> number, handler = filled.instantiate(42)
>>> number
42
>>> handler(number) == (x, 42)
True
>>> handler("hello") == (x, "hello")
True

```

The first call to `instantiate` gave the ticket parameter a fresh identity before inserting the callback. The library remembers that the new parameter cannot be one of the callback’s existing dependencies. The second call can therefore leave the callback alone. The function runs only when you call it.

This information belongs to this particular occurrence. The outer `x` that `pair` remembers is still protected. The same rule works for callbacks in records and for unused private names.

```pycon
>>> from nominal_sets import fresh_for
>>> fresh_for(local_name, callback)
True
>>> pending = Abs(slot, Nom((x,), {"send": slot})).instantiate(pair)
>>> pending.release()["send"](y) == (x, y)
True
>>> pending_with_id = Abs(slot, Nom((x,), (x, slot))).instantiate(pair)
>>> pending_with_id.is_trivial()
False

```

In the last form the tuple still contains the private ID. Calling `release()` would expose it and raises `CaptureError`. If the library cannot tell whether a private name is used, as in `Nom((x,), pair).release()`, it raises `TypeError`. A function returned by a callback can depend on its caller’s inputs, so it acquires no automatic promise about them.

What if **the same callback** appears in the form and also arrives as an argument? We can promise that the function ignores names of sort `"slot"` while still remembering `x`. Predict which copy will follow the form’s local parameter.

```pycon
>>> field = Name("send", sort="slot")
>>> read = equivariant(pair, sort="slot")
>>> form = Abs(field, Abs(x, (read, field)))
>>> local, (existing, incoming) = form.instantiate(read).open()
>>> existing("letter") == (local, "letter")
True
>>> incoming("letter") == (x, "letter")
True

```

The existing callback was already inside the binder. The incoming copy keeps the outside `x`. When several callbacks move together, the library can share the work of renaming them even across successive openings. Each callback retains its own code and captures.

Use `fresh_for` to ask about one particular name. Operations that need all dependencies, including `support` and `apart`, may still raise `TypeError`. For a complete declaration, supply `supported(pair, x)`. A wrapper can change Python object identity. When a callable object is treated as opaque code, the renamed result supports calls but may lack the original object’s other attributes and methods. Test what the callback returns.

Try putting the callback first in the resulting tuple. The ticket number still reaches the callback only when you call it.

```pycon
>>> form = Abs(slot, Abs(x, (slot, x)))
>>> send, ticket_id = form.instantiate(pair).instantiate(17)
>>> send(ticket_id) == (x, 17)
True

```

Run `python -m nominal_sets.properties functions.FunctionArguments -v` with the test extra for [generated variations](PROPERTIES.md#testing-a-python-closure).

Now reverse the question. How can we change what a function remembers?

## Instantiate with a number or a tree

Suppose you have `pair = lambda arg: (x, arg)` and want to replace the remembered `x` with 42. Simply writing `closure(pair)` promises that the code has **no** hidden dependencies. It cannot discover the captured `x`. Writing `closure(pair, x)("hello")` would call `pair(x, "hello")`, giving a one-argument function two arguments. Give the code an extra leading parameter for each remembered value. The caller still supplies just `"hello"`.

```pycon
>>> from nominal_sets import Abs, Name, closure, support, supported, swap
>>> x, y, z = Name("x"), Name("y"), Name("z")
>>> pair = lambda arg: (x, arg)
>>> make_pair = lambda captured, arg: (captured, arg)
>>> explicit = closure(make_pair, x)
>>> binder = Abs(x, explicit)
>>> binder.instantiate(42)("hello")
(42, 'hello')
>>> binder.instantiate({"pair": [y, y]})(x) == ({"pair": [y, y]}, x)
True
>>> binder == Abs(y, closure(make_pair, y))
True

```

`closure(code, x)(arg)` calls `code(x, arg)`. Keep the captured data immutable. Every call receives the same captured object, so mutating the dictionary in the example would affect later calls. See [copying individual slots](CORE.md#names-in-python-data).

Renaming needs an inverse. Sending a name to 42 or merging two names has no such inverse. Explicit captures let the library substitute into the data directly. The code must commute with renaming when given all its arguments, including the captures. Captures may include other binding structures. The same rules apply to a frozen dataclass with a `__call__` method when all dependencies are in its fields and the method respects renaming. Wrap a callable object with `supported` if it has hidden dependencies.

`Abs(x, pair).instantiate(42)` raises `TypeError`. There is no general meaning for that operation on opaque Python code. `Abs(x, supported(pair, x)).instantiate(y)` is possible when the new name respects sorts and keeps the declared dependencies distinct. A checked `open_at` also rejects capture.

You can supply captures in stages. The first argument remains visible when you add the second. The third argument belongs to the caller, even if the caller reuses a captured name.

```pycon
>>> triple = lambda a, b, arg: (a, b, arg)
>>> partial = closure(closure(triple, x), y)
>>> support(partial) == {x, y}
True
>>> Abs(x, partial).instantiate(42)(x) == (42, y, x)
True
>>> swap(partial, x, z)(x) == (z, y, x)
True

```

A wrapped `supported` function keeps its declared names and their restrictions on renaming. A callable frozen dataclass keeps its fields. The grouping of partial applications is part of the structure, so two stages and one stage can behave alike yet have different structural keys.

Structural equality compares ordinary code by identity and the explicit environment by its nominal structure. Reuse the same callable when you intend the code to be identical. For `supported`, the original ordered declaration also identifies the code's input coordinates. Two separately written lambdas may compute the same mathematical function while representing distinct code. No extensional equality test runs. An `OrbitMap` provides a comparable finite table of rules and accepts either `table[key]` or `table(key)`.

Copying an explicit closure with `copy.deepcopy` preserves its code identity, including when the code is a `functools.partial`. Mutable values supplied as explicit captures are copied. For instance, copying a closure with a captured list gives it a separate list while preserving lookups in an `OrbitMap`.

Keep conjugated and support-declared functions in the current process. They reject pickling because reloading a top-level function by reference can leave its globals pointing to the old names while the declared support acquires new ones. For serialisation, use `closure` with an importable, equivariant top-level function and pickleable captures. Store related names and captures together.

## Can I discard a scope if a callback is opaque?

A single visible occurrence of a private name is enough to answer “no”. Here the pair contains `a` in plain sight. The callback might also use `b`.

```pycon
>>> from nominal_sets import Name, Nom, filter_apart
>>> a, b = Name("a"), Name("b")
>>> item = (lambda: b, a)
>>> Nom((a, b), item).is_trivial()
False
>>> filter_apart((a, b), [item, 42])
[42]

```

Now suppose you want to give each list item just the names it needs. The library has to decide separately whether to keep `a` and whether to keep `b`. With no information about the callback, `Nom((a, b), [item]).distribute()` raises `TypeError`. Declare the dependency so both decisions are possible.

```pycon
>>> from nominal_sets import supported
>>> cells = Nom((a, b), [(supported(lambda: b, b), a)]).distribute()
>>> (first, second), (read, visible) = cells[0].open()
>>> visible is first and read() is second
True

```

## Share a parameter, or keep it private

`Abs.apply` aligns the two bound parameters at one fresh name. The caller's free `x` survives even though `x` was the function's binder.

```pycon
>>> from nominal_sets import Abs, Name, Nom, abs_func_out
>>> x, y, z = Name("x"), Name("y"), Name("z")
>>> pair = lambda arg: (x, arg)
>>> operation = Abs(x, pair)
>>> result = operation.apply(Abs(y, [y, x]))
>>> result == Abs(z, (z, [z, x]))
True
>>> def duplicate(scope):
...     return scope.map(lambda value: (value, value))
...
>>> argument = Abs(y, [y, x])
>>> abs_func_out(duplicate).apply(argument) == duplicate(argument)
True
>>> private = Nom((x,), pair)
>>> private.call(x) == Nom((z,), (z, x))
True

```

`abs_func_out` takes a transformation from abstractions to abstractions and brings the common parameter outside. It requires a transformation that respects freshening and returns an abstraction of the same sort with a checkable body. `Nom.call` instead takes ordinary arguments and returns a scoped result. Each call opens independently. Use `private.map(lambda f: (f(x), f(y)))` to keep both results in the same opening.

When the argument has its own private names, use `Nom.apply`. The two scopes open independently, even when built with the very same Python token. Compare the shared parameter in the first line with the two independent names in the last.

```pycon
>>> operation.apply(Abs(x, x)) == Abs(z, (z, z))
True
>>> (left, right), result = private.apply(Nom((x,), x)).open()
>>> left != right and result == (left, right)
True

```

## Substitution for semantic functions

In a lookup model a context turns names into values. A term turns a context into a value. Substituting $x+1$ for $x$ in $x+y$ should read the old $x$ once in the replacement. Reading it in the updated context would cause an infinite regress.

```pycon
>>> from nominal_sets import Name
>>> from nominal_sets.functions import substitute_context, substitute_term
>>> x, y = Name("x"), Name("y")
>>> lookup = {x: 10, y: 5}.__getitem__
>>> term = lambda ctx: ctx(x) + ctx(y)
>>> increment = lambda ctx: ctx(x) + 1
>>> updated = substitute_context(lookup, x, increment)
>>> updated(x), updated(y), lookup(x)
(11, 5, 10)
>>> changed = substitute_term(term, x, increment)
>>> changed(lookup), term(updated), term(lookup)
(16, 16, 15)

```

Both substitutions are lazy. Each lookup of the selected name evaluates the replacement against the original context. The term operation precomposes a term with that context update. This operation is separate from structural substitution in the [System F example](SYSTEM_F.md).

## Long chains of functions

Calling a series of `supported`, `equivariant` and `closure` wrappers uses a loop. Lookup and term updates participate in the same loop, even when interleaved with declarations. The following function reads `y`, so it can skip every update to `x`. No skipped replacement should run.

```pycon
>>> from nominal_sets import Name, supported
>>> from nominal_sets.functions import substitute_term
>>> x, y = Name("x"), Name("y")
>>> lookup = {x: 10, y: 5}.__getitem__
>>> def unused(context):
...     raise AssertionError("the term never reads x")
...
>>> read_y = lambda ctx: ctx(y)
>>> for _ in range(1500):
...     read_y = supported(substitute_term(read_y, x, unused), x, y)
...
>>> read_y(lookup)
5

```

A callback can still use Python's call stack. For example, repeating the update `x := old(x) + 1` makes each replacement wait for another call to the previous context. For a long series of increments, accumulate the total first and supply one update. The same distinction applies to recursion written inside a predicate or a rewrite rule.

Run `python -m nominal_sets.properties functions.DeepFunctions -v` with the test extra to exercise wrapper chains, nested lambda captures and lazy lookups.

## Correspondence with Haskell nom

The [Python function wrappers](src/nominal_sets/functions.py) implement the action on functions in [Gabbay’s *Foundations of nominal techniques*](https://doi.org/10.2178/bsl/1305810911), Theorem 2.33. Compare the instances in [the original Haskell repository](https://github.com/bellissimogiorno/nominal) with each operation below. For the versioned files and alternative links, see [reading the Haskell sources](COMPARISON.md#reading-the-haskell-sources).

| Original source in nom 0.1.0.2 | Python treatment |
|---|---|
| [Name.hs](https://github.com/bellissimogiorno/nominal/blob/master/src/Language/Nominal/Name.hs), `Swappable (a -> b)` | Conjugation, extended to permutations and Python calling conventions. |
| [NameSet.hs](https://github.com/bellissimogiorno/nominal/blob/master/src/Language/Nominal/NameSet.hs), `KSupport` and `KRestrict` | Support is unavailable in general. Fresh binding and opening work without it. |
| [Equivar.hs](https://github.com/bellissimogiorno/nominal/blob/master/src/Language/Nominal/Equivar.hs), `KEvFun` and `KEvFinMap` | Trusted equivariance for a selected sort, and finite tables of orbit representatives. The Python table can also transport name-bearing results. |
| [Abs.hs](https://github.com/bellissimogiorno/nominal/blob/master/src/Language/Nominal/Abs.hs), applicative application and `absFuncOut` | `Abs.apply` and `abs_func_out`. Python has no left or right binder label to choose. |
| [Nom.hs](https://github.com/bellissimogiorno/nominal/blob/master/src/Language/Nominal/Nom.hs), `transposeNomF` | `Nom.call` specialises moving a private scope through a function to obtain a scoped result. |
| [SMonad.hs](https://github.com/bellissimogiorno/nominal/blob/master/src/Language/Nominal/SMonad.hs), applicative application via the monad | `Nom.apply` combines independently opened scopes. |
| [Sub.hs](https://github.com/bellissimogiorno/nominal/blob/master/src/Language/Nominal/Sub.hs), the two experimental function instances | `substitute_context` and `substitute_term`. The Haskell types identify the intended role of a function. Python uses separate operations to make that choice explicit. |

The finite-support declaration and explicit environment constructors are Python extensions. Gabbay’s [*Semantics out of context*](https://doi.org/10.1145/2700819) gives the model behind the last row. [Definition 8.2.1](https://gabbay.org.uk/papers/semooc.pdf#page=44) assumes a total lookup and a term whose value depends on only finitely many names. Its [substitution equation](https://gabbay.org.uk/papers/semooc.pdf#page=45) evaluates the replacement in the old context before supplying the updated context to the term. Python implements that equation lazily. It does not check the assumptions. In the [worked example](#substitution-for-semantic-functions), the dictionary only needs entries for the two names the term reads.

Run `python -m nominal_sets.properties functions -v` with the test extra to exercise the function laws.
