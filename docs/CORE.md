# Names, binding and substitution

**A round trip starts and ends at home. What should change if we start at school?**

Imagine a route planner showing `["home", "park", "home"]` and a button labelled `"start"`. The first and last stops should change together. The button should keep its label, even if you call the starting point `start` in your code. How can Python tell the difference?

## Names in Python data

[Guided experiment](../examples/README.md#route) · [Script](../examples/route.py) · [Implementation](../src/nominal_sets/_core.py) · [Property tests](../src/nominal_sets/properties/binders.py) · [Sources](#sources-and-code)

To try the examples without installing anything, run `python3 -m examples route --shell` beside `pyproject.toml`. On Windows, use `py -3` in place of `python3`. At `>>>`, follow the blocks in order within each section. With [the library installed](../examples/README.md#install-for-your-own-programs), you can also start a fresh Python session at any major section.

In the [route lesson](../examples/route.py), put a marker labelled `start` in both places where the same stop belongs. Keep the button label in quotes. If you are already in the route lesson, use the new names `origin` and `journey` below to leave the original route untouched. Predict the two results before you read them.

```pycon
>>> from nominal_sets import Abs, Name
>>> origin = Name("start")
>>> journey = Abs(origin, {"hops": [origin, "park", origin], "button": "start"})
>>> journey.instantiate("home")
{'hops': ['home', 'park', 'home'], 'button': 'start'}
>>> journey.instantiate("school")
{'hops': ['school', 'park', 'school'], 'button': 'start'}

```

Look at the last stop. We supplied `"school"` only once. The route ends there because the same marker occurs twice. The text `"start"` on the button is an ordinary string. It stays put.

`Name("start")` makes a new marker. `Abs` is short for *abstraction*. Here it makes a reusable template by tying the marker to its uses in the dictionary. We call that **binding** the name. `instantiate` fills every place tied to that marker.

**Where next?** Keep reading to see what happens when two markers share a spelling, or choose a question below.

| What do you want to do? | Start here |
|---|---|
| Fill in a parameter or keep names private | [Choosing between `Abs` and `Nom`](#working-with-scopes) |
| Replace a variable with a whole expression | [Bring your own syntax](#bring-your-own-syntax) |
| Refer to a variable by counting back to its declaration | [Names and de Bruijn indices](#interchanging-names-and-indices) |
| Decide whether two structures match after renaming | [Equality and matching](#equality-permutations-and-unification) |
| Write one rule that works for every choice of names | [Rules for fresh names](#rules-that-work-for-any-fresh-names) |
| Check how far a traversal can go | [Deep trees](#deeply-nested-data) and [supported data](#data-model-and-limits) |

Can a number go in the slots? Try a smaller template with one bit of literal text in the middle.

```pycon
>>> from nominal_sets import Abs, Name, support
>>> x = Name("x")
>>> template = Abs(x, [x, "x", x])
>>> template.instantiate(7)
[7, 'x', 7]
>>> template.instantiate("home")
['home', 'x', 'home']

```

The middle entry is still text. Each call to `Name("x")` creates a new identity. Its spelling is a **hint** for readers. The number in a display like `<x#7>` helps tell names apart. Your numbers may differ.

**Will two slots get independent copies?** Both slots here receive the same object. If you want to edit the results separately, copy each slot before changing it. Here each stop gets its own list of notes.

```pycon
>>> from copy import deepcopy
>>> stop = {"notes": []}
>>> stops = Abs(x, [x, x]).instantiate(stop)
>>> stops[0] is stops[1] is stop
True
>>> independent = [deepcopy(item) for item in stops]
>>> independent[0]["notes"].append("collect parcel")
>>> independent[1]["notes"], stop["notes"]
([], [])

```

One `deepcopy(stops)` would preserve the sharing inside the list.

What if two markers have the same spelling? Binding follows the identity of a marker. Try making a second `Name("x")` below. In `Abs(x, body)`, each use of `x` in `body` belongs to this parameter unless another `Abs` or private scope inside it already binds that use. An occurrence with a binder is **bound**. One without a binder is **free**. Think of `Abs(x, x)` as a template that returns whatever you put in. `Abs(x, y)` ignores its input and returns the outside name `y`.

```pycon
>>> y, z = Name("y"), Name("z")
>>> Name("x") == x
False
>>> Abs(x, x) == Abs(y, y)
True
>>> Abs(x, y) == Abs(y, y)
False
>>> Abs(x, y).instantiate(7) is y
True
>>> Abs(y, y).instantiate(7)
7

```

Which markers still refer to something outside the template? For these data, `support` collects all the **free** names, even deep inside lists and dictionaries. A name is **fresh for** a value if it is absent from this set. In the next example, look for `y` after we bind `x`.

```pycon
>>> record = {"route": [x, (y, x)]}
>>> local = Abs(x, record)
>>> support(record) == {x, y}
True
>>> support(local) == {y}
True
>>> local.instantiate("home") == {"route": ["home", (y, "home")]}
True
>>> record["route"][0] is x
True

```

### When a substitution seems to do nothing

Ask which names the body uses before binding. A new token with the same hint cannot fill the old token’s place. An inner binder may also be protecting the occurrence.

```pycon
>>> lookalike = Name("x")
>>> Abs(x, lookalike).instantiate(7) is lookalike
True
>>> Abs(x, "x").instantiate(7)
'x'
>>> nested = Abs(x, [x, Abs(x, x)])
>>> first, inner = nested.instantiate(7)
>>> first, inner.instantiate(8)
(7, 8)

```

The last example is **shadowing**. Only the first item uses the outer parameter. To avoid accidentally reusing a token, try `Abs.fresh`. It supplies a new name to a Python function that builds the body, then binds that name. Here `x` stays free even though the new name has the same hint.

```pycon
>>> fresh_template = Abs.fresh(lambda v: [x, v], hint="x")
>>> fresh_template.instantiate(7) == [x, 7]
True

```

### Count free occurrences

When a language requires a variable to occur exactly once, as in [No’s linear calculus](NO_LF.md#why-support-is-insufficient), `support` alone cannot distinguish one use from two. Use `free_counts` on the body before binding that variable. The result is a dictionary with a positive count for each name in the support. An absent name has zero uses.

```pycon
>>> from nominal_sets import free_counts
>>> free_counts(record) == {x: 2, y: 1}
True
>>> free_counts(local) == {y: 1}
True
>>> free_counts(local).get(x, 0)
0

```

Each path through a tree counts separately, even when two fields share the same Python object. For [functions](FUNCTIONS.md), the count describes the explicit captures in `closure` or the distinct dependencies declared with `supported`. A count of one says nothing about how often the function will use that name when called.

### Reuse a subtree

Suppose an editor stores one fragment and shows it in several places. Reusing the Python object saves space. Each appearance still counts, and a local binding affects only the fragment inside it.

```pycon
>>> from nominal_sets import Abs, Name, alpha_eq, free_counts, substitute
>>> token = Name("item")
>>> fragment = [token, token]
>>> view = (fragment, Abs(token, fragment), fragment)
>>> free_counts(view) == {token: 4}
True
>>> filled = substitute(view, token, "chair")
>>> filled[0], filled[2]
(['chair', 'chair'], ['chair', 'chair'])
>>> filled[1].instantiate("table")
['table', 'table']
>>> alpha_eq((fragment, fragment), ([token, token], [token, token]))
True

```

The middle fragment had a local parameter of its own. Substituting `"chair"` for a free name left that parameter alone. We could still supply `"table"` later. The library keeps track of this distinction for you. See [a larger example](DEPTH.md#when-a-small-object-represents-a-large-tree).

### Why a parameter sometimes changes its name

Imagine a function that accepts two inputs, one at a time, and always keeps the first. In `Abs(x, Abs(y, x))` the outer `x` is the first parameter. The inner `y` is the second. The final `x` tells us which input to keep.

Now supply `y` as the first input. If we simply replaced every `x` by `y`, we would get `Abs(y, y)`. Supply 7 next and that function would return 7. The second parameter would have **captured** the outside name `y`. We want the original `y` back. What happens if we call the second parameter `z`?

```pycon
>>> result = Abs(x, Abs(y, x)).instantiate(y)
>>> result == Abs(z, y)
True
>>> support(result) == {y}
True
>>> result == Abs(y, y)
False
>>> result.instantiate(7) is y
True

```

The [untyped lambda example](PROGRAMS.md#untyped-lambda-calculus) writes this calculation as `(λx.λy.x) y` giving `λz.y`. The spelling of the second parameter can change. The source of the answer must stay the same.

For the mathematics, see Murdoch J. Gabbay’s [*Foundations of nominal techniques*](https://doi.org/10.2178/bsl/1305810911) ([author’s PDF](https://gabbay.org.uk/papers/fountl.pdf)). There a name is called an *atom* and `Abs(x, t)` is written $[x]t$. [Section 2.4](https://gabbay.org.uk/papers/fountl.pdf#page=10) explains support and [Definition 3.8](https://gabbay.org.uk/papers/fountl.pdf#page=17) constructs the abstraction of an atom in an element with finite support.

## Bring your own syntax

The [tree traversal](../src/nominal_sets/_tree.py) works through ordinary frozen dataclasses. When a variable is wrapped in a syntax node, tell the library which nodes to replace as a whole.

```pycon
>>> from dataclasses import dataclass
>>> from nominal_sets import Abs, Name
>>> x, y, z = Name("x"), Name("y"), Name("z")
>>> @dataclass(frozen=True)
... class Var:
...     name: Name
...
>>> @dataclass(frozen=True)
... class Apply:
...     function: object
...     argument: object
...
>>> def variable(node):
...     return node.name if isinstance(node, Var) else None
...
>>> twice = Abs.fresh(lambda v: Apply(Var(v), Var(v)), hint="v")
>>> twice.instantiate(Var(y), variable=variable) == Apply(Var(y), Var(y))
True

```

With `variable=`, the callback identifies nodes to replace as a whole. Renaming still reaches the names in every field. Because `Abs.instantiate` removes a binder, it raises `CaptureError` if the callback leaves an occurrence of the parameter behind. For instance, this body contains both a wrapped and a bare occurrence.

```pycon
>>> from nominal_sets import CaptureError
>>> two_forms = Abs(x, (Var(x), x))
>>> try:
...     two_forms.instantiate(Var(y), variable=variable)
... except CaptureError as error:
...     print(error)
...
variable recogniser missed a bound occurrence
>>> def both(node):
...     return node if isinstance(node, Name) else variable(node)
...
>>> two_forms.instantiate(Var(y), variable=both) == (Var(y), Var(y))
True
>>> Abs(x, Var(x)).instantiate(Var(x), variable=variable) == Var(x)
True

```

The last example is safe. The inserted argument can deliberately carry the original name freely. The check examines the original body during substitution and skips uses protected by inner binders. For selective replacement of free occurrences, use `substitute` or `substitute_many` with your recogniser.

The [untyped lambda evaluator](PROGRAMS.md#untyped-lambda-calculus) stops at weak head normal form. It leaves unapplied lambda bodies and the arguments of a neutral function alone. System F checks the whole term and reduces inside both. Each evaluator accepts a non-negative integer for a finite step budget and rejects Booleans.

A replacement can itself be a [Python function](FUNCTIONS.md#can-a-function-itself-fill-a-slot). An incoming function keeps its own captures even if an inner binder uses the same name. You can fill the next slot with `instantiate` as usual. To remember which parameters are safe, the library may wrap the callback and rebuild the container holding it. Repeated slots in one scope share the prepared argument. Across scopes, use the callback by calling it and avoid relying on object identity.

For bare names, `substitute(value, name, replacement)` performs a single substitution. `substitute_many` applies all replacements in parallel.

```pycon
>>> from nominal_sets import substitute_many
>>> substitute_many((x, y), {x: y, y: z}) == (y, z)
True

```

### Write a conditional rule

Use [the expression classes and names](#bring-your-own-syntax) from the start of this section, including `Apply` and `Var`.

`rewrite` tries a rule before visiting children. Returning `NotImplemented` asks it to continue looking inside the node. A successful replacement ends the search on that branch for this pass. For practice, define a rule that replaces two identical children of an `Apply` node by one copy. This is an arbitrary exercise in tree editing. In an actual programming language, applying a function to itself can change what it computes.

```pycon
>>> from nominal_sets import rewrite, fixed_point
>>> def squash(node):
...     if isinstance(node, Apply) and node.function == node.argument:
...         return node.function
...     return NotImplemented
...
>>> def simplify(term):
...     return rewrite(term, (Var, Apply), squash)
...
>>> pair = Apply(Var(x), Var(x))
>>> nested = Apply(pair, pair)
>>> simplify(nested) == pair
True
>>> fixed_point(nested, simplify) == Var(x)
True

```

The first pass removes the outer duplicate. A second pass removes the inner one. A third finds nothing to change. Both input and replacement must have one of the selected exact types. The traversal gives bound names fresh identities first. Reusing a name from the matched node preserves its binding. A name supplied from outside stays free. Rules must leave their inputs unchanged. To add a list element, return a new list. A rule that accidentally inserts a reference to its own list can create a cycle. The traversal raises `ValueError` when it encounters the cycle. `fixed_point` compares successive results by alpha-equivalence. Its default limit of 100 calls includes the last call that confirms stability.

## Interchanging names and indices

Use [`nominal_sets.debruijn`](../src/nominal_sets/debruijn.py) to read or write syntax in which zero means the nearest binder. The conversion keeps the positions of unused parameters and uses a single stack for all name sorts. In the following pair, the string is a label. The ordinary integer is a literal. Only `Index(0)` is a reference.

```pycon
>>> from nominal_sets import Abs, Name
>>> from nominal_sets import debruijn as db
>>> x = Name("x")
>>> tree = db.encode(("body", Abs(x, [x, 0])))
>>> tree == ("body", db.Scope([db.Index(0), 0]))
True
>>> db.decode(tree) == ("body", Abs(x, [x, 0]))
True

```

The [No guide](NO_LF.md#change-the-context) covers open terms and substitution. Ordered slots need `Abs`. For an unordered collection of private names, use the following operations instead.

## Working with scopes

Use **Abs** to express a parameter, as in a function body. Use **Nom** to keep identities private, as in a graph with hidden vertices. A name’s *sort* distinguishes categories such as channels and variables. A parameter keeps its sort even if it never occurs. A private declaration that never occurs has no effect on scope equality.

| Operation | Use it when |
|---|---|
| `a = Abs(x, body)` | You want to bind one name and later supply an argument. |
| `Abs.fresh(fn, hint="x")` | You want a new binder and a function to construct its body. |
| `a.open()` | You need a fresh name and the corresponding body together. |
| `a.open_at(n)` | You need a particular name of the same sort. A free occurrence would cause `CaptureError`. |
| `a.instantiate(t)` | You want to supply a value for the parameter. |
| `m = Nom((x, y), body)` | You want several names to be private in a single value. |
| `m.open()` | You need a fresh tuple of local names and the corresponding body. |
| `m.open_at((a, b))` | You know the declaration order and want to choose both new names. |
| `m.map(fn)` | You want to transform the body while keeping locals private. Also available on `Abs`. |
| `m.bind(fn)` | The transformation returns a second `Nom`. The scopes combine without capture. |
| `m.release()` | You expect no private name to occur free in the result. Otherwise this raises `CaptureError`. |

**Open once** for everything that needs to share a local name. An opening returns both the new parameter and the body using it. A second opening chooses a different identity. Putting each parameter back with its own body gives equivalent abstractions.

```pycon
>>> from nominal_sets import Abs, Name, Nom, support
>>> x, y, z = Name("x"), Name("y"), Name("z")
>>> path = Abs(x, [x, y])
>>> first, body = path.open()
>>> again, other_body = path.open()
>>> first != again and body == [first, y] and other_body == [again, y]
True
>>> Abs(first, body) == Abs(again, other_body) == path
True

```

For a private relay, the important question is whether two positions use the **same** relay. Compare the names inside the scope, then release the Boolean answer. Calling `release()` on a value that still uses a private relay would raise `CaptureError`.

```pycon
>>> one = Nom.fresh("relay")
>>> shared = one.map(lambda a: (a, a))
>>> separate = one.bind(lambda a: one.map(lambda b: (a, b)))
>>> shared.map(lambda pair: pair[0] == pair[1]).release()
True
>>> separate.map(lambda pair: pair[0] == pair[1]).release()
False
>>> support(shared) == support(separate) == frozenset()
True

```

`Nom.pure(value)` creates an empty scope. The [graph example](../examples/private_graph.py) uses the same relay fragment twice. Each path gets a private relay while both paths share the public ports.

### Work with multiple local names

`Nom.fresh_many` creates a different private identity for each occurrence of a hint. For one name use `Nom.fresh("relay")`. For a one-item tuple use `Nom.fresh_many(["relay"])`. `open_at` lets you supply an alternative tuple of names in declaration order, including unused locals. They must have the appropriate sorts, be distinct and avoid the free names of the scope.

```pycon
>>> pair = Nom.fresh_many(["v", "v"])
>>> pair.open_at((x, y)) == (x, y)
True
>>> pair.is_trivial(), pair.map(len).is_trivial()
(False, True)
>>> Nom.pure([x, y]).restrict([x, x]) == Nom((x,), [x, y])
True

```

**Which new name goes where?** Suppose you want the first private stop to become `x` and the second to become `y`. Supply the two targets in the order the stops were declared, even when the body visits them in reverse. Scope equality ignores the order of declarations, so two equal scopes can give different results here.

```pycon
>>> a, b = Name("stop"), Name("stop")
>>> outward = Nom((a, b), (b, a))
>>> reversed_declarations = Nom((b, a), (b, a))
>>> outward == reversed_declarations
True
>>> outward.open_at((x, y)) == (y, x)
True
>>> reversed_declarations.open_at((x, y)) == (x, y)
True

```

Use a tuple or list for the targets. `open_at` iterates what you pass it. A dictionary supplies its **keys** and a set cannot specify which target comes first. If you have a dictionary of replacements, look up each target explicitly.

```pycon
>>> replacements = {b: y, a: x}
>>> outward.open_at((replacements[a], replacements[b])) == (y, x)
True

```

`Nom.collect` opens each element of a list, tuple or string-keyed dictionary independently. `distribute` gives each element its own scope, keeping only the declarations it uses in their original order. If two elements use one private name, opening them independently breaks that sharing. Keep one scope over the whole collection whenever the elements need to refer to the same private name.

```pycon
>>> separated = Nom.collect(shared.distribute())
>>> separated == separate, separated == shared
(True, False)
>>> stacked = Nom((x,), Nom((y,), (x, y)))
>>> stacked.transpose() == Nom((y,), Nom((x,), (x, y)))
True

```

Use `transpose` to exchange nested scopes. It preserves the distinction between their locals, even when an inner declaration shadows an outer one.

### Open several layers at once

Suppose you want the body of a function of several arguments. Calling `open()` once per parameter would copy the remaining function at every step. Use `open_prefix` to get the fresh parameters and the final body in a single traversal.

Here an outer parameter and a private name use the same token `x`. Which one supplies the first field in the body?

```pycon
>>> from nominal_sets import Abs, Name, Nom, open_prefix
>>> x, y, public = Name("x"), Name("y"), Name("public")
>>> term = Abs(x, Abs(y, Nom([x], [x, y, public])))
>>> (outer, second, (private,)), body = open_prefix(term)
>>> body == [private, second, public]
True
>>> outer is not private and outer not in body
True
>>> (first, second), remaining = open_prefix(term, layers=2)
>>> (private,), body = remaining.open()
>>> body == [private, second, public]
True

```

The innermost declaration of `x` wins. You still receive the unused outer parameter. Results follow the layers from the outside in, with one `Name` for each `Abs` and a tuple of names for each `Nom`. Even an empty `Nom` contributes `()`. The comma in `(private,)` unpacks its one local name.

By default opening stops when the next value is neither an `Abs` nor a `Nom`. A container such as a list ends the prefix even if its elements are binders. Specify `layers` to open exactly that many layers. It must be a positive integer and asking for more layers than are present raises `ValueError`. Use individual calls to `open()` if you need to inspect, validate or change an intermediate result.

### Share one parameter between two bodies

Suppose the parameter of each abstraction also occurs freely in the other body. Reusing either original name could capture one of those occurrences. `fuse` chooses a fresh parameter of their common sort. Applying that one parameter now supplies both bodies. `unfuse` splits a bound pair back into separate abstractions.

```pycon
>>> from nominal_sets import fuse, unfuse, abs_to_nom, nom_to_abs
>>> left, right = Abs(x, (x, y)), Abs(y, (x, y))
>>> both = fuse(left, right)
>>> both.open_at(z) == ((z, y), (x, z))
True
>>> unfuse(both) == (left, right)
True
>>> nom_to_abs(abs_to_nom(both)) == both
True

```

`abs_to_nom` makes the parameter and body available together as a private pair. The reverse conversion needs a private first component. A free parameter would be captured, and any other local still used in the body would escape. Both mistakes raise `CaptureError`. Unused locals are fine.

### Give a value fresh names

`apart(a, b)` asks whether two values share any free names, returning true when the sets are disjoint. To make a copy with fresh identities, use `freshen(value).open()`.

These two steps do different jobs. `scope = freshen(value)` collects the free names and makes them private. Each call to `scope.open()` creates new identities and returns them together with a renamed copy. The names come in order of first free occurrence, visiting dictionary fields in sorted key order. Within one copy, repeated uses of the same free name get the same new name.

```pycon
>>> from nominal_sets import apart, freshen, rewrite
>>> path = [(x, y), (y, x)]
>>> (a, b), copy = freshen(path).open()
>>> apart(copy, path) and copy == [(a, b), (b, a)]
True
>>> scope = freshen(path)
>>> first_names, first_trip = scope.open()
>>> second_names, second_trip = scope.open()
>>> apart(first_trip, second_trip) and first_names != second_names
True
>>> rewrite({"node": (x, 3, True)}, int, lambda n: n + 1) == {"node": (x, 4, True)}
True

```

Here the [conditional rule](#write-a-conditional-rule) targets exactly `int`, leaving the Boolean untouched. Dictionary keys and display hints stay fixed. Use `rewrite` for decisions based on a whole node, or `substitute` to target a particular free name. Both protect names supplied from outside the scope.

## Equality, permutations and unification

| Question | Operation |
|---|---|
| Is this the same name? | `a == b` compares identity. |
| Which names are free? | `support(term)` returns a `frozenset`. |
| How many times does a name occur freely? | `free_counts(term).get(name, 0)` returns an integer. |
| Is a name fresh for this term? | `fresh_for(a, term)` |
| Can I rename just the bound names to make the two terms agree? | `alpha_eq(left, right)` or `==` on two abstractions or scopes |
| Could I also permute free names consistently? | `unify(left, right)` returns a `Permutation` or `None`. |
| How can I group terms or use them as dictionary keys? | `alpha_key(term)` keeps free names fixed. `orbit_key(term)` permits permutations of free names. |

Ordinary Python equality on dataclasses and containers follows Python's field comparisons. A hashable `Labelled` value can serve as a dictionary key. If two labels compare equal and have equal hashes, using either one with the same name finds the same entry. Use `alpha_eq` and `alpha_key` when a change of representation matters, especially with mixed scalar types.

```pycon
>>> from nominal_sets import Abs, Name, Nom, alpha_eq, apart, freshen, support
>>> x, y, z = Name("x"), Name("y"), Name("z")
>>> from nominal_sets import Labelled
>>> table = {Labelled(x, (True,)): "yes"}
>>> table[Labelled(x, (1,))]
'yes'
>>> (True,) == (1,), alpha_eq((True,), (1,))
(True, False)

```

Names can have sorts, for example `Name("T", sort="type")` and `Name("x", sort="term")`. Swapping and unification preserve sorts. Put semantic annotations, such as types, in fields of your data. A name’s hint has no effect on equality.

```pycon
>>> from nominal_sets import Permutation, swap, unify
>>> left, right = Abs(x, (x, y)), Abs(z, (z, x))
>>> alpha_eq(left, right)
False
>>> p = unify(left, right)
>>> p is not None and alpha_eq(p.apply(left), right)
True
>>> unify(Nom((x,), x), Nom.pure(y)) is None
True
>>> unify((x, x), (x, y)) is None
True
>>> swap((x, y, z), x, y) == (y, x, z)
True
>>> p = Permutation.from_partial({x: y, y: z})
>>> p.apply((x, y, z)) == (y, z, x)
True
>>> p.then(p.inverse()) == Permutation()
True

```

Unification here means matching by a finite permutation. It never replaces a name by an arbitrary expression. A successful match preserves repeated references and the scope of every occurrence. For an `Abs`, even an unused binder has a sort. Within a `Nom`, unused local declarations and declaration order are ignored. Scope nesting remains significant.

### Batch renamings

Imagine a route stored as a long list of links. Several edits exchange the names of stops. If you only need the final route, collect the swaps and walk the links once. A stop can move more than once. Here `x` becomes `y` in the first swap and `z` in the second.

```pycon
>>> from nominal_sets import Name, Permutation
>>> x, y, z = Name("x"), Name("y"), Name("z")
>>> links = [(x, y), (y, z)]
>>> pending = Permutation.from_swaps([(x, y), (y, z)])
>>> pending.apply(links) == [(z, x), (x, y)]
True
>>> pending.apply((x, y, z)) == (z, x, y)
True
>>> undo = Permutation.from_swaps([(z, y), (y, x)])
>>> Permutation.compose([pending, undo]).mapping == {}
True

```

Use `from_swaps` for pairs of names of the same sort, or `compose` if you already have permutations. Both take an ordered iterable, including a generator. They consume it immediately, from left to right. You can reuse the result. `Permutation.compose([p, q])` agrees with `p.then(q)`. An empty batch gives the identity.

**When is it safe to batch?** The batch stores only the combined renaming. It reads the data when you call `apply`. Even the identity checks and copies a list. Keep separate calls if you need intermediate results, edit the data between steps, rely on intermediate constructor checks or observe which Python objects a callback receives. Substituting expressions can change binding and requires its own rules. See [substitution](#names-in-python-data) for that operation.

### Work with just one sort

A `Labelled` occurrence pairs an identity with ordinary nominal data. A label can itself contain names. Compare the `.name` fields when you care only about the underlying identity. Here two terms are equivalent up to term renaming, while their shared type remains fixed.

```pycon
>>> from nominal_sets import Labelled, orbit_key, point_at, filter_apart, unify_prefix
>>> tx, ty = Name("x", "term"), Name("y", "term")
>>> a, b = Name("A", "type"), Name("B", "type")
>>> occurrence = Labelled(tx, a)
>>> support(occurrence, sort="type") == {a}
True
>>> occurrence.with_label(b).name == tx
True
>>> unify(occurrence, Labelled(ty, a), sort="term").apply(occurrence) == Labelled(ty, a)
True
>>> unify(occurrence, Labelled(ty, b), sort="term") is None
True
>>> (new,), copy = freshen(occurrence, sort="term").open()
>>> copy == Labelled(new, a) and apart(occurrence, copy, sort="term")
True
>>> point_at(a, [ty, occurrence, a]) == [occurrence, ty, a]
True
>>> filter_apart([a], [occurrence, Abs(a, a), ty]) == [Abs(a, a), ty]
True

```

`support`, `free_counts`, `apart`, `freshen`, `orbit_key`, `unify` and the orbit tables accept `sort=`. Omit it to include all sorts. Bound names always permit alpha-conversion. Use `point_at` to bring the first matching item to the front or `filter_apart` to drop entire items mentioning a name freely.

To match several constraints, put both sides into corresponding tuples and call `unify` once. To match an initial segment, use `unify_prefix`. With `newest_first=True` the oldest part is at the right. Use `p.without_block(locals)` to forget a permutation's local cycles. It returns `None` if a cycle crosses the boundary.

```pycon
>>> unify_prefix([x, x], [z, y, y]) is None
True
>>> p = unify_prefix([x, x], [z, y, y], newest_first=True)
>>> p.apply(x) == y and p.without_block([x]) is None
True

```

Dictionary fields are visited in sorted order, so changing the order of insertion leaves both keys unchanged. Try a return trip. A consistent renaming changes the free name, but the two stops still coincide. Changing just one stop breaks that pattern.

```pycon
>>> from nominal_sets import alpha_key
>>> trip = {"start": x, "end": x}
>>> alpha_key(trip) == alpha_key({"end": x, "start": x})
True
>>> alpha_key(trip) == alpha_key({"start": y, "end": y})
False
>>> orbit_key(trip) == orbit_key({"start": y, "end": y})
True
>>> orbit_key(trip) == orbit_key({"start": x, "end": y})
False

```

Think of a key as a snapshot. It can index a dictionary in the current run. If you edit the input, compute a new key. If you need to save the data, save the terms together so they keep their relationships, then rebuild the keys when loading them. The [internal representation](DEPTH.md#how-the-operations-handle-depth) can change between versions.

## Rules that work for any fresh names

How many rules do we need for **every pair of names** of one sort? The two names are either equal or different. If we may consistently rename the inputs, every pair of equal names looks like `(x, x)` and every pair of different names looks like `(x, y)`. Each such group is called an **orbit**.

[`OrbitMap`](../src/nominal_sets/_orbit.py) stores one rule per orbit. Let equal inputs give the word `"loop"` and different inputs give an edge in reverse order. What will the table do with `z`, which appears in neither rule?

```pycon
>>> from nominal_sets import Name, OrbitMap
>>> x, y, z = Name("x"), Name("y"), Name("z")
>>> rules = OrbitMap()
>>> rules[x, x] = "loop"
>>> rules[x, y] = ("edge", y, x)
>>> rules[z, z]
'loop'
>>> rules[y, z] == ("edge", z, y)
True

```

Why does that second answer end in `z, y`? The stored rule returns the second input and then the first. What matters is **which positions the answer uses**. Changing both example names leaves this rule alone. Changing their order only in the answer gives a different rule.

```pycon
>>> reverse_pair = OrbitMap([((x, y), (y, x))])
>>> reverse_pair == OrbitMap([((y, z), (z, y))])
True
>>> reverse_pair == OrbitMap([((y, z), (y, z))])
False

```

The table records the result pattern and the positions of its free names when you add the rule. A lookup renames just those names, and comparison can use the stored patterns directly. Storing the patterns takes extra space, especially for large results.

You can start with a dictionary such as `OrbitMap({(x, x): "loop"})`. A tuple key is a single input. Use an iterable of pairs when a key is unhashable, for example `OrbitMap([([x, y], y)])`. To reuse the explicit rules from an existing table, pass `table.items()` and choose the default and sort for the new table.

Assigning an equivalent key replaces the rule. For example, in `OrbitMap([(x, True), (y, False)])` the second rule wins for both names because they have the same sort. A set of rules would make that decision depend on iteration order, so it is rejected. The [orbit tests](../tests/test_orbits.py) explore what happens when rules overlap.

You can also call `rules(key)` to evaluate `rules[key]`. Missing keys raise `KeyError` unless you give a default. In a result, each free name that can move must occur in the key. The default has to be fixed under every allowed renaming. For `sort="term"`, for example, it may contain free type names.

```pycon
>>> from nominal_sets import orbit_representatives
>>> edges = [(x, x), (x, y), (y, y), (y, z)]
>>> list(orbit_representatives(edges)) == edges[:2]
True
>>> is_loop = OrbitMap([((x, x), True)], default=False)
>>> is_loop[z, z], is_loop[x, y], len(is_loop)
(True, False, 1)
>>> list(is_loop) == [(x, x)]
True
>>> is_loop[y, y] = False
>>> len(is_loop), is_loop[x, x]
(0, False)

```

Iteration yields one representative key per explicit rule in insertion order. Use `reversed(table)` for the opposite order and `table.items()` for key and result pairs. Replacing a rule updates its representative in place. Assigning the default removes that rule. Membership, iteration and length count only explicit rules, even with a default. Lookups and iteration produce independent copies of stored containers.

## Deeply nested data

Build a deep value in a loop. Here each pair of layers binds `x` and hides `private`. The free `y` at the centre is replaced by `x`. The result must distinguish this newly inserted free name from the occurrence bound by the innermost abstraction.

```pycon
>>> from nominal_sets import Abs, Name, Nom, alpha_eq, alpha_key, substitute, support
>>> x, y, private, z = (Name(s) for s in "xyaz")
>>> def nest(parameter, argument):
...     body = (parameter, argument)
...     for _ in range(1000):
...         body = Abs(parameter, Nom((private,), body))
...     return body
...
>>> source = nest(x, y)
>>> result = substitute(source, y, x)
>>> support(source) == {y} and support(result) == {x}
True
>>> alpha_eq(result, nest(z, x))
True
>>> index = {alpha_key(result): "found"}
>>> index[alpha_key(nest(z, x))]
'found'

```

Using `z` in the reference tree makes capture visible. If the inserted `x` became bound, the support check and the comparison would both fail. This example also checks a dictionary lookup. A traversal can succeed and still produce a key too deeply nested for Python to compare. The library records each distinct part in a shallow row. Rows refer to their children by number and retain constructor types, dictionary keys and binding distances. Treat the encoding as private.

The library keeps unfinished visits on an explicit stack. It restores the previous meaning of a shadowed name before moving to the next field. It never raises the interpreter's recursion limit. To run the related properties, see [testing deep structures](PROPERTIES.md#testing-deep-structures). For examples in a language, see [untyped substitution](PROGRAMS.md#untyped-lambda-calculus) and [System F](SYSTEM_F.md#deep-expressions).

## Annotate and inspect a binder

Suppose an annotation mentions `x`. Should the parameter of a function bind that use? Put the annotation **beside** the abstraction for an outside reference, or **inside** its body for a local one.

```pycon
>>> from dataclasses import dataclass
>>> from nominal_sets import Abs, Name, Nom, support
>>> @dataclass(frozen=True)
... class Annotated:
...     term: object
...     note: Name
...
>>> x = Name("x")
>>> outside = Annotated(Abs(x, x), x)
>>> inside = Abs(x, Annotated(x, x))
>>> support(outside) == {x}, support(inside) == set()
(True, True)

```

This choice of scope also works for `Nom`. You can extend ordinary frozen records with more fields. The five types with special binding rules, `Name`, `Abs`, `Nom`, [`Index` and `Scope`](NO_LF.md#change-the-context), reject subclasses. The library would otherwise have to guess what to bind in the extra fields.

**Inspecting a binder with `match`.** Match its kind, then open it once. The parameter is fresh and the body already uses that fresh parameter. Adding the original `x` from outside now leaves it free.

```pycon
>>> match outside.term:
...     case Abs() as term:
...         parameter, body = term.open()
...         result = Abs(parameter, (body, x))
...
>>> parameter is body, parameter is x, support(result) == {x}
(True, False, True)
>>> result == outside.term.map(lambda body: (body, x))
True
>>> match Nom([x], x):
...     case Nom() as scope:
...         names, body = scope.open()
...
>>> names == (body,), body is not x
(True, True)

```

Positional patterns such as `case Abs(parameter, body):` and `case Nom(names, body):` raise `TypeError`. They would expose the stored names and risk capturing `x`. Keep the parts from a single call to `open()` together. Each new call generates different names. If you only need to change the body, `map` handles opening and rebinding for you.

## Data model and limits

**Which objects can I traverse?** `Permutation` and `OrbitMap` operate on data. For the names a permutation moves, use `frozenset(p.mapping)`. For the explicit cases of an orbit table, use `list(table.items())`. That list omits the default and the choice of sort.

- Use finite, acyclic structures built from `Name`, `Abs`, `Nom`, built-in tuples and lists, string-keyed dictionaries, plain frozen dataclasses, `None`, strings, bytes, booleans and numeric primitives. For a named tuple, convert to a plain tuple or use a frozen dataclass before traversing its fields. NaN is excluded. Scalar types are significant, so `True` and `1` have different structural keys.
- Use plain dataclass fields with `init=True`. Two records must have the same class, even if their classes compare equal. All stored fields participate in nominal comparison. The library rebuilds each record by passing every field to its constructor by keyword. This includes keyword-only fields. The constructor must retain those exact objects. Avoid `InitVar`, hidden state and side effects. Use a pure variable recogniser that identifies leaf variables. The library can reuse its work on a shared subtree in the same scope.
- Treat inputs as immutable. A result can reuse a container in more than one place. Treat sharing as incidental and copy individual entries before editing them separately. To represent graph edges, share `Name` objects. Sets, arbitrary dictionary keys and cyclic object graphs are outside this version’s traversal. A shared subtree can occur in different binding environments and may be visited once per occurrence. Large expanded trees can consume substantial time and memory.
- Use `alpha_eq` and `alpha_key` for deeply nested lists, tuples and your own records. Native Python equality, display, copying and serialisation of arbitrary data have their own recursion limits. The diagnostic representations of binders and package syntax abbreviate deep contents with `...`.
- Pure functions support permutation through their calling interface. Structural operations require [explicit information](FUNCTIONS.md) about their dependencies. Names are identity tokens, independent of Python variable spellings. Code under a binder should behave consistently when fresh names are renamed. Use hints for presentation only.
- Bound occurrences are identified by lexical depth and order of first occurrence within their scope. The solver numbers free names separately. Equal shapes determine a partial bijection on free names, which is completed to cycles. This avoids searching through possible permutations.
- Names have local identity within a process. Copying preserves them. Unpickling creates fresh identities and preserves sharing within that load. To reload a permutation with its original relationships intact, store it together with the names it acts on. Structural keys are for in-memory use.

## Sources and code

* [Murdoch J. Gabbay, *Foundations of nominal techniques*](https://doi.org/10.2178/bsl/1305810911) develops support in §2.4 and abstraction in §3. The [route experiment](../examples/README.md#route) uses that abstraction to fill two stops at once.
* The [public API](../src/nominal_sets/__init__.py) brings together [names and binders](../src/nominal_sets/_core.py), [substitution and matching](../src/nominal_sets/_tree.py) and [orbit tables](../src/nominal_sets/_orbit.py). See the [Haskell comparison](COMPARISON.md) for the correspondence with [Gabbay’s `nom`](https://github.com/bellissimogiorno/nominal).
* [N. G. de Bruijn’s paper on nameless variables](https://doi.org/10.1016/1385-7258(72)90034-0) describes how to identify a binder by counting back from a variable. The [Python conversion](../src/nominal_sets/debruijn.py) follows [No’s convention](NO_LF.md) of counting from zero.

---

[Guide index](README.md) · [All short exercises](../examples/README.md#choose-a-script) · [Project home](../README.md)
