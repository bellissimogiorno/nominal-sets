# System F

[Guided experiment](examples/README.md#system_f) · [Script](examples/system_f.py) · [Implementation](src/nominal_sets/system_f.py) · [Property tests](src/nominal_sets/properties/system_f.py) · [Sources](#porting-notes)

The program follows Murdoch J. Gabbay’s [SystemF.hs](https://github.com/bellissimogiorno/nominal/blob/master/src/Language/Nominal/Examples/SystemF.hs). Jean-Yves Girard’s [*Proofs and Types*, §11.1](https://www.paultaylor.eu/stable/prot.pdf#page=89), translated by Paul Taylor and Yves Lafont, gives the typing rules. The [next page](https://www.paultaylor.eu/stable/prot.pdf#page=90) completes the rule for type application and gives its reduction. The Python evaluator chooses which function call to reduce first.

Can a function that returns its input take itself as that input? In **System F**, a function can take a type as well as a value. The identity function works at any type. To apply it to itself, first choose the type of the identity function, then supply the function.

Run `python -m examples system_f` beside `pyproject.toml`. Watch the `Type step` choose the type and the `Term step` return the identity. The [script](examples/system_f.py) also shows why skipping the type step fails, then computes 2 + 3 using functions to represent numbers. Look for `Decoded as 5`.

With [the library installed](examples/README.md#install-for-your-own-programs), work through this guide in one Python session or start at [Church numerals](#church-numerals). For a quick reference, see [the reduction rules](#reading-a-reduction) and the [Haskell names](#porting-notes).

## Polymorphic identity and application

Build an identity function in two layers. The outer `tlam` introduces a type `X`. The inner `lam` introduces a value `x` of that type and returns it. Each builder passes a fresh variable to the Python function that constructs the body.

```pycon
>>> from nominal_sets import system_f as f
>>> identity = f.tlam("X", lambda a: f.lam("x", a, lambda x: x))
>>> print(f.pretty(identity))
ΛX. λx:X. x
>>> print(f.pretty(f.type_of(identity)))
∀X. X → X
>>> transform = f.tall("X", lambda a: f.Arrow(a, a))
>>> f.check(identity, transform)
>>> identity == f.tlam("A", lambda a: f.lam("y", a, lambda y: y))
True

```

Read `ΛX. λx:X. x` as “choose a type X, take a value x of that type and return x”. Its type `∀X. X → X` says that this works for every X. `type_of` finds that type, and `check` returns silently when the supplied type agrees. The last comparison shows that changing the parameter names leaves the function the same.

The corresponding syntax nodes are `TLam` for the type parameter, `Lam` for the value parameter and `All` for the “for every” in a type. A type variable and a term variable belong to different sorts. Every term variable carries its type in an ordinary dataclass field. Substituting a type in a term also substitutes in these fields. Comparing types ignores the spelling of bound variables and respects free identities.

### Term and type applications

The expression `id id` is ill-typed here. First instantiate the function at the polymorphic type of its argument. The first step below substitutes a type. The second step substitutes a term.

```pycon
>>> f.typeable(f.App(identity, identity))
False
>>> term = f.App(f.TApp(identity, transform), identity)
>>> for step in f.reductions(term):
...     f.check(step, transform)
...     print(f.pretty(step))
...
(ΛX. λx:X. x)[∀X. X → X] (ΛX. λx:X. x)
(λx:(∀X. X → X). x) (ΛX. λx:X. x)
ΛX. λx:X. x
>>> selfapp = f.lam("x", transform, lambda x: f.App(f.TApp(x, transform), x))
>>> f.normalise(f.App(selfapp, identity)) == identity
True

```

### Reading a reduction

A **redex** is a subexpression ready to reduce. There are two ways an application can be ready.

| Form | What one step does |
|---|---|
| `(λx:A. t) u` | Substitute the term `u` for the parameter `x` in `t`, avoiding capture. |
| `(ΛX. t)[B]` | Substitute the type `B` for `X` throughout `t`, including type annotations. |

The normaliser tries the whole application first. If that fails, it looks inside the function. A term argument waits until the function has no step left. A type argument has no steps of its own. The search also visits the bodies of both kinds of abstraction, so even a function waiting for an argument may contain a redex.

Here `k` is a free variable. The only work left is inside its argument. Watch the first step expose an ordinary lambda and the second step apply it.

```pycon
>>> a = f.tvar("A")
>>> k, u = f.var("k", f.Arrow(a, a)), f.var("u", a)
>>> expr = f.App(k, f.App(f.TApp(identity, a), u))
>>> for state in f.reductions(expr, max_steps=2):
...     print(f.pretty(state), f.is_normal(state))
...
k ((ΛX. λx:X. x)[A] u) False
k ((λx:A. x) u) False
k u True

```

`is_normal` answers a question about syntax. For instance, `id id` has a type abstraction where a term abstraction would be needed. No rule applies, yet the expression fails type checking.

```pycon
>>> bad = f.App(identity, identity)
>>> f.is_normal(bad), f.typeable(bad), f.nf(bad)
(True, False, None)

```

| If you need to… | Use |
|---|---|
| Check a term or recover its type | `check(term, expected)` or `type_of(term)` raises `TypingError` on failure. |
| Inspect syntax without reducing | `is_normal(term)` searches for either kind of redex. |
| Observe each choice of redex | `reductions(term)` checks on first iteration and yields the initial term and each successor. |
| Get the final term | `normalise(term)` raises on typing errors. `nf(term)` returns `None` for these errors. |

Use `max_steps=` with `reductions`, `normalise` or `nf` to limit the total number of term and type contractions. Reaching a normal form on the last permitted step succeeds. If another contraction is needed, each interface raises `StepLimitExceeded`. The default is unlimited. Full beta reduction can expand an expression substantially.

The syntax check walks an explicit stack of subterms. It can inspect the shapes of binder bodies without creating fresh copies. The reducer also searches inside the existing binder. A redex and its argument already lie in that scope. After contracting the redex with capture-avoiding substitution, it rebuilds the path back to the root, retaining the surrounding parameters.

Parentheses in `pretty` show the expression receiving the type argument. In `(k x)[A]` the result of applying k to x is instantiated. In `k (x[A])` the argument is instantiated first.

## Deep expressions

When the same type occurs twice, you may reuse its Python object. The checker reuses the core operations for free names and comparison up to renaming. It can reuse the inferred type of a shared term in the same scope. Under a different binder the same name may have another meaning, so inference starts a separate table there. See [shared trees](DEPTH.md#when-a-small-object-represents-a-large-tree). Large error messages show a shortened preview. Calling `pretty` explicitly prints the whole expression, which can be much larger than its representation in memory.

Nesting and reduction count measure different things. This example needs one contraction inside 1,200 binders. Build from the inside out using a loop so the construction itself takes constant Python call depth.

```pycon
>>> from nominal_sets import Abs, system_f as f
>>> a = f.tvar("A")
>>> x = f.var("x", a)
>>> deep = f.App(f.lam("z", a, lambda z: z), x)
>>> for _ in range(1200):
...     deep = f.Lam(a, Abs(x.name, deep))
...
>>> result = f.normalise(deep, max_steps=1)
>>> f.is_normal(result), f.pretty(result).endswith("λx1199:A. x1199")
(True, True)
>>> f.pretty(f.type_of(result)).count("→")
1200

```

Here every declaration reuses the same token. The occurrence at the centre belongs to the innermost binder. The printer assigns distinct spellings to show that relationship. The checker remembers where each parameter was introduced. It can distinguish the two meanings of `A` in `λx:A. ΛA. x:A` and reject the term without copying the body each time it enters a type abstraction.

Type checking, substitution, redex search and printing keep their pending work on explicit stacks. Very large terms still require time and memory, and `max_steps` only limits contractions. A custom recursive handler passed to `typ_recurse` uses the caller's own Python stack. With the test extra installed, run `python -m nominal_sets.properties system_f.DeepSyntax -v` to vary the nesting of the two kinds of binder and the length of application chains.

## Church numerals

The natural number `n` applies a supplied function `n` times to its seed. The library supplies `nat`, `zero`, `suc` and `church(n)`. Use `normalise(church(1))` for the normal form of one. The [addition example](examples/system_f.py) chooses the numeral type itself for the type argument, iterating successor twice on three.

```pycon
>>> from nominal_sets import system_f as f
>>> three = f.church(3)
>>> f.check(three, f.nat)
>>> print(f.pretty(f.type_of(three)))
∀X. (X → X) → X → X
>>> print(f.pretty(f.normalise(three)))
ΛX. λs:X → X. λz:X. s (s (s z))
>>> two_plus_three = f.App(f.App(f.TApp(f.church(2), f.nat), f.suc), three)
>>> f.decode_church(two_plus_three)
5

```

## Porting notes

Girard writes Π where the Python printer uses ∀. The second encoding in [§11.5.1](https://www.paultaylor.eu/stable/prot.pdf#page=96) takes the step function before the seed, just like `church` above.

| Haskell | Python | Purpose |
|---|---|---|
| `TVar`, `:->`, `All` | `TVar`, `Arrow`, `All` | Type syntax |
| `Var`, `Lam`, `TLam` | `Var`, `Lam`, `TLam` | Terms, term abstraction and type abstraction |
| `@.`, `@:` | `App`, `TApp` | Application to a term or a type |
| `typRecurse` | `typ_recurse` | Inspect one layer of type syntax, opening quantifiers fresh |
| `sub` | `substitute_type`, `substitute_term` | Capture-avoiding substitution at the selected sort |
| `typeOf`, `typeOf'` | `try_type_of`, `type_of` | Return `None` or raise `TypingError` on failure |
| `nf`, `nf'` | `nf`, `normalise` | The same error conventions for full beta normalisation |
| `ppp` | `pretty` | Print unambiguous names and parentheses |

`type_of` permits open terms. Use `tvar("A")` and `var("x", a)` to make free variables. A term name must have one consistent type. Type abstraction cannot generalise a type variable that occurs free in the type of a free term variable. To require closed input, also check that `support(term)` is empty.

The normaliser checks the whole expression before reduction, including arguments the function discards. It performs full beta reduction and leaves eta-equivalent forms distinct.
