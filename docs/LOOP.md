# Which 2 stops the loop?

**What does `old_limit(3)` return?**

```python
def old_limit(N):
    p_N = 2
    return p_N
```

It returns **2**. Your 3 goes into `N`. The next line sets `p_N` to 2. In Python, `N` and `p_N` are two different names, so the last line returns the 2 and ignores your 3.

Now suppose we want to put two programs together. To keep their names apart, we decide to add `p_` to the front of each variable name in this one. So `N` becomes `p_N`, and the old `p_N` becomes `p_p_N`. Here is an attempt that misses one change.

```python
def new_limit(p_N):
    p_p_N = 2
    return p_N
```

**What does `new_limit(3)` return?** Start at `return p_N` and look upwards for that exact name. The line above it says `p_p_N`. Keep going. There is `p_N` in the first line, right where the number you supplied goes. So the answer is **3**.

The last line is identical in both functions. What changed is **where it gets its answer**. To keep returning the fixed number, the second function would need to say `return p_p_N`.

| What you give the function | `old_limit` returns | `new_limit` returns |
|---|---|---|
| 2 | 2, from the assignment | 2, from you |
| 3 | 2, from the assignment | 3, from you |

The first row is the trap. If you test only with 2, both functions give the expected answer. Which 2 did you get?

## What does this have to do with a loop?

For the inputs 2 and 3, the number the function returns tells a loop **which pass is the last**. The loop numbers its passes from zero. If the last pass is 2, it runs on passes 0, 1 and 2. That makes three passes.

Here is the whole job of the loop. Start with a value of 2 and double it on every pass. That starting value is the same in both versions. The choice we just saw affects only when the doubling stops.

Give both functions 3. The old one chooses pass 2 as the last. The new one chooses pass 3. Follow the two runs down the table.

| Pass number | Using `old_limit(3)` | Using `new_limit(3)` |
|---:|---|---|
| 0 | Double 2 to 4 | Double 2 to 4 |
| 1 | Double 4 to 8 | Double 4 to 8 |
| 2 | Double 8 to **16** and stop | Double 8 to 16 and continue |
| 3 | Already finished | Double 16 to **32** and stop |

After each doubling the loop asks **“Should I go round again?”** In Python we can write that question as `i < limit`, where `i` is the current pass number. On pass 2 the old version asks `2 < 2` and gets `False`. The new one asks `2 < 3` and gets `True`. That one extra doubling accounts for the entire difference.

## Try it

If you already see `>>>` after running the loop lesson, you are ready. To switch from another lesson, first leave Python with `exit()`. Use Python 3.10 or later. On Windows, replace `python3` with `py -3`. No installation or ONNX is needed.

In the handover, run `python3 try_it.py loop --shell` beside `START-HERE.txt`. In a source checkout, run this beside `pyproject.toml`, one level above `docs/`.

```sh
python3 -m examples loop --shell
```

The two opening functions are ready at the prompt. Try `old_limit(3), new_limit(3)`. Expect `(2, 3)`. Now replace both 3s with 2s. Can you see why that test would pass?

The [lesson](../examples/loop.py) also gives you three versions of the loop’s question, each represented as data so you can inspect it.

| At the prompt | What it represents | Where the limit comes from |
|---|---|---|
| `before` | Original, like `old_limit` | Fixed 2 |
| `renamed` | Correct edit, including `return p_p_N` | Fixed 2 |
| `captured` | Missed edit, like `new_limit` | Your input |

