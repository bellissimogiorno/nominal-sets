# System F

**A function returns whatever you give it. What happens if you give it the function itself?**

If you give it 7, you get back 7. Give it the word `"hello"` and you get back `"hello"`. A function is a value too. You should get back the very function you supplied, ready to use again.

**System F** is a small language in which you can ask for a particular kind of input before supplying the input itself. This adds an interesting step to our puzzle. If the input is a function, which type do we choose? We will try skipping this step to see why it matters.

[Guided experiment](../examples/README.md#system_f) · [Script](../examples/system_f.py) · [Implementation](../src/nominal_sets/system_f.py) · [Property tests](../src/nominal_sets/properties/system_f.py) · [Sources](#porting-notes)

Run `python3 -m examples system_f --shell` beside `pyproject.toml`. On Windows, replace `python3` with `py -3`. No installation is needed. Watch the `Type step` choose the type and the `Term step` return the identity. The [script](../examples/system_f.py) also shows why skipping the type step fails, then computes 2 + 3 using functions to represent numbers. Look for `Decoded as 5`.

At `>>>`, work through the examples in order or start at [Church numerals](#church-numerals). With [the library installed](../examples/README.md#install-for-your-own-programs), a fresh Python prompt also works. For a quick reference, see [the reduction rules](#reading-a-reduction) and the [Haskell names](#porting-notes).

## Polymorphic identity and application

Start with the Python version. A function that always returns its input is called the **identity**. Try predicting what the last line does.

```pycon
>>> def same(value):
...     return value
...
>>> same(7), same("hello")
(7, 'hello')
>>> same(same) is same
True
>>> same(same)(7)
7

```

Now build the function as data so we can inspect each step. Call it `identity_term` to distinguish it from the script’s ordinary Python function `identity`. A **polymorphic** function can work at many types. Here the caller makes two choices, in order.

| In the printed program | Choice | Builder |
|---|---|---|
| `ΛX.` | Choose a type and call it `X`. | `tlam` |
| `λx:X.` | Supply a value `x` of that type. | `lam` |
| final `x` | Return that value. | Reuse the variable supplied by `lam`. |

The Python variables `a` and `x` below stand for the type and the value. A program written in this form is called a **term**. Each builder gives its Python function a fresh variable to use when assembling the body. The library uses `Abs` to link each parameter to its uses.

```pycon
>>> from nominal_sets import system_f as f
>>> identity_term = f.tlam("X", lambda a: f.lam("x", a, lambda x: x))
>>> print(f.pretty(identity_term))
ΛX. λx:X. x
>>> print(f.pretty(f.type_of(identity_term)))
∀X. X → X
>>> transform = f.tall("X", lambda a: f.Arrow(a, a))
>>> f.check(identity_term, transform)
>>> identity_term == f.tlam("A", lambda a: f.lam("y", a, lambda y: y))
True

```

Read `ΛX. λx:X. x` as “choose a type X, take a value x of that type and return x”. Its type `∀X. X → X` says that this works for every X. `type_of` finds that type, and `check` returns silently when the supplied type agrees. The last comparison shows that changing the parameter names leaves the function the same.

Could a program have the right type but return the wrong input? Keep a type `A` fixed and build two functions. One returns its parameter. The other ignores its parameter and reads an outside variable whose name also looks like `x`.

```pycon
>>> a = f.tvar("A")
>>> outside = f.var("x", a)
>>> local = f.lam("x", a, lambda v: v)
>>> ignored = f.lam("x", a, lambda v: outside)
>>> f.pretty(local), f.pretty(ignored)
('λx:A. x', 'λx:A. x1')
>>> f.type_of(local) == f.type_of(ignored), local == ignored
(True, False)

```

The printer adds a digit so you can see the two different variables. Both functions take an `A` and return an `A`. Comparing the terms themselves catches the different source of the answer.

The builders `tlam`, `lam` and `tall` produce different kinds of records. `TLam` introduces a type parameter, `Lam` introduces a value parameter and `All` means “for every” in a type. A type variable and a term variable belong to different sorts. Every term variable carries its type in an ordinary dataclass field. Substituting a type in a term also substitutes in these fields. Comparing types ignores the spelling of bound variables and respects free identities.

### Term and type applications

Back to the opening puzzle. The value we plan to give the identity is itself the identity. We already named its type `transform`. So first fill the type slot with `transform` using `TApp`. Then supply the value using `App`. A plain call skips the type slot and fails the type check.

In the printed trace, square brackets mean “choose a type” and a space between expressions means “supply a value”. `reductions` shows the starting program and then one line per step.

```pycon
>>> f.typeable(f.App(identity_term, identity_term))
False
>>> term = f.App(f.TApp(identity_term, transform), identity_term)
>>> for step in f.reductions(term):
...     f.check(step, transform)
...     print(f.pretty(step))
...
(ΛX. λx:X. x)[∀X. X → X] (ΛX. λx:X. x)
(λx:(∀X. X → X). x) (ΛX. λx:X. x)
ΛX. λx:X. x
>>> selfapp = f.lam("x", transform, lambda x: f.App(f.TApp(x, transform), x))
>>> f.normalise(f.App(selfapp, identity_term)) == identity_term
True

```

After the first step, the function takes an input of type `∀X. X → X`. After the second, only the identity is left. `selfapp` packages the same two steps into a function that accepts any input of type `transform`.

### Reading a reduction

If you jumped here, start at [Polymorphic identity and application](#polymorphic-identity-and-application) to import `f` and build `identity_term`.

A **redex** is a part of an expression that is ready to take one step. We call that step a **reduction**. There are two ways an application can be ready.

| Form | What one step does |
|---|---|
| `(λx:A. t) u` | Substitute the term `u` for the parameter `x` in `t`, avoiding capture. |
| `(ΛX. t)[B]` | Substitute the type `B` for `X` throughout `t`, including type annotations. |

A **normal form** has no steps left anywhere. To reach it, the normaliser tries the whole application first. If that fails, it looks inside the function. A term argument waits until the function has no step left. A type argument has no steps of its own. The search also visits the bodies of both kinds of abstraction, so even a function waiting for an argument may contain a redex.

Here `k` is a free variable. The only work left is inside its argument. Watch the first step expose an ordinary lambda and the second step apply it.

```pycon
>>> a = f.tvar("A")
>>> k, u = f.var("k", f.Arrow(a, a)), f.var("u", a)
>>> expr = f.App(k, f.App(f.TApp(identity_term, a), u))
>>> for state in f.reductions(expr, max_steps=2):
...     print(f.pretty(state), f.is_normal(state))
...
k ((ΛX. λx:X. x)[A] u) False
k ((λx:A. x) u) False
k u True

```

`is_normal` answers a question about syntax. For instance, the direct call `f.App(identity_term, identity_term)` has a type abstraction where a term abstraction would be needed. No rule applies, yet the expression fails type checking.

```pycon
>>> bad = f.App(identity_term, identity_term)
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

**Can we add 2 and 3 using only functions?** First think of the number 3 as an instruction to repeat a step three times. With the step “double” and a starting value of 1, the answers are 2, 4 and 8. With the step “add one” and a starting value of 0, they are 1, 2 and 3.

A function that repeats a supplied step a fixed number of times is called a **Church numeral**. In the output below, `X` is the type of the starting value, `s` is the step and `z` is the starting value. Count the calls to `s` after the last dot.

```pycon
>>> from nominal_sets import system_f as f
>>> three = f.church(3)
>>> f.check(three, f.nat)
>>> print(f.pretty(f.type_of(three)))
∀X. (X → X) → X → X
>>> print(f.pretty(f.normalise(three)))
ΛX. λs:X → X. λz:X. s (s (s z))

```

For addition, take the **numerals themselves** as the things we step through. Their type is `f.nat`. Use `f.suc`, the function that adds one, as the step. Start at three. The numeral two calls the step twice, taking us to four and then five. This is what the [addition example](../examples/system_f.py) builds.

```pycon
>>> twice = f.TApp(f.church(2), f.nat)
>>> add_two = f.App(twice, f.suc)
>>> two_plus_three = f.App(add_two, three)
>>> f.decode_church(two_plus_three)
5
>>> three_plus_two = f.App(f.App(f.TApp(three, f.nat), f.suc), f.church(2))
>>> f.decode_church(three_plus_two)
5
>>> two_plus_three == three_plus_two
False
>>> two_plus_three.argument == three, three_plus_two.argument == f.church(2)
(True, True)
>>> f.decode_church(f.App(add_two, f.zero))
2

```

Both calculations give 5. Why is the next answer `False`? In `f.App(function, argument)`, the last argument is the input to the call. Here it is the starting numeral. We supplied three to the first program and two to the second. The programs are different even though we cannot tell them apart by counting the final steps.

Try replacing `f.suc` with a function that returns its input unchanged. It should leave the seed at three even when called twice. `decode_church` observes the numeral by applying it to fresh variables and counting the resulting calls. A free variable with the correct type can still fail to give a readable numeral.

```pycon
>>> unchanged = f.lam("n", f.nat, lambda n: n)
>>> f.decode_church(f.App(f.App(twice, unchanged), three))
3

```

## Porting notes

The program follows Murdoch J. Gabbay’s [SystemF.hs](https://github.com/bellissimogiorno/nominal/blob/master/src/Language/Nominal/Examples/SystemF.hs). Jean-Yves Girard’s [*Proofs and Types*, §11.1](https://www.paultaylor.eu/stable/prot.pdf#page=89), translated by Paul Taylor and Yves Lafont, gives the typing rules. The [next page](https://www.paultaylor.eu/stable/prot.pdf#page=90) completes the rule for type application and gives its reduction. The Python evaluator chooses which function call to reduce first.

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

---

[Guide index](README.md) · [All short exercises](../examples/README.md#choose-a-script) · [Project home](../README.md)
