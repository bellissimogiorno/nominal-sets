# Queries over infinitely many names

**Can I give you a badge marked “guest”?** At the registration desk we have set aside two particular badges, one marked “guest” and one marked “admin”. The printer can make as many more as we need.

If I pick up the reserved guest badge, the answer is **no**. If I print a second guest badge, the answer is **yes**. The reservation applies to the physical badge. Two badges can have identical text and still be different objects.

How many cases do we need to check to describe *all* the available badges, including the ones we have yet to print?

| Which badge? | Available? |
|---|---|
| The reserved guest badge | No |
| The reserved admin badge | No |
| Any other badge | Yes |

The third row covers infinitely many possibilities. All those badges pass exactly the same test, so one example represents the whole row.

[Guided experiment](../examples/README.md#logic) · [Script](../examples/logic.py) · [Implementation](../src/nominal_sets/logic.py) · [Property tests](../src/nominal_sets/properties/logic.py) · [Sources](#scope-and-sources)

Run `python3 -m examples logic --shell` beside `pyproject.toml`. On Windows, use `py -3` instead of `python3`. Keep the prompt open. Use a `Name` for each badge and give it a label for printing. Calling `Name("guest")` twice creates two identities.

```pycon
>>> from nominal_sets import Name, closure, supported, support
>>> from nominal_sets.logic import answers, exists, forall, for_fresh
>>> guest_badge, admin_badge = Name("guest"), Name("admin")
>>> booked = (guest_badge, admin_badge)
>>> free = closure(lambda taken, x: x not in taken, booked)
>>> free(guest_badge), free(admin_badge), free(Name("guest"))
(False, False, True)
>>> support(free) == {guest_badge, admin_badge}
True

```

A yes-or-no test like `free` is called a **predicate**. Read the `closure` line as “remember `booked` as `taken`, then check each badge `x` against it”. The two identities the predicate needs to remember form its **support**. A badge distinct from both is **fresh** for this test.

Now ask three questions about all possible badges. Is *every* badge available? Is *at least one* available? Is *every fresh* badge available?

```pycon
>>> forall(free), exists(free), for_fresh(free)
(False, True, True)
>>> allowed = answers(free)
>>> allowed.cofinite, allowed.exceptions == {guest_badge, admin_badge}
(True, True)
>>> guest_badge in allowed, Name("guest") in allowed
(False, True)
>>> free(allowed.witness())
True

```

`forall` fails on either reserved badge. `exists` succeeds because we can print another. `for_fresh` succeeds because *every* badge outside the reserved pair passes.

`answers` returns the entire set of available badges in a compact form. The set is **cofinite**, meaning that only finitely many badges are excluded. `exceptions` lists those exclusions. A `witness` is one available badge.

Notice when we made the new badge in `Name("guest") in allowed`. Even though `allowed` was computed **before** we created that badge, the membership test still works.

## What makes the calculation finite?

Swap two unreserved badges. The reserved pair stays put and the test still gives the same answer. This reasoning depends on the test using identity. A rule that looked at the printed labels or at creation order would need a different argument.

In general, let $S$ be a finite supporting set for the predicate. A **sort** is a category of names, such as badges or rooms. Exchanging two names of the query sort outside $S$ fixes the predicate. Since a Boolean result contains no names to exchange, those two inputs must give the same result. This leaves at most one test per member of $S$ of that sort, plus one test for **all other names**.

* `answers(p)` probes these cases. The fresh answer is the default. Only names with a different answer appear in `exceptions`.
* `exists(p)` and `forall(p)` stop at the first witness and first counterexample respectively.
* `for_fresh(p)` implements the fresh-name quantifier И (read “new”). One fresh probe decides whether the predicate holds for all but finitely many names. The first example shows why this differs from `forall`.

The names above have the default sort, `"default"`. To use a different sort, create names with `Name("guest", sort="badge")` and pass `sort="badge"` to the query as well. The result of `answers` includes only names of the queried sort.

## Finite results and explicit support

Use the session with [the two reserved badges](#queries-over-infinitely-many-names) so `guest_badge` and `admin_badge` still refer to the original pair.

Now reverse the question. **Which badges are taken?** This time use `supported` to declare explicitly which names the predicate depends on. We expect the same two exceptions as before, but the default answer for other badges is now `False`.

```pycon
>>> taken = supported(lambda x: x in booked, guest_badge, admin_badge)
>>> blocked = answers(taken)
>>> blocked.cofinite, blocked.exceptions == {guest_badge, admin_badge}
(False, True)
>>> blocked.witness() in booked
True
>>> exists(taken), for_fresh(taken)
(True, False)
>>> bool(answers(taken, sort="room"))
False

```

Here the exceptions are precisely the badges that *pass* the test. The last line asks about names of sort `"room"`. Neither reserved badge has that sort, so the set of solutions is empty.

For a finite answer, `witness()` selects an arbitrary member or returns `None` if empty. Do not rely on which member is selected. For a cofinite answer, it allocates a fresh member. The result is an ordinary Python record with an unordered `frozenset` of exceptions. This puts it outside the package's structural traversals such as `support` and `swap`. To use membership in another nominal predicate, declare the exceptions as its support.

```pycon
>>> eligible = supported(lambda x: x in allowed, *allowed.exceptions)
>>> answers(eligible) == allowed
True

```

**What if I forget to declare a name?** Here is a deliberately incorrect declaration. The function can see both reservations, but we only tell the search about `guest_badge`.

```pycon
>>> incomplete = supported(lambda x: x not in booked, guest_badge)
>>> incomplete(admin_badge), admin_badge in answers(incomplete)
(False, True)
>>> corrected = supported(lambda x: x not in booked, guest_badge, admin_badge)
>>> answers(corrected) == allowed
True

```

On a direct call, `incomplete` correctly rejects `admin_badge`. The search misses that case and assigns it the default answer. Declaring extra names costs additional checks for `answers`, but omitting one can change the result. With `closure` in the opening example, the library can collect both names from the data we give it. We are still responsible for any dependencies hidden in the Python code. See [declaring a function’s support](FUNCTIONS.md#declare-support-for-an-existing-closure) for more on that promise.

## Why the order of quantifiers matters

Forget the reservations for a moment. Suppose we each choose a badge. You win if the badges differ.

* I choose first. Can you always win? Yes. Just print a new badge.
* You choose first. Can you pick one that guarantees a win? No. I can choose the very same one.

`equivariant` declares that the test depends on no particular badge in advance. That is true for the whole game. For the second choice, the test must remember the first badge. The `x` after the comma in `supported(..., x)` tells the search to try that badge too.

```pycon
>>> from nominal_sets import equivariant, supported
>>> from nominal_sets.logic import exists, forall
>>> def distinct_from(x):
...     return supported(lambda y: x != y, x)
...
>>> forall(equivariant(lambda x: exists(distinct_from(x))))
True
>>> exists(equivariant(lambda y: forall(distinct_from(y))))
False

```

In the first expression, `exists` can choose a different badge for every first move. In the second, `forall` must try matching the badge just chosen. Trying only two independently fresh badges would miss that losing move.

## Scope and sources

This procedure assumes pure, terminating Boolean predicates and a sound finite support. It handles an infinite set of names with equality. Adding an order or arithmetic would change the symmetries and invalidate this argument. Nested quantifiers can multiply the number of probes.

* **Why can `answers` store just the exceptions?** In his Cambridge thesis [*A Theory of Inductive Definitions with α-Equivalence*, §9.4, Corollary 9.4.4](https://gabbay.org.uk/papers/theida.pdf#page=41), Murdoch J. Gabbay shows that a finitely supported set of atoms is finite or cofinite. In the first example, the two reserved badges are exactly the finite complement of the available ones.
* **Why does `for_fresh` make just one call?** In [*Foundations of nominal techniques*](https://doi.org/10.2178/bsl/1305810911), Gabbay defines the fresh-name quantifier И in [Definition 6.1](https://gabbay.org.uk/papers/fountl.pdf#page=25) and proves its some/any property in [Theorem 6.5](https://gabbay.org.uk/papers/fountl.pdf#page=26). For a finitely supported predicate, truth at some fresh name, truth at every fresh name and truth at all but finitely many names coincide.
* **How does this relate to programming with infinite sets?** Eryk Kopczyński and Szymon Toruńczyk’s [*LOIS: Syntax and Semantics*](https://doi.org/10.1145/3009837.3009876) ([POPL 2017 abstract](https://popl17.sigplan.org/details/POPL-2017-papers/3/LOIS-syntax-and-semantics)) studies computing with definable infinite sets using formulas and solvers. This example specialises the idea to a unary query over equality atoms. It needs no external solver.

In the July 2025 edition of *Slightly Infinite Sets*, [Example 24, p. 52](https://www.mimuw.edu.pl/~bojan/papers/notes-July3.pdf#page=58) gives a swap argument for the finite or cofinite split. [Example 88, p. 184](https://www.mimuw.edu.pl/~bojan/papers/notes-July3.pdf#page=190) counts the two fixed IDs and one fresh case used here. Its extension to pairs explains the [shift search](SLIGHTLY_INFINITE.md#why-the-search-stops).

With the test extra, `python -m nominal_sets.properties logic -v` includes a check against finite truth tables for binary relations. That model has two extra names so it can represent both equal and unequal arguments outside the support.

---

[Guide index](README.md) · [All short exercises](../examples/README.md#choose-a-script) · [Project home](../README.md)