If you came from [Who manages whom?](ALIASES.md#where-did-this-example-come-from), these are the inputs from the ONNX report. Type each line at the loop prompt.

```python
run(before, 1), run(captured, 1)
run(before, 2), run(captured, 2)
run(renamed, 1)
```

Expect `(16, 8)`, then `(16, 16)`, then `16`. With input 1, the faulty version stops on pass 1 at 8. Input 2 hides the mistake. The correct edit still gets its limit from the constant. To try an extra pass instead, type `run(renamed, 3), run(captured, 3)`. Expect `(16, 32)`.

Keep this prompt open. In the examples below, type the lines marked `>>>`, leaving out the prompt itself. Other lines show the answers. Type `exit()` when you are finished.

### How to build the three tests

The lesson has already built these tests. You can recreate them in the shell. In each call of `condition`, the first two strings name the input and the fixed number. The third says which name to read.

```pycon
>>> from examples.loop import condition, run, spellings
>>> before = condition("N", "p_N", "p_N")
>>> renamed = condition("p_N", "p_p_N", "p_p_N")
>>> captured = condition("p_N", "p_p_N", "p_N")
>>> run(before, 2), run(renamed, 2), run(captured, 2)
(16, 16, 16)
>>> run(before, 1), run(renamed, 1), run(captured, 1)
(16, 16, 8)

```

Giving the program 2 hides the mistake again. Even the faulty version returns 16.

## Compare the bindings

If you came straight here, [start the lesson shell](#try-it) to get `before`, `renamed` and `captured`.

In the first function, `return p_N` refers to the assignment. In the second, it refers to the parameter. The link from a use of a name to its definition is called a **binding**. When the edit makes a different definition take over an existing use, we say the use has been **captured**.

Can we catch the mistake without choosing an input? Nominal Sets can compare the three tests directly.

```pycon
>>> from nominal_sets import alpha_eq
>>> alpha_eq(before, renamed)
True
>>> alpha_eq(before, captured)
False

```

`alpha_eq` compares structures while allowing consistent renaming of bound names. This is called **alpha-equivalence**. Here, the first comparison passes because both tests still read the fixed number. The second fails because the edited test reads the input. Neither comparison runs the loop.

### How did the program know which name to follow?

Look at the three arguments of `condition("p_N", "p_p_N", "p_N")`. Read them in the same order as the three lines of `new_limit`.

| Argument | Meaning | Line of Python |
|---|---|---|
| `"p_N"` | Name given to your input | `def new_limit(p_N):` |
| `"p_p_N"` | Name given to the fixed number | `p_p_N = 2` |
| `"p_N"` | Name that gets read | `return p_N` |

The [`condition` function](../examples/loop.py) reserves `i` for the pass number and gives each definition a fresh `Name`, an object with its own identity. A dictionary called `scope` records which object goes with each spelling. Looking up the last argument gives us the identity of the input. This lookup is the step that understands the names in our example. `alpha_eq` never reads Python source.

To represent the loop’s question, `condition` makes a tuple `("Less", iteration, scope[operand])`. Read `("Less", a, b)` as “is `a` less than `b`?” The program wraps this tuple in three `Abs` objects. Each `Abs` binds one name, giving us a slot we can fill later. From the outside in, the slots are the **input**, the **constant** and the **pass number**.

Each call of `instantiate` fills the next slot. Try filling them with words. The resulting tuples tell us which value the loop will read.

```pycon
>>> renamed.instantiate("input").instantiate("constant").instantiate("i")
('Less', 'i', 'constant')
>>> captured.instantiate("input").instantiate("constant").instantiate("i")
('Less', 'i', 'input')

```

Now replay the moment when the two runs part company. Supply 3 for the input, 2 for the constant and 2 for the pass number.

```pycon
>>> renamed.instantiate(3).instantiate(2).instantiate(2)
('Less', 2, 2)
>>> captured.instantiate(3).instantiate(2).instantiate(2)
('Less', 2, 3)

```

`instantiate` builds the tuple. [`run`](../examples/loop.py) performs the comparison and uses its answer to decide whether to double again.

## Repair one use

Keep the two new variable names. Change only the last argument of `condition("p_N", "p_p_N", "p_N")`. Which name should the last line read? Try your answer before looking below.

```pycon
>>> fixed = condition("p_N", "p_p_N", "p_p_N")
>>> alpha_eq(before, fixed)
True
>>> run(fixed, 3), run(captured, 3)
(16, 32)

```

**What if you supply zero?** Remember that pass 0 is a real pass. Predict the last pair of answers.

```pycon
>>> run(fixed, 0), run(captured, 0)
(16, 4)

```

The faulty loop doubles 2 to 4 on pass 0. It asks `0 < 0`, gets `False` and keeps the 4 it has already made. The repaired one still finishes on pass 2. The demonstration takes integer inputs. A negative limit also stops the loop after pass 0. The program checks that the left side of the test is the pass number and the right side is one of our two choices before filling in the numbers. It reports an error if the loop needs more than 1,000 passes.

**What if the programmer forgot to rename anything at all?**

```pycon
>>> unchanged = condition("N", "p_N", "p_N")
>>> alpha_eq(before, unchanged)
True

```

Every use still refers to the right definition. Yet we asked for the names to change. How can we check both parts of the job?

### Did we actually rename anything?

The lesson saves each spelling as a display label, called a `hint`. The helper `spellings` reads those labels back from the term. The three positions are the same as in `condition`. First comes the input, then the fixed number, then the name the loop reads.

```pycon
>>> spellings(before)
('N', 'p_N', 'p_N')
>>> spellings(renamed)
('p_N', 'p_p_N', 'p_p_N')
>>> spellings(captured)
('p_N', 'p_p_N', 'p_N')
>>> spellings(fixed)
('p_N', 'p_p_N', 'p_p_N')

```

Read across the last two answers. The repair kept the first two labels and changed only the last. Now compare the last answer with the first. All three original labels have gained a prefix.

Try the two checks together. The first asks whether every label gained exactly one prefix. The second asks whether the same definition still supplies the limit.

```pycon
>>> wanted = tuple("p_" + name for name in spellings(before))
>>> spellings(unchanged) == wanted, alpha_eq(before, unchanged)
(False, True)
>>> spellings(fixed) == wanted, alpha_eq(before, fixed)
(True, True)

```

These labels are useful because `condition` deliberately records them. In general two different names can have identical labels. The binding comparison uses their identities.

## Try it with just the library

This example works in a fresh Python prompt with Nominal Sets installed, or in the lesson shell. Forget the loop for a moment. Return to the two functions at the top. Each has two places a number can come from. Which one does it return?

Read `Abs(a, Abs(b, b))` from left to right as “take a first argument called `a`, take a second argument called `b`, return `b`”. The first argument represents the input. The second represents the fixed number.

```pycon
>>> from nominal_sets import Abs, Name, alpha_eq
>>> a, b = Name("N"), Name("p_N")
>>> x, y = Name("p_N"), Name("p_p_N")
>>> original = Abs(a, Abs(b, b))
>>> good = Abs(x, Abs(y, y))
>>> bad = Abs(x, Abs(y, x))
>>> alpha_eq(original, good), alpha_eq(original, bad)
(True, False)
>>> good.instantiate(3).instantiate(2), bad.instantiate(3).instantiate(2)
(2, 3)

```

Try giving all four names the same label. Each call of `Name` creates a separate identity. As long as you reuse those identities in the same places, the answers stay the same.

## Where the example came from

Why would a program have an input this loop ignores? A model can have many inputs. Each part uses only the ones it needs. In the [ONNX example](../optional/onnx_loop/README.md), an input called `N` is visible inside a loop. The loop should read a constant defined in the surrounding branch. The short functions at the top isolate that one choice.

The report on [ONNX pull request 9241](https://github.com/onnx/onnx/pull/9241) tested [revision `8236805`](https://github.com/onnx/onnx/blob/8236805a79d8d751cb7a16282a8ae74e5bf41b1a/onnx/compose.py) after shape inference, with `rename_edges=False`. Shape inference had recorded a type and shape for the constant’s output in `value_info`. The code visited the loop body before using that annotation to rename the output. The constant’s name changed from `p_N` to `p_p_N`. The loop still read `p_N`, which now named the input. Stock ONNX 1.24.0 preserved the connection on this test.

The setting determines what happens next.

* **A correct rename.** With `rename_edges=True`, the constant and the loop’s read both became `p_p_N`. This is the case called `renamed` in the lesson.
* **The contributor’s correction.** The contributor confirmed the error and pushed `789f00b66` to the proposal. With `rename_edges=False`, the annotation could no longer rename the constant. Both the constant and the prefixed input were now called `p_N`. ONNX validation rejected that collision before execution. There was no numerical result for this case.

[Who manages whom?](ALIASES.md#where-did-this-example-come-from) turns the same changed reference into a SQL puzzle.

The [optional demonstration](../optional/onnx_loop/with_onnx.py) **deliberately** changes one operand in a copy so you can try the example on a working release. All three models pass ONNX checking. Both potential sources of the limit exist and have the right type. The checker has no record of which one the original loop used.

For one use, a direct assertion about the source would suffice. The [example adapter](../optional/onnx_loop/nominal_onnx.py) lets you apply the same comparison to many uses across nested scopes. It resolves the names in each model and builds the terms that Nominal Sets compares. This assumes a rename with corresponding definitions in the same order. It depends on correct name resolution and cannot prove that two programs always give the same result.

[Short exercise](../examples/README.md#loop) · [Lesson tests](../tests/test_loop.py) · [Names and abstraction](../src/nominal_sets/_core.py) · [Comparison and substitution](../src/nominal_sets/_tree.py) · [Gabbay, *Foundations of nominal techniques*, §3](https://doi.org/10.2178/bsl/1305810911)

---

[Guide index](README.md) · [All short exercises](../examples/README.md#choose-a-script) · [Project home](../README.md)
