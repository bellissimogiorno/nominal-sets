# Who manages whom?

Employee 1 reports to employee 2. We want the pair `(1, 2)`. A tool changes two short names in a query. The column headings still say **employee** and **manager**. Could the numbers underneath them have changed places?

## Try it

Choose one command for the folder you are in. Use Python 3.10 or later. On Windows, substitute `py -3` for `python3`.

| You are beside | Run in the terminal |
|---|---|
| `START-HERE.txt` in the handover | `python3 try_it.py aliases --shell` |
| `pyproject.toml` in the source folder | `python3 -m examples aliases --shell` |

The lesson prints the experiment and leaves you at a Python prompt. Try `print(candidate("abba"))` and then `print(explain("abba"))`. To leave Python, type `exit()`. No installation, database file or server is needed. The SQL checker comes with the source and handover. If you only have the wheel, you can still try the [four reads in Python](#four-reads-in-python).

In a transcript, enter what follows `>>>` or `...`, preserving indentation. Press Enter on a line with just `...`. Lines without a prompt show answers. For a plain Python session using the source checkout, start beside `pyproject.toml` and enter `import sys` followed by `sys.path.insert(0, "src")` before the first import. For the four-read exercise with an installed wheel, open Python in that environment and skip the path setup.

## One table, two roles

Each row of `staff` contains a unique `id` and a `manager` field. That field holds a staff ID, possibly the person’s own, or SQL’s `NULL` when the person has no manager. Here is the three-person example.

| id | manager | Meaning |
|---:|---:|---|
| 1 | 2 | 1 reports to 2 |
| 2 | 3 | 2 reports to 3 |
| 3 | NULL | 3 has no manager |

A manager is also a member of staff. We use the same table twice in a **self-join**, giving each occurrence a short name called an **alias**. In `a.id`, the part before the dot tells us which occurrence to read.

```sql
SELECT a.id AS employee, b.id AS manager
FROM staff AS a LEFT JOIN staff AS b ON a.manager = b.id
```

The table after `FROM` supplies the employee. The one after `JOIN` supplies a possible manager. The condition after `ON` looks up that manager by ID. A `LEFT JOIN` retains the employee even if there is no match. In that case the columns from the right side contain `NULL`, displayed by Python as `None`.

Now exchange the aliases in the two declarations and the join condition. Leave the first line untouched.

```sql
SELECT a.id AS employee, b.id AS manager
FROM staff AS b LEFT JOIN staff AS a ON b.manager = a.id
```

The first column now reads the **second** table occurrence. For the same reporting relationship it returns `(2, 1)`. The labels after `AS` in the first line tell the reader what to expect. They cannot make the query read the right person.

| Employee being looked up | Original output | Faulty output |
|---|---|---|
| 1 | `(1, 2)` | `(2, 1)` |
| 2 | `(2, 3)` | `(3, 2)` |
| 3 | `(3, None)` | `(None, 3)` |

Employee 3 is still present. Their ID has moved to the column labelled `manager`. The missing value is the **manager’s** ID.

## Find the repair

Keep the new declarations fixed at `b` for the employee and `a` for the manager. Each of the four reads can choose either letter. Read the letters **immediately before the dots** from left to right. Ignore the two declarations.

| Read | Faulty | Intended source | Repaired |
|---|---|---|---|
| Employee ID | `a.id` | First table | `b.id` |
| Manager ID | `b.id` | Second table | `a.id` |
| Employee’s manager field | `b.manager` | First table | `b.manager` |
| Matching manager ID | `a.id` | Second table | `a.id` |

The faulty code is `abba`. Fix the first letter. Why is a second change still needed?

```pycon
>>> from examples.aliases import ORIGINAL, candidate, check_rewrite, experiment, explain, survivors, swap, term
>>> from nominal_sets import alpha_eq
>>> print(candidate("bbba"))
SELECT b.id AS employee, b.id AS manager
FROM staff AS b LEFT JOIN staff AS a ON b.manager = a.id
>>> print(explain("bbba"))
Read 2  b.id at token 8
  was table staff as 'b' (declaration 2)
  now table staff as 'b' (declaration 1)
>>> print(candidate("baba"))
SELECT b.id AS employee, a.id AS manager
FROM staff AS b LEFT JOIN staff AS a ON b.manager = a.id
>>> print(explain("baba"))
All four reads still use the intended table occurrences.
>>> alpha_eq(term(ORIGINAL), term(candidate("abba")))
False
>>> alpha_eq(term(ORIGINAL), term(candidate("baba")))
True
>>> survivors()
['baba']

```

Read 2 is the manager’s ID. Its spelling `b.id` stayed the same while its source moved from the table after `JOIN` to the table after `FROM`. Token numbers count SQL words and punctuation starting at one. In the first line of the query, token 8 is the second qualifier.

The 16 possibilities come from two choices at each of four positions. `baba` is the unique repair **in this family**. Other SQL queries could compute the same answer.

## When do ordinary data tests notice?

The binding check needs no rows. When Python includes SQLite, the lesson also runs the original and the 16 candidates on fixed data in memory. It compares the rows in both output columns, ignoring row order and retaining duplicates. No query specifies an output order.

| Dataset | Reporting relationships | Candidates returning the original rows |
|---|---|---:|
| `solo` | One self-manager | 16 |
| `pair` | 1 reports to 2, and 2 to 1 | 4 |
| `chain` | 1 reports to 2, 2 to 3, and 3 has no manager | 1 |

The first two are deliberately artificial. In `pair`, reversing both output columns merely exchanges the two rows. Try `experiment("pair")`. The three parts of its answer are the original rows, the rows from `abba`, and every code matching the original rows on that dataset. Try `experiment("chain")` next. The lesson sorts the displayed rows for comparison.

**Can an ordinary organisation hide a wrong join?** Keep the output columns correct and reverse the relationship in `ON`. Inspect `print(candidate("baab"))`. This asks who reports to the employee. If SQLite is available, try these two calls at the lesson prompt.

```python
experiment("roots", "baab")
experiment("team", "baab")
```

In `roots`, neither employee has a manager. Both queries produce `[(1, None), (2, None)]`. In `team`, only one field changes. Employee 1 now reports to 2. The original produces `[(1, 2), (2, None)]` and the reversed join produces `[(1, None), (2, 1)]`. Try `print(explain("baab"))` even without SQLite. Reads 3 and 4 changed.

## Four reads in Python

The SQL adapter first works out which declaration each read refers to. Nominal Sets gives each declaration a distinct `Name` object, even if another declaration uses the same label. An `Abs` binds one of those names in a body. Here is the four-read part of the comparison on its own.

```pycon
>>> from nominal_sets import Abs, Name, alpha_eq, support
>>> a, b = Name("a"), Name("b")
>>> first, second = Name("b"), Name("a")
>>> old_links = Abs(a, Abs(b, (a, b, a, b)))
>>> new_links = Abs(first, Abs(second, (second, first, first, second)))
>>> old_links.instantiate("employee").instantiate("manager")
('employee', 'manager', 'employee', 'manager')
>>> new_links.instantiate("employee").instantiate("manager")
('manager', 'employee', 'employee', 'manager')
>>> repaired = Abs(first, Abs(second, (first, second, first, second)))
>>> bool(support(old_links)), bool(support(new_links))
(False, False)
>>> alpha_eq(old_links, new_links), alpha_eq(old_links, repaired)
(False, True)

```

The first two reads supply the output columns. The last two supply the join condition. Instantiating each binder with its role makes those links visible. Each declaration is used twice in both versions. Both terms have empty support, meaning they contain no free names. Use counts and free names therefore miss the exchange. Alpha-equivalence checks **which binder each position uses** while allowing bound names to change.

## Test a rewrite of your own

Return to the source or handover lesson for this part. An unchanged query preserves all its references. If you ask for a particular rename, specify the desired aliases independently of what the tool returns.

```pycon
>>> from optional.bindingcheck import assert_sql_bindings, BindingChange, ExpectationError, Unsupported
>>> actual = swap(ORIGINAL)
>>> assert_sql_bindings(ORIGINAL, actual, expected=("b", "a"))
>>> check_rewrite(swap) == candidate("baba")
True
>>> try:
...     check_rewrite(lambda query: query)
... except ExpectationError as error:
...     print(error)
...
expected declarations ('b', 'a'), got ('a', 'b')
>>> try:
...     check_rewrite(lambda query: candidate("abba"))
... except BindingChange as error:
...     print(error)
...
Read 1  a.id at token 2
  was table staff as 'a' (declaration 1)
  now table staff as 'a' (declaration 2)
Read 2  b.id at token 8
  was table staff as 'b' (declaration 2)
  now table staff as 'b' (declaration 1)

```

The first assertion succeeds quietly. The next two examples deliberately catch assertion failures. One tool did nothing. The other delivered the requested aliases but moved two reads.

**What if the tool also changes the join?** An inner join can drop the employee with no manager. All four references can still be correct. Try this separately.

```pycon
>>> try:
...     check_rewrite(lambda query: swap(query).replace("LEFT JOIN", "JOIN"))
... except Unsupported as error:
...     print(error)
...
structure or fixed data changed outside the selected rewrite

```

| Outcome | Next step |
|---|---|
| Returns quietly | The checked references and any requested aliases agree. Still validate the query and its results. |
| `BindingChange` | Inspect the numbered reads. Their sources changed. |
| `ExpectationError` | Check the requested aliases and whether removal was required. |
| `Unsupported` | Review the query. For example, the join type changed or a nested name needs a schema. |

The first two exceptions are assertion failures. `Unsupported` is a `ValueError`. A test should report this as an unresolved comparison. The examples catch the exceptions so that you can keep experimenting.

The lesson’s `swap` accepts only this puzzle. The function below tests a different task, removing a table alias. Pass your actual transformation in place of the small example function.

```pycon
>>> def check_alias_removal(rewrite):
...     original = "SELECT e.id AS employee FROM staff AS e"
...     edited = rewrite(original)
...     assert_sql_bindings(original, edited, expected=("staff",), require_unaliased=True)
...     return edited
...
>>> def remove_one(query):
...     return query.replace("e.id", "staff.id").replace("staff AS e", "staff")
...
>>> check_alias_removal(remove_one)
'SELECT staff.id AS employee FROM staff'

```

One supplied input checks one output. Include several queries, validate them in your database and compare their results on distinguishing data. A binding assertion checks ordered references and fixed syntax within the [SQL subset](../optional/bindingcheck/SQL-LIMITS.md). It cannot prove general SQL equivalence.

## Where did this example come from?

Look again at `b.id AS manager`. In the original query `b` names the manager’s row. In the faulty query it names the employee’s row. The text is identical. **Which row supplies the ID?**

This puzzle grew out of a bug found with Nominal Sets while reviewing [a proposed change to ONNX](https://github.com/onnx/onnx/pull/9241), a format for exchanging machine learning models. A loop used `p_N` to decide when to stop. After a rename it still read `p_N`. **Which value supplied the limit?**

| In the model | Before the edit | After the faulty edit |
|---|---|---|
| Input supplied by the caller | `N` | `p_N` |
| Constant equal to 2 | `p_N` | `p_p_N` |
| Name read by the loop | `p_N` | `p_N` |
| Source of that value | The constant | The input |

Both models passed ONNX’s full checks. An adapter traced the loop’s read to its definition in each model. Nominal Sets could compare those links **without running either model**.

Running the models showed what a test could miss. With the loop branch selected, the starting value was always 2. This was separate from the limit, which originally also happened to be 2. Each pass doubled it. The test `i < p_N` decided whether there would be **another** pass. With a limit of 2, passes 0, 1 and 2 produced 4, 8 and 16. When the separate input `N` was **2**, both models returned **16**. When only `N` changed to **1**, the original still returned **16**. The faulty version stopped on pass 1 at **8**.

The error was in [the proposed revision](https://github.com/onnx/onnx/blob/8236805a79d8d751cb7a16282a8ae74e5bf41b1a/onnx/compose.py). Stock ONNX 1.24.0 preserved this reference in the reported test. The contributor confirmed the bug and revised the proposal. With the same settings, ONNX validation then rejected this particular name collision.

**In both examples the spelling stayed the same. The source changed.**

### Try the loop yourself

[Which 2 stops the loop?](LOOP.md) recreates the mistake in Python. No ONNX installation is needed. If you are at the SQL lesson’s Python prompt (`>>>`), type `exit()` first. The two lessons use `before` for different objects.

| You are beside | Run in the terminal |
|---|---|
| `START-HERE.txt` | `python3 try_it.py loop --shell` |
| `pyproject.toml` | `python3 -m examples loop --shell` |

At the new prompt, `before` is the original loop, `captured` is the faulty edit and `renamed` is a correct rename. Try each line separately.

| Enter at the loop prompt | Expect |
|---|---|
| `run(before, 2), run(captured, 2)` | `(16, 16)` |
| `run(before, 1), run(captured, 1)` | `(16, 8)` |
| `run(renamed, 1)` | `16` |

The [original investigation](LOOP.md#where-the-example-came-from) explains how the mistake arose and why rejecting the collision differs from producing a correct rename.

[Short exercise](../examples/README.md#aliases) · [Lesson script](../examples/aliases.py) · [SQL adapter](../optional/bindingcheck/sql.py) · [Test API](../optional/bindingcheck/__init__.py) · [Comparison](../optional/bindingcheck/core.py) · [Tests](../tests/test_aliases.py) · [Nominal Sets implementation](../src/nominal_sets/_tree.py) · [Gabbay, Foundations of nominal techniques, §3](https://doi.org/10.2178/bsl/1305810911) · [All guides](README.md)
