# Queries over infinitely many names

Two badges are reserved. Can we describe every badge still available without listing infinitely many names?

[Guided experiment](examples/README.md#logic) · [Script](examples/logic.py) · [Implementation](src/nominal_sets/logic.py) · [Property tests](src/nominal_sets/properties/logic.py) · [Sources](#scope-and-sources)

Run `python -m examples logic` beside `pyproject.toml`. Compare `Is every name available? False` with `Is every fresh name available? True`. A fresh badge means one distinct from the two reserved ones.

Try the same query in one Python session. `closure` lets the test remember the reserved pair. The three questions ask whether all badges, at least one badge, and every fresh badge are available.

```pycon
>>> from nominal_sets import Name, closure, supported, equivariant
>>> from nominal_sets.logic import answers, exists, forall, for_fresh
>>> guest, admin = Name("guest"), Name("admin")
>>> reserved = (guest, admin)
>>> available = closure(lambda taken, x: x not in taken, reserved)
>>> forall(available), exists(available), for_fresh(available)
(False, True, True)
>>> allowed = answers(available)
>>> allowed.cofinite, allowed.exceptions == {guest, admin}
(True, True)
>>> guest in allowed, Name("guest") in allowed
(False, True)
>>> available(allowed.witness())
True

```

`(False, True, True)` says that the reserved badges disprove “all”, while every fresh name is available. The set is **cofinite**, meaning that only finitely many names are excluded. `exceptions` lists those exclusions. A `witness` is one available badge.

Every call to `Name("guest")` makes a distinct badge. The text printed on two badges can be the same. The predicate compares identities. It would be unsound to compare hints, serial numbers or creation order.

## What makes the calculation finite?

Let $S$ be a finite supporting set for the predicate. Exchanging two names of the query sort outside $S$ fixes the predicate. Since a Boolean result contains no names to exchange, those two inputs must give the same result. This leaves at most one test per member of $S$ of that sort, plus one test for **all other names**.

* `answers(p)` probes these cases. The fresh answer is the default. Only names with a different answer appear in `exceptions`.
* `exists(p)` and `forall(p)` stop at the first witness and first counterexample respectively.
* `for_fresh(p)` implements the fresh-name quantifier И (read “new”). One fresh probe decides whether the predicate holds for all but finitely many names. The first example shows why this differs from `forall`.

The default sort is `"default"`. Pass `sort="badge"` to any of the four operations to range over the names of that sort. A name of a different sort never belongs to the result.

## Finite results and explicit support

Use the session with [the two reserved badges](#queries-over-infinitely-many-names) so `guest` and `admin` still refer to the original pair.

Give `supported` the names on which the predicate can depend. Extra names cost a probe and do not change the answer. Omitting a dependency can give a wrong answer. Declaring a predicate `equivariant` claims that its support is empty. For reusable code, `closure` makes the environment explicit and lets the library collect names from its data.

```pycon
>>> taken = supported(lambda x: x in reserved, guest, admin)
>>> blocked = answers(taken)
>>> blocked.cofinite, blocked.exceptions == {guest, admin}
(False, True)
>>> blocked.witness() in reserved
True
>>> exists(taken), for_fresh(taken)
(True, False)
>>> bool(answers(taken, sort="room"))
False

```

For a finite answer, `witness()` selects an arbitrary member or returns `None` if empty. Do not rely on which member is selected. For a cofinite answer, it allocates a fresh member. The result is an ordinary Python record with an unordered `frozenset` of exceptions. This puts it outside the package's structural traversals such as `support` and `swap`. To use membership in another nominal predicate, declare the exceptions as its support.

```pycon
>>> eligible = supported(lambda x: x in allowed, *allowed.exceptions)
>>> answers(eligible) == allowed
True

```

## Why the order of quantifiers matters

Every name has a distinct neighbour. No single name is distinct from every name. The outer predicate in each sentence is equivariant. The *inner* predicate depends on the current value of the outer variable, including when that value is fresh.

```pycon
>>> from nominal_sets import equivariant, supported
>>> from nominal_sets.logic import exists, forall
>>> def different(x):
...     return supported(lambda y: x != y, x)
...
>>> forall(equivariant(lambda x: exists(different(x))))
True
>>> exists(equivariant(lambda y: forall(different(y))))
False

```

For the second sentence the inner universal must try the exceptional case `y == x`. Two independently fresh probes would always differ and give the wrong result.

## Scope and sources

This procedure assumes pure, terminating Boolean predicates and a sound finite support. It handles an infinite set of names with equality. Adding an order or arithmetic would change the symmetries and invalidate this argument. Nested quantifiers can multiply the number of probes.

* **Why can `answers` store just the exceptions?** In his Cambridge thesis [*A Theory of Inductive Definitions with α-Equivalence*, §9.4, Corollary 9.4.4](https://gabbay.org.uk/papers/theida.pdf#page=41), Murdoch J. Gabbay shows that a finitely supported set of atoms is finite or cofinite. In the first example, the two reserved badges are exactly the finite complement of the available ones.
* **Why does `for_fresh` make just one call?** In [*Foundations of nominal techniques*](https://doi.org/10.2178/bsl/1305810911), Gabbay defines the fresh-name quantifier И in [Definition 6.1](https://gabbay.org.uk/papers/fountl.pdf#page=25) and proves its some/any property in [Theorem 6.5](https://gabbay.org.uk/papers/fountl.pdf#page=26). For a finitely supported predicate, truth at some fresh name, truth at every fresh name and truth at all but finitely many names coincide.
* **How does this relate to programming with infinite sets?** Eryk Kopczyński and Szymon Toruńczyk’s [*LOIS: Syntax and Semantics*](https://doi.org/10.1145/3009837.3009876) ([POPL 2017 abstract](https://popl17.sigplan.org/details/POPL-2017-papers/3/LOIS-syntax-and-semantics)) studies computing with definable infinite sets using formulas and solvers. This example specialises the idea to a unary query over equality atoms. It needs no external solver.

In the July 2025 edition of *Slightly Infinite Sets*, [Example 24, p. 52](https://www.mimuw.edu.pl/~bojan/papers/notes-July3.pdf#page=58) gives a swap argument for the finite or cofinite split. [Example 88, p. 184](https://www.mimuw.edu.pl/~bojan/papers/notes-July3.pdf#page=190) counts the two fixed IDs and one fresh case used here. Its extension to pairs explains the [shift search](SLIGHTLY_INFINITE.md#why-the-search-stops).

With the test extra, `python -m nominal_sets.properties logic -v` includes a check against finite truth tables for binary relations. That model has two extra names so it can represent both equal and unequal arguments outside the support.
