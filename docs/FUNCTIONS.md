# Binding names in Python functions

**A message has a sender and a recipient. You send yourself a message. Which address should change when you switch the sending account?**

We will model only a pair of addresses. The sender comes from the account you set up earlier. You choose the recipient each time you send. Even when the two addresses happen to match, changing the account should leave your choice of recipient alone.

[Guided experiment](../examples/README.md#functions) · [Script](../examples/functions.py) · [Implementation](../src/nominal_sets/functions.py) · [Property tests](../src/nominal_sets/properties/functions.py) · [Sources](#correspondence-with-haskell-nom)

To try the examples without installing anything, run `python3 -m examples functions --shell` beside `pyproject.toml`. On Windows, use `py -3` in place of `python3`. At `>>>`, follow the blocks in order within each section. With [the library installed](../examples/README.md#install-for-your-own-programs), you can also start a fresh Python session at any major section.

Look for `('y', 'x')` in the script’s output. Only the sender changed. We will build our own example using `u` and `v`, leaving the script’s `x` and `y` ready for the short exercise.

## Start with an ordinary lambda

In ordinary Python, `remember` makes a function that returns the sender and recipient as a pair. The little function after `return` keeps the sender you chose. Python calls this a **closure**.

```pycon
>>> def remember(sender):
...     return lambda recipient: (sender, recipient)
...
>>> send_from_lee = remember("Lee")
>>> send_from_lee("Sam")
('Lee', 'Sam')
>>> send_from_lee("Lee")
('Lee', 'Lee')

```

The last pair has lost a useful clue. Which `"Lee"` came from the setup and which from the call? Replacing every `"Lee"` in that answer would change both addresses.

Now give each account a `Name`, a marker with its own identity. Call the original one `u` and the new one `v`. Compare swapping names **after the call** with swapping them **in the function before the call**.

```pycon
>>> from nominal_sets import Abs, Name, Permutation, swap
>>> u, v, w = Name("u"), Name("v"), Name("w")
>>> message = remember(u)
>>> message(u) == (u, u)
True
>>> swap(message(u), u, v) == (v, v)
True
>>> moved = swap(message, u, v)
>>> moved(u) == (v, u)
True
>>> moved(w) == (v, w)
True
>>> message(u) == (u, u)
True

```

In the pair returned by `moved`, the sender is now `v`. In `moved(u)` you still chose `u` as the recipient. You can keep calling the original function too.

What if you want a new account and have no name in mind yet? `Abs(u, message)` makes the remembered `u` a parameter. `open()` supplies a fresh name and the function that uses it. A swap also reaches functions inside a dictionary.

```pycon
>>> new_id, new_sender = Abs(u, message).open()
>>> new_id != u and new_sender(u) == (new_id, u)
True
>>> directory = swap({"pair": message}, u, v)
>>> directory["pair"](u) == (v, u)
True

```

**What if you change accounts at the prompt?** The lambda below reads the current global `account` on every call. The function built by `remember(account)` keeps its own local `sender`. Predict which one will use `v`.

```pycon
>>> account = u
>>> current = lambda recipient: (account, recipient)
>>> saved_sender = remember(account)
>>> account = v
>>> current(w) == (v, w), saved_sender(w) == (u, w)
(True, True)

```

If you later declare that a function depends only on `u`, a changing global like `account` can break that promise. The following sections repeat the definition of `remember` so you can start each one at a fresh prompt.

### Which kind of function do I need?

| Goal | What to pass |
|---|---|
| Swap, permute or open at a freshly allocated name | An ordinary function, lambda, bound method or partial application |
| Fill a slot with a function, then supply a number | [`template.instantiate(fn).instantiate(42)`](#can-a-function-itself-fill-a-slot) for a two-parameter template |
| Check freshness or open at a chosen name | `supported(fn, u, v)` listing the names on which the function depends |
| Declare that renaming commutes with the function | `equivariant(fn)`, or `equivariant(fn, sort="term")` for one sort |
| Replace a captured name with arbitrary data | `closure(code, *captures)` with the environment supplied as arguments |
| Substitute into a function that reads variables from a lookup context | `substitute_context` or `substitute_term` from `nominal_sets.functions` |

The next sections explain how to [choose a replacement name](#declare-support-for-an-existing-closure) and how to [substitute a number such as 42](#instantiate-with-a-number-or-a-tree).

### Why does the caller’s argument stay the same?

Trace `moved(u)`. The wrapper around `message` works in three steps.

| Step | Value |
|---|---|
| Undo the swap on the argument | `u` becomes `v` |
| Call the original function | `message(v)` gives `(u, v)` |
| Apply the swap to the result | `(u, v)` becomes `(v, u)` |

The two changes to the recipient cancel. The sender changes only on the way out. For any **permutation** $p$ of names allowed by the library, the same method uses the inverse $p^{-1}$ on the way in. This action on functions is called **conjugation**.

$$
(p\cdot f)(t) = p\cdot f(p^{-1}\cdot t).
$$

For a derivation of this formula, see [Murdoch J. Gabbay, *Foundations of nominal techniques*](https://doi.org/10.2178/bsl/1305810911), [Theorem 2.33](https://gabbay.org.uk/papers/fountl.pdf#page=15). A swap is its own inverse, so it could conceal using the wrong direction on the way in. Try a cycle that sends `u` to `v`, `v` to `w` and `w` to `u`. What reaches `check` when we pass `v`?

```pycon
>>> cycle = Permutation.from_partial({u: v, v: w})
>>> def sender_tests(sender):
...     def check(arg):
...         return (sender, arg == sender, arg)
...     def higher(callback):
...         return lambda arg: callback(sender, arg)
...     return check, higher
...
>>> check, higher = sender_tests(u)
>>> cycle.apply(check)(v) == (v, True, v)
True
>>> cycle.apply(higher)(lambda a, b: (a, b))(w) == (v, w)
True

```

The inverse sends `v` back to `u`, so `arg == sender` is true. Using the forward direction by mistake would send `v` to `w` and give `False`. The wrapper defers evaluation until the call. It handles positional arguments, keyword values, callbacks, callable results and nested nominal data. Python keyword strings stay fixed. Applying another permutation composes the two actions. The original function, its defaults, globals and closure cells are left untouched.

You can call a function between renamings. The library can follow just the names encountered in a small argument or result. If many names need moving, it prepares a table that subsequent calls can share. [How pending moves work](DEPTH.md#consecutive-binders-and-callbacks) explains when each strategy helps.

Use ordinary synchronous functions whose arguments and results admit renaming. Equality and identity tests on names are appropriate. Depending on a hint, allocation order, a mutable global or the identity of a copied container can invalidate nominal reasoning. The wrapper leaves Python exceptions and side effects alone. It does not rename data in a traceback, captured mutable state, a generator stream or a coroutine.

Converting an abstraction to a private pair and back also works for an ordinary function. Open the result to compare calls. Comparing opaque functions by behaviour would require knowing their answers on all possible inputs.

```pycon
>>> from nominal_sets import abs_to_nom, nom_to_abs
>>> again = nom_to_abs(abs_to_nom(Abs(u, message)))
>>> parameter, call = again.open()
>>> call(u) == (parameter, u)
True

```

The conversion puts the parameter and function in one private scope. Recovering the parameter keeps it bound, so the library can do this without inspecting the lambda. If the scope also contains a second private name, the library must establish that dropping that name is safe. Without enough information about the function this raises `TypeError`. A known dependency on the second name raises `CaptureError`.

## Declare support for an existing closure

Can we change a function that recognises one particular name so that it recognises a different one? Tell `supported` which name the function remembers.

```pycon
>>> from nominal_sets import Abs, Name, Nom, equivariant, support, supported, swap
>>> u, v = Name("u"), Name("v")
>>> def recogniser(special):
...     return supported(lambda arg: arg == special, special)
...
>>> recognise_u = recogniser(u)
>>> support(recognise_u) == {u}
True
>>> predicate = Abs(u, recognise_u)
>>> support(predicate) == set()
True
>>> recognise_v = predicate.open_at(v)
>>> recognise_v(v), recognise_v(u)
(True, False)
>>> support(recognise_v) == {v}
True

```

For example, exchanging two names other than `u` makes no difference to `recognise_u`. A **support** is a set of names such that every permutation fixing those names leaves the function's behaviour unchanged. Give `supported` any sound finite support. Redundant names are safe but can cause extra work and conservative capture checks. Missing names can give incorrect results. The library reports the set you supplied. It never calls your function to guess its support. If you rename a supported function, the first call prepares the renaming for reuse. Each call still runs your code, including repeated calls with the same argument.

Some functions, such as comparing two names for equality, behave consistently under **every** renaming. Such a function is called **equivariant** and has empty support. Use the decorator for a function that respects all sorts. A promise about only one sort gives empty support for that sort and leaves the other sorts subject to the usual action.

```pycon
>>> @equivariant
... def same(a, b):
...     return a == b
...
>>> support(same) == set() and same(u, u) and not same(u, v)
True
>>> term = Name("t", sort="term")
>>> def remember(sender):
...     return lambda recipient: (sender, recipient)
...
>>> fixed_on_terms = equivariant(remember(u), sort="term")
>>> support(fixed_on_terms, sort="term") == set()
True
>>> swap(fixed_on_terms, u, v)(term) == (v, term)
True
>>> kind = Name("K", sort="type")
>>> fixed_on_both = equivariant(fixed_on_terms, sort="type")
>>> Nom((term, kind), fixed_on_both).release()(v) == (u, v)
True

```

The last declaration adds a second sort. Neither private name can affect the result, so `release()` can remove this scope. The function still remembers `u` in the default sort.

`support(lambda arg: arg == u)` raises `TypeError`. Python code may depend on names via helper functions, globals, defaults or state outside its closure cells. There is no general procedure to recover the least support. A sort-specific promise also leaves support for other sorts unknown. In particular, it cannot justify comparing whole functions. See the [infinite-domain query](LOGIC.md) for an example where a sound declaration makes a finite algorithm possible.

## What does a binder protect?

The tuple `(u, Abs(u, message))` contains a name and a function that remembers that name. The outer substitution reaches the first item. The inner `Abs` takes over the meaning of `u` inside `message`. This is called **shadowing**. Supplying `[u]` forces the two meanings of `u` apart.

```pycon
>>> from nominal_sets import Abs, Name
>>> u, v, w = Name("u"), Name("v"), Name("w")
>>> def remember(sender):
...     return lambda recipient: (sender, recipient)
...
>>> message = remember(u)
>>> body = (u, Abs(u, message))
>>> public, inner = Abs(u, body).instantiate([u])
>>> local, call = inner.open()
>>> public == [u] and local != u
True
>>> call(u) == (local, u)
True
>>> message(u) == (u, u)
True

```

There are three roles here. The `u` in the inserted list is free. The lambda's capture follows the inner binder to `local`. The caller supplies the last `u` after substitution, so it stays unchanged.

For simultaneous substitution, **every target** must be accounted for. A binder may shadow one target while an equivariance declaration rules out a dependency on another. Here `fixed_on_terms` captures `u`, and `term` has the sort covered by the declaration.

```pycon
>>> from nominal_sets import equivariant, substitute_many
>>> term = Name("t", sort="term")
>>> fixed_on_terms = equivariant(message, sort="term")
>>> scope = Abs(u, (term, fixed_on_terms))
>>> changed = substitute_many(scope, {term: u, u: v})
>>> local, (inserted, call) = changed.open()
>>> inserted == u and call(v) == (local, v)
True

```

The `u` inserted for `term` stays free because substitution is simultaneous. Adding `w: 42` would raise `TypeError`. No binder shadows `w`, and its sort is outside the declaration. Use an explicit environment to allow arbitrary replacements.

With the test extra, run `python -m nominal_sets.properties functions.ClosureScopes -v` for [generated variations](PROPERTIES.md#testing-a-python-closure) of these examples.

## Can a function itself fill a slot?

Yes. A ticket form has two slots. One takes a callback, a function you supply now to call later. The other takes the ticket number. The callback `message` already remembers `u`. Put it under another binder that happens to use that same name. Only the reference written in the template should follow the inner binder.

Make the callback inside `remember` so it keeps the original `u` even if you later change what `u` means at the prompt.

```pycon
>>> from nominal_sets import Abs, Name, Nom, equivariant
>>> u, v = Name("u"), Name("v")
>>> def remember(sender):
...     return lambda recipient: (sender, recipient)
...
>>> message = remember(u)
>>> slot = Name("callback")
>>> template = Abs(slot, Abs(u, (u, slot)))
>>> filled = template.instantiate(message)
>>> local_name, (saved, callback) = filled.open()
>>> saved == local_name and saved != u
True
>>> callback(local_name) == (u, local_name)
True

```

You can now issue ticket 42. Predict what the callback will put first when you give it the number as its argument.

```pycon
>>> number, deliver = filled.instantiate(42)
>>> number
42
>>> deliver(number) == (u, 42)
True
>>> deliver("hello") == (u, "hello")
True

```

The first call to `instantiate` gave the ticket parameter a fresh identity before inserting the callback. The library remembers that the new parameter cannot be one of the callback’s existing dependencies. The second call can therefore leave the callback alone. The function runs only when you call it.

This information belongs to this particular occurrence. The outside `u` that `message` remembers is still free. The same rule works for callbacks in records and for unused private names.

```pycon
>>> from nominal_sets import fresh_for
>>> fresh_for(local_name, callback)
True
>>> pending = Abs(slot, Nom((u,), {"send": slot})).instantiate(message)
>>> pending.release()["send"](v) == (u, v)
True
>>> pending_with_id = Abs(slot, Nom((u,), (u, slot))).instantiate(message)
>>> pending_with_id.is_trivial()
False

```

In the last form the tuple still contains the private ID. Calling `release()` would expose it and raises `CaptureError`. If the library cannot tell whether a private name is used, as in `Nom((u,), message).release()`, it raises `TypeError`. A function returned by a callback can depend on its caller’s inputs, so it acquires no automatic promise about them.

What if **the same callback** appears in the form and also arrives as an argument? We can promise that the function ignores names of sort `"slot"` while still remembering `u`. Predict which copy will follow the form’s local parameter.

```pycon
>>> send_slot = Name("send", sort="slot")
>>> read = equivariant(message, sort="slot")
>>> template_form = Abs(send_slot, Abs(u, (read, send_slot)))
>>> local, (existing, supplied) = template_form.instantiate(read).open()
>>> existing("letter") == (local, "letter")
True
>>> supplied("letter") == (u, "letter")
True

```

The existing callback was already inside the binder. The incoming copy keeps the outside `u`. When several callbacks move together, the library can share the work of renaming them even across successive openings. Each callback retains its own code and captures.

Use `fresh_for` to ask about one particular name. Operations that need all dependencies, including `support` and `apart`, may still raise `TypeError`. For a complete declaration, supply `supported(message, u)`. A wrapper can change Python object identity. When a callable object is treated as opaque code, the renamed result supports calls but may lack the original object’s other attributes and methods. Test what the callback returns.

Try putting the callback first in the resulting tuple. The ticket number still reaches the callback only when you call it.

```pycon
>>> template_form = Abs(slot, Abs(u, (slot, u)))
>>> send, ticket_id = template_form.instantiate(message).instantiate(17)
>>> send(ticket_id) == (u, 17)
True

```

Run `python -m nominal_sets.properties functions.FunctionArguments -v` with the test extra for [generated variations](PROPERTIES.md#testing-a-python-closure).

Now reverse the question. How can we change what a function remembers?

## Instantiate with a number or a tree

Suppose you want to replace the sender remembered by `message` with 42. Simply writing `closure(message)` promises that the code has **no** hidden dependencies. It cannot discover the captured `u`. Writing `closure(message, u)("hello")` would call `message(u, "hello")`, giving a one-argument function two arguments. Give the code an extra leading parameter for each remembered value. The caller still supplies just `"hello"`.

```pycon
>>> from nominal_sets import Abs, Name, closure, support, supported, swap
>>> u, v, w = Name("u"), Name("v"), Name("w")
>>> def remember(sender):
...     return lambda recipient: (sender, recipient)
...
>>> message = remember(u)
>>> message("hello") == (u, "hello")
True
>>> make_pair = lambda captured, arg: (captured, arg)
>>> wrapped = closure(make_pair, u)
>>> binder = Abs(u, wrapped)
>>> binder.instantiate(42)("hello")
(42, 'hello')
>>> binder.instantiate({"pair": [v, v]})(u) == ({"pair": [v, v]}, u)
True
>>> binder == Abs(v, closure(make_pair, v))
True

```

`closure(code, u)(arg)` calls `code(u, arg)`. Keep the captured data immutable. Every call receives the same captured object, so mutating the dictionary in the example would affect later calls. See [copying individual slots](CORE.md#names-in-python-data).

Renaming needs an inverse. Sending a name to 42 or merging two names has no such inverse. Explicit captures let the library substitute into the data directly. The code must commute with renaming when given all its arguments, including the captures. Captures may include other binding structures. The same rules apply to a frozen dataclass with a `__call__` method when all dependencies are in its fields and the method respects renaming. Wrap a callable object with `supported` if it has hidden dependencies.

`Abs(u, message).instantiate(42)` raises `TypeError`. There is no general meaning for that operation on opaque Python code. `Abs(u, supported(message, u)).instantiate(v)` is possible when the new name respects sorts and keeps the declared dependencies distinct. A checked `open_at` also rejects capture.

You can supply captures in stages. The first argument remains visible when you add the second. The third argument belongs to the caller, even if the caller reuses a captured name.

```pycon
>>> triple = lambda a, b, arg: (a, b, arg)
>>> partial = closure(closure(triple, u), v)
>>> support(partial) == {u, v}
True
>>> Abs(u, partial).instantiate(42)(u) == (42, v, u)
True
>>> swap(partial, u, w)(u) == (w, v, u)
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
>>> def reader(saved):
...     return lambda: saved
...
>>> read_b = reader(b)
>>> item = (read_b, a)
>>> Nom((a, b), item).is_trivial()
False
>>> filter_apart((a, b), [item, 42])
[42]

```

Now suppose you want to give each list item just the names it needs. The library has to decide separately whether to keep `a` and whether to keep `b`. With no information about the callback, `Nom((a, b), [item]).distribute()` raises `TypeError`. Declare the dependency so both decisions are possible.

```pycon
>>> from nominal_sets import supported
>>> cells = Nom((a, b), [(supported(read_b, b), a)]).distribute()
>>> (first, second), (read, visible) = cells[0].open()
>>> visible is first and read() is second
True

```

## Share a parameter, or keep it private

`Abs.apply` aligns the two bound parameters at one fresh name. The caller's free `u` survives even though `u` was the function's binder.

```pycon
>>> from nominal_sets import Abs, Name, Nom, abs_func_out
>>> u, v, w = Name("u"), Name("v"), Name("w")
>>> def remember(sender):
...     return lambda recipient: (sender, recipient)
...
>>> message = remember(u)
>>> operation = Abs(u, message)
>>> result = operation.apply(Abs(v, [v, u]))
>>> result == Abs(w, (w, [w, u]))
True
>>> def duplicate(scope):
...     return scope.map(lambda value: (value, value))
...
>>> argument = Abs(v, [v, u])
>>> abs_func_out(duplicate).apply(argument) == duplicate(argument)
True
>>> private = Nom((u,), message)
>>> private.call(u) == Nom((w,), (w, u))
True

```

`abs_func_out` takes a transformation from abstractions to abstractions and brings the common parameter outside. It requires a transformation that respects freshening and returns an abstraction of the same sort with a checkable body. `Nom.call` instead takes ordinary arguments and returns a scoped result. Each call opens independently. Use `private.map(lambda f: (f(u), f(v)))` to keep both results in the same opening.

When the argument has its own private names, use `Nom.apply`. The two scopes open independently, even when built with the very same Python token. Compare the shared parameter in the first line with the two independent names in the last.

```pycon
>>> operation.apply(Abs(u, u)) == Abs(w, (w, w))
True
>>> (left, right), result = private.apply(Nom((u,), u)).open()
>>> left != right and result == (left, right)
True

```

## Substitution for semantic functions

Suppose `u` is 10 and `v` is 5. We want to change `u + v` into `(u + 1) + v`. We expect 16. Which value of `u` does the new `u + 1` read?

A **context** looks up the value of each name. Here a **term** is a function that uses a context to compute a result. We will change the lookup for `u` to give 11. To calculate that 11, we must use the old lookup for `u`. Calling the changed lookup there would ask for the same calculation over and over.

```pycon
>>> from nominal_sets import Name
>>> from nominal_sets.functions import substitute_context, substitute_term
>>> u, v = Name("u"), Name("v")
>>> lookup = {u: 10, v: 5}.__getitem__
>>> def expressions(left, right):
...     def total(ctx):
...         return ctx(left) + ctx(right)
...     def increment(ctx):
...         return ctx(left) + 1
...     return total, increment
...
>>> term, increment = expressions(u, v)
>>> updated = substitute_context(lookup, u, increment)
>>> updated(u), updated(v), lookup(u)
(11, 5, 10)
>>> changed = substitute_term(term, u, increment)
>>> changed(lookup), term(updated), term(lookup)
(16, 16, 15)

```

Both substitutions are lazy. Each lookup of the selected name evaluates the replacement against the original context. The expression `changed(lookup)` does the same work as `term(updated)`. This operation is separate from structural substitution in the [System F example](SYSTEM_F.md).

Try assigning a new name to `u` at the prompt. The lookup table, the substitution and the functions built by `expressions` still agree on the original name.

```pycon
>>> u = Name("u")
>>> changed(lookup), term(updated), term(lookup)
(16, 16, 15)

```

## Long chains of functions

Calling a series of `supported`, `equivariant` and `closure` wrappers uses a loop. Lookup and term updates participate in the same loop, even when interleaved with declarations. The following function reads `v`, so it can skip every update to `u`. No skipped replacement should run.

```pycon
>>> from nominal_sets import Name, supported
>>> from nominal_sets.functions import substitute_term
>>> u, v = Name("u"), Name("v")
>>> chain_lookup = {u: 10, v: 5}.__getitem__
>>> def unused(context):
...     raise AssertionError("the term never reads u")
...
>>> def read_name(name):
...     return lambda ctx: ctx(name)
...
>>> read_v = read_name(v)
>>> for _ in range(1500):
...     read_v = supported(substitute_term(read_v, u, unused), u, v)
...
>>> read_v(chain_lookup)
5

```

A callback can still use Python's call stack. For example, repeating the update `u := old(u) + 1` makes each replacement wait for another call to the previous context. For a long series of increments, accumulate the total first and supply one update. The same distinction applies to recursion written inside a predicate or a rewrite rule.

Run `python -m nominal_sets.properties functions.DeepFunctions -v` with the test extra to exercise wrapper chains, nested lambda captures and lazy lookups.

## Correspondence with Haskell nom

The [Python function wrappers](../src/nominal_sets/functions.py) implement the action on functions in [Gabbay’s *Foundations of nominal techniques*](https://doi.org/10.2178/bsl/1305810911), Theorem 2.33. Compare the instances in [the original Haskell repository](https://github.com/bellissimogiorno/nominal) with each operation below. For the versioned files and alternative links, see [reading the Haskell sources](COMPARISON.md#reading-the-haskell-sources).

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

---

[Guide index](README.md) · [All short exercises](../examples/README.md#choose-a-script) · [Project home](../README.md)
