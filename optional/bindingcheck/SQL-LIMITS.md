# Which table supplies this column?

Use `assert_sql_bindings` on a pair of small, otherwise valid queries intended to differ only in their local table aliases and formatting. The checker reads text and uses the same optional schema on both sides. It never opens a database.

## Start a session

The checker is part of the **source example**. A wheel alone does not install `optional.bindingcheck`. Open a terminal and choose one of the following commands. On Windows replace `python3` with `py -3`.

- Beside `START-HERE.txt` in the handover, run `python3 try_it.py aliases --shell`.
- Beside `pyproject.toml` in the source tree, run `python3 -m examples aliases --shell`.

Wait for the Python prompt. Enter the code after `>>>` and `...`, keeping indentation. Enter a blank line for a lone `...`. Alternatively, in a fresh Python session started beside `pyproject.toml`, enter `import sys` and `sys.path.insert(0, "src")` before importing the checker.

## Check an alias swap

```pycon
>>> from optional.bindingcheck import assert_sql_bindings, declarations, parse_sql
>>> from optional.bindingcheck import BindingChange, ExpectationError, Unsupported
>>> join_before = "SELECT a.id AS employee FROM staff a JOIN staff b ON a.manager = b.id"
>>> join_after = "SELECT b.id AS employee FROM staff b JOIN staff a ON b.manager = a.id"
>>> declarations(parse_sql(join_after))
('b', 'a')
>>> assert_sql_bindings(join_before, join_after, expected=("b", "a"))

```

A successful check returns quietly. A changed assignment of table roles raises `BindingChange`. A requested spelling or removal that did not happen raises `ExpectationError`. Both inherit from `AssertionError`. The checker raises `Unsupported` (a `ValueError`) when it cannot decide. For example, changing a left join to an inner join takes the pair outside this check. [Try all three outcomes](../../docs/ALIASES.md#test-a-rewrite-of-your-own). Treat an unresolved comparison as a request for review.

The first table occurrence is the employee and the second is the manager. In the second query, replacing just the first `b.id` by `a.id` and leaving `AS employee` in place redirects the read to the manager while keeping the base column `staff.id` and public label `employee`. That change raises `BindingChange`.

Pass `expected` as an ordered list or tuple of strings. Use `("staff",)` for a single name. This checks the exact spellings of the resulting declarations, one per table occurrence, starting with the outermost block. A block lists `FROM` before `JOIN`. Its nested subqueries follow in text order. An unaliased table contributes its table name. Thus `FROM staff` and `FROM staff AS staff` both have the effective name `staff`. To require that **all** explicit table aliases disappear, including aliases in nested queries, use `require_unaliased=True`. This leaves output column labels alone. If you omit `expected`, an unchanged query can pass a binding check.

Use explicit output labels for a stable interface. For instance, some SQLite settings give `SELECT a.id` and `SELECT b.id` the different column names `a.id` and `b.id`. Both may still read the same table occurrence. The checker preserves explicit labels and does not consult database settings.

## Why a schema can matter

Consider a query for customers with an order.

```sql
SELECT c.id FROM customers c
WHERE EXISTS (SELECT 1 FROM orders o WHERE o.customer_id = c.id)
```

Now change the inner alias from `o` to `c`.

```sql
SELECT c.id FROM customers c
WHERE EXISTS (SELECT 1 FROM orders c WHERE c.customer_id = c.id)
```

**Which table does the last `c.id` read?** For the SQLite lookup model used here, the answer depends on the columns.

- If `orders` has only a `customer_id` column, the inner `c` cannot supply `id`. SQLite finds `c.id` in the outer query. The edit preserves this reference.
- If `orders` has both `customer_id` and `id`, the inner `c` supplies both columns. The condition now compares fields of the same order. The checker reports that the reference changed.

```pycon
>>> from optional.bindingcheck import assert_sql_bindings, BindingChange
>>> nested_before = "SELECT c.id FROM customers c WHERE EXISTS (SELECT 1 FROM orders o WHERE o.customer_id = c.id)"
>>> nested_after = nested_before.replace("orders o WHERE o.", "orders c WHERE c.")
>>> tables = {"customers": ["id"], "orders": ["customer_id"]}
>>> assert_sql_bindings(nested_before, nested_after, schema=tables, expected=("c", "c"))
>>> tables["orders"].append("id")
>>> try:
...     assert_sql_bindings(nested_before, nested_after, schema=tables)
... except BindingChange as error:
...     print(error)
...
Read 3  c.id at token 21
  was table customers as 'c' (declaration 1)
  now table orders as 'c' (declaration 2)

```

Supply a complete, accurate mapping for all referenced tables, including every column that might affect name resolution. Use a nonempty list, tuple, set or frozenset of column names for each table. Each name in the mapping must follow the ASCII identifier pattern below. Missing a column in the mapping can change the inferred source. Names are compared without regard to ASCII case during lookup. See the [guided experiment](../../docs/ALIASES.md) for the source tree setup.

With no schema, a qualifier shared by distinct tables in nested scopes may have more than one possible source. The checker conservatively raises `Unsupported` whenever a read has more than one distinct candidate table. The first ambiguous read can occur before the one you intended to test. Reusing the same base table in those scopes is unambiguous for an otherwise valid query, since both occurrences have the same columns and the closest supplies the field.

## Accepted syntax and limits

- Each `SELECT` has a nonempty list of qualified columns or unsigned integers of one to nine digits, each optionally followed by an output label. Table aliases and ordinary output labels may omit `AS`. For output labels `MATCH`, `GLOB` and `REGEXP`, use `AS` explicitly. SQLite reads those words as operators in that position otherwise.
- Each block has one `FROM` table and at most one `[INNER] JOIN` or `LEFT [OUTER] JOIN` with `ON`. The two local qualifiers must differ, ignoring ASCII case.
- `ON` permits equality comparisons joined by `AND`. `WHERE` also permits `EXISTS (SELECT …)` as a condition, nested up to eight levels. Parentheses may group complete conditions up to 16 levels per block. Parentheses around individual operands are outside this grammar.
- Unquoted identifiers consist of ASCII letters, digits and underscores, starting with a letter or underscore. The parser reserves a conservative [set of keywords](sql.py). Some names that a database accepts therefore fall outside the checker. Pseudo-column spellings `rowid`, `_rowid_` and `oid` are excluded, including explicitly declared columns with those names. The schema does not describe implicit row identifiers.
- Inputs are limited to 8,192 ASCII characters each. Whitespace between tokens, keyword case and a single final semicolon are immaterial. Base table names, column names, output labels and integer spellings must remain identical, including case. Join kind and the order of table occurrences, projections and conditions must agree.
- Changes outside the comparison contract, including an unsupported SQL form or different fixed data, yield `Unsupported`. The 8,192-character limit applies to the checker. A database can still reject a wide projection or a long chain of `AND` conditions. Parser acceptance does not certify engine validity. Use the actual dialect's validator and a separate check for the public output interface. Database-specific settings can affect implicit output labels.

The checker compares ordered references even in an `EXISTS` projection whose value a database may ignore. It cannot establish general equality of query results. The [tests](../../tests/test_aliases.py) compare the lesson with an independent left join over Python records and, when available, in-memory SQLite tables.
