"""Check the SQL lesson against all sixteen possible repairs."""

if __name__ == "__main__":
    from pathlib import Path
    from runpy import run_path
    helper = Path(__file__).resolve().with_name("_direct.py")
    if not helper.is_file():
        raise SystemExit(f"No tests ran. Incomplete source tree. Restore {helper}.")
    run = run_path(str(helper))["run"]
    raise SystemExit(run(__file__, __doc__))

from contextlib import closing, nullcontext
from collections import Counter
from dataclasses import dataclass
from itertools import product
from pathlib import Path
import unittest
from unittest.mock import patch

from nominal_sets import alpha_eq, support
from tests._checks import CommandCase, ROOT, capture
from examples import aliases as lesson
from optional.bindingcheck import core, sql
from optional.bindingcheck import (
    BindingChange, ExpectationError, Unsupported, assert_sql_bindings, declarations, parse_sql,
)


try:
    import sqlite3
except ImportError:
    sqlite3 = None


def setUpModule():
    # Plain unittest discovery bypasses the direct source runner.
    root = Path(__file__).resolve().parents[1]
    for module, path in ((lesson, "examples/aliases.py"),
                         (sql, "optional/bindingcheck/sql.py"),
                         (core, "optional/bindingcheck/core.py")):
        if Path(module.__file__).resolve() != root / path:
            raise RuntimeError(f"Expected {root / path}, imported {module.__file__}")


def join_rows(staff, code):
    """A direct left join over records, independent of SQL and the binding parser."""
    rows = []
    # The new b is the left table. An equality involving None never matches.
    for left in staff:
        matches = []
        for right in staff:
            pair = {"b": left, "a": right}
            manager = pair[code[2]][1]
            if manager is not None and manager == pair[code[3]][0]:
                matches.append(right)
        for right in matches or [(None, None)]:
            ids = {"b": left[0], "a": right[0]}
            rows.append((ids[code[0]], ids[code[1]]))
    return Counter(rows)


class AliasLessonTests(CommandCase):
    def test_all_four_read_positions(self):
        original = lesson.ORIGINAL
        target = lesson.term(original)
        self.assertEqual(lesson.survivors(), ["baba"])
        self.assertEqual(lesson.swap(original), lesson.candidate("baba"))
        self.assertEqual(len({lesson.candidate(code) for code in lesson.CODES}), 16)
        # Each place has the opposite letter after the declaration swap.
        for code in map("".join, product("ab", repeat=4)):
            query = lesson.candidate(code)
            wrong = [i for i, (old, new) in enumerate(zip("abab", code), 1) if old == new]
            with self.subTest(code=code):
                candidate = lesson.term(query)
                self.assertFalse(support(candidate))
                self.assertEqual(alpha_eq(target, candidate), not wrong)
                if not wrong:
                    assert_sql_bindings(original, query, expected=("b", "a"))
                else:
                    with self.assertRaises(BindingChange) as error:
                        assert_sql_bindings(original, query, expected=("b", "a"))
                    diagnostic = str(error.exception)
                    self.assertEqual([i for i in range(1, 5) if f"Read {i} " in diagnostic], wrong)

    def test_five_staff_datasets(self):
        # Never silently pass an empty test on a Python without SQLite.
        expected = {
            "solo": list(lesson.CODES),
            "pair": ["abab", "abba", "baab", "baba"],
            "chain": ["baba"],
            "roots": ["baaa", "baab", "baba", "babb"],
            "team": ["baba"],
        }
        self.assertEqual(set(expected), set(lesson.DATA))
        for dataset, staff in lesson.DATA.items():
            # Every non-null manager in these fixtures is an actual staff ID.
            truth = Counter(staff)
            matches = [c for c in lesson.CODES if join_rows(staff, c) == truth]
            self.assertEqual(matches, expected[dataset], dataset)
            if sqlite3 is not None:
                for code in lesson.CODES:
                    a, b, good = lesson.experiment(dataset, code)
                    self.assertEqual(Counter(a), truth)
                    self.assertEqual(Counter(b), join_rows(staff, code))
                    self.assertEqual(good, matches)
        if sqlite3 is None:
            print("SQLite unavailable. Used the Python left join for all five fixtures.")
        else:
            self.assertEqual(lesson.experiment("chain"),
                             ([(1, 2), (2, 3), (3, None)], [(2, 1), (3, 2), (None, 3)], ["baba"]))
            self.assertEqual(lesson.experiment("team", "baab")[1], [(1, None), (2, 1)])
            # Distinct left rows can project to the same pair. Keep both.
            self.assertEqual(lesson.experiment("roots", "aaba")[1], [(None, None), (None, None)])

    def test_small_staff_tables(self):
        # 2 + 9 + 64 assignments of a manager (or none) to up to three IDs.
        # Determine the only universal repair from the rows independently.
        # When available, also check all 1,200 candidate results with SQLite.
        survivors = set(lesson.CODES)
        count = 0
        with (closing(sqlite3.connect(":memory:")) if sqlite3 else nullcontext()) as db:
            if sqlite3:
                db.execute("CREATE TABLE staff(id INTEGER PRIMARY KEY, manager INTEGER)")
            for size in range(1, 4):
                ids = tuple(range(1, size + 1))
                for managers in product((None, *ids), repeat=size):
                    staff = tuple(zip(ids, managers))
                    original = Counter(staff)
                    if sqlite3:
                        db.execute("DELETE FROM staff")
                        db.executemany("INSERT INTO staff VALUES(?, ?)", staff)
                        self.assertEqual(Counter(db.execute(lesson.ORIGINAL)), original)
                    for code in lesson.CODES:
                        predicted = join_rows(staff, code)
                        if sqlite3:
                            actual = Counter(db.execute(lesson.candidate(code)))
                            self.assertEqual(actual, predicted, (staff, code))
                        if predicted != original:
                            survivors.discard(code)
                        count += 1
        self.assertEqual(count, 1200)
        self.assertEqual(survivors, {"baba"})
        self.assertEqual(survivors, set(lesson.survivors()))

    def test_explanations_and_interactive_inputs(self):
        partial = lesson.explain("bbba")
        self.assertIn("Read 2 ", partial)
        self.assertNotIn("Read 1 ", partial)
        self.assertIn("All four reads", lesson.explain("baba"))
        for bad in ("abc", None, 11, ["a", "b", "b", "a"]):
            self.assertRaises(ValueError, lesson.experiment, "pair", bad)
            self.assertRaises(ValueError, lesson.experiment, bad)
        if sqlite3 is not None:
            _, report = capture(lesson.main)
            self.assert_contains(report, "column labels are (employee, manager) in both queries",
                                 "(manager ID, employee ID)", "Employee 3 has no manager")

    def test_noop_and_fixed_data(self):
        self.assertRaises(ExpectationError, lesson.check_rewrite, lambda sql: sql)
        self.assertRaises(BindingChange, lesson.check_rewrite, lambda sql: lesson.candidate("abba"))
        with self.assertRaises(Unsupported):
            lesson.check_rewrite(lambda sql: lesson.swap(sql).replace("LEFT JOIN", "JOIN"))
        for bad in ("abc", "abbb;", None, 1000, "aaaaa"):
            self.assertRaises(ValueError, lesson.candidate, bad)

    def test_schema_changes_the_binding(self):
        before = "SELECT c.id FROM customers c WHERE EXISTS (SELECT 1 FROM orders o WHERE o.owner=c.id)"
        after = before.replace("orders o WHERE o.", "orders c WHERE c.")
        tables = {"customers": ["id"], "orders": ["owner"]}
        self.assertRaises(Unsupported, assert_sql_bindings, before, after)
        assert_sql_bindings(before, after, schema=tables)
        tables["orders"].append("id")
        self.assertRaises(BindingChange, assert_sql_bindings, before, after, schema=tables)

    def test_onnx_story_agrees_with_the_offline_loop_lesson(self):
        from examples import loop

        _, report = capture(lesson.main)
        result, marker, story = report.partition("Where did this example come from?")
        self.assertIn("Binding Check accepts ['baba']", result)
        self.assertTrue(marker)
        self.assert_contains(
            story, "b.id AS manager", "#9241", "without running either model",
            "its limit from p_N, a constant equal to 2",
            "input N to p_N and constant p_N to p_p_N", "loop still read p_N",
            "The value being doubled also starts at 2",
            "rejected this particular name collision",
        )
        self.assertNotIn("the renamed model returned 8", story)
        self.assertLessEqual(max(map(len, story.splitlines())), 80)
        versions, _ = capture(loop.main)
        original, faulty = versions["before"], versions["captured"]
        self.assertEqual(loop.spellings(original), ("N", "p_N", "p_N"))
        self.assertEqual(loop.spellings(faulty), ("p_N", "p_p_N", "p_N"))
        self.assertFalse(alpha_eq(original, faulty))
        self.assertEqual(lesson.FOLLOW_UP[0], "loop")
        guide = (ROOT / "docs/ALIASES.md").read_text("utf-8")
        self.assertIn("https://github.com/onnx/onnx/pull/9241", guide)
        for n, expected in ((2, (16, 16)), (1, (16, 8))):
            pair = (loop.run(original, n), loop.run(faulty, n))
            self.assertEqual(pair, expected)
            self.assertIn(f"run(before, {n}), run(captured, {n})", guide)
            self.assertIn(f"`{pair}`", guide)
            if pair[0] == pair[1]:
                self.assertIn(f"N = {n}, both returned {pair[0]}.", story)
            else:
                self.assertIn(f"N = {n}, the original returned {pair[0]} "
                              f"and the faulty version returned {pair[1]}.", story)

    def test_no_sql_execution_is_needed_for_an_assertion(self):
        import sys
        with patch.dict(sys.modules, {"sqlite3": None}):
            session, report = capture(lesson.main)
            self.assertRaisesRegex(RuntimeError, "SQLite", lesson.experiment, "pair")
        self.assert_contains(report, "SQLite unavailable", "ONNX", "#9241", "Binding Check accepts ['baba']")
        self.assertFalse(alpha_eq(session["original_term"], session["missed_term"]))
        self.assertTrue(alpha_eq(session["original_term"], session["fixed_term"]))

    def test_a_redundant_alias_is_not_removal(self):
        before = "SELECT x.id FROM staff AS x"
        after = "SELECT staff.id FROM staff"
        assert_sql_bindings(before, after, require_unaliased=True)
        with self.assertRaises(ExpectationError):
            assert_sql_bindings(before, after + " AS staff", require_unaliased=True)


class InlineChecks(unittest.TestCase):
    def test_term_subclasses_cannot_hide_reads_or_merge_declarations(self):
        @dataclass(frozen=True)
        class ByValue(core.Binder):
            pass

        @dataclass(frozen=True)
        class TwoReads(core.Use):
            extra: str = ""

        x, other = ByValue("local", "x"), ByValue("local", "x")
        self.assertIsNot(x, other)
        self.assertEqual(x, other)
        cases = [
            (core.Scope(x, core.Use(x)), core.Scope(x, core.Use(other))),
            (TwoReads("x", extra="left"), TwoReads("x", extra="right")),
        ]
        for before, after in cases:
            for engine in ("paths", "nominal"):
                with self.subTest(engine=engine, case=type(after)):
                    self.assertRaises(Unsupported, core.assert_terms, before, after, engine=engine)
            self.assertRaises(Unsupported, core.as_nominal, after)
            self.assertRaises(Unsupported, declarations, after)

    def test_delayed_read_keeps_its_outer_target(self):
        outer, inner, temp = (core.Binder("local", "x") for _ in range(3))
        before = core.Scope(outer, core.Scope(inner, core.Use(outer)))
        after = core.Scope(outer, core.Inline(temp, core.Use(outer), core.Scope(inner, core.Use(temp))))
        wrong = core.Scope(outer, core.Scope(inner, core.Use(inner)))
        for engine in ("nominal", "paths"):
            core.assert_terms(before, after, expected=("x", "x"), engine=engine)
            self.assertRaises(BindingChange, core.assert_terms, wrong, after, engine=engine)

    def test_temporary_contract_is_checked_before_substitution(self):
        temp = core.Binder("local", "t")
        use = core.Use(temp)
        self.assertRaises(BindingChange, core.as_nominal, core.Inline(temp, "value", ()))
        self.assertRaises(Unsupported, core.as_nominal, core.Inline(temp, "value", (use, use)))
        self.assertRaisesRegex(Unsupported, "outside", core.declarations, core.Inline(temp, use, ()))
        edited = core.Inline(temp, "add", (use, core.Use("new")))
        self.assertRaisesRegex(BindingChange, r"root/add\[1\]", core.assert_terms,
                               ("add", core.Use("old")), edited)


class SqlChecks(unittest.TestCase):
    def test_operators_need_explicit_output_labels(self):
        for label in ("match", "GLOB", "ReGeXp"):
            for item in ("a.id", "1"):
                original = f"SELECT {item} AS {label} FROM staff a"
                renamed = original.replace("a.id", "b.id").replace("staff a", "staff b")
                bad = renamed.replace(" AS ", " ")
                assert_sql_bindings(original, renamed, schema=lesson.SCHEMA, expected=("b",))
                for engine in ("nominal", "paths"):
                    for old, new in ((original, bad), (bad, renamed)):
                        with self.assertRaisesRegex(Unsupported, "Use AS"):
                            assert_sql_bindings(old, new, schema=lesson.SCHEMA, engine=engine)
                if sqlite3:
                    with closing(sqlite3.connect(":memory:")) as db:
                        db.execute("CREATE TABLE staff(id, manager)")
                        self.assertEqual(db.execute(renamed).description[0][0], label)
                        self.assertRaises(sqlite3.OperationalError, db.execute, bad)
            # The prohibition is specific to unmarked projection labels.
            assert_sql_bindings("SELECT a.id FROM staff a",
                                f"SELECT {label}.id FROM staff {label}", expected=(label,))

    def test_shadowed_qualifiers_follow_the_column(self):
        def query(inner, ref):
            return ("SELECT c.id FROM customers c JOIN staff s ON 1=1 "
                    f"WHERE EXISTS (SELECT 1 FROM orders {inner} "
                    f"WHERE {inner}.customer_id={ref}.id)")

        for local_id in (False, True):
            schema = {"customers": ["id"], "staff": ["id"], "orders": ["customer_id"]}
            if local_id:
                schema["orders"].append("id")
            queries = {}
            for inner, ref in product("cso", repeat=2):
                q = query(inner, ref)
                owner = "o" if local_id and ref == inner else ref
                if owner == "o" and (ref != inner or not local_id):
                    self.assertRaises(Unsupported, parse_sql, q, schema=schema)
                    continue
                queries[q] = owner
                self.assertEqual(declarations(parse_sql(q, schema=schema)), ("c", "s", inner))
            self.assertEqual(len(queries), 7 if local_id else 6)
            for x, y in product(queries, repeat=2):
                if queries[x] == queries[y]:
                    assert_sql_bindings(x, y, schema=schema)
                else:
                    self.assertRaises(BindingChange, assert_sql_bindings, x, y, schema=schema)
            if sqlite3:
                with closing(sqlite3.connect(":memory:")) as db:
                    db.executescript("CREATE TABLE customers(id); INSERT INTO customers VALUES(1),(2);"
                                     "CREATE TABLE staff(id); INSERT INTO staff VALUES(3);"
                                     "CREATE TABLE orders(customer_id); INSERT INTO orders VALUES(1);")
                    if local_id:
                        db.execute("ALTER TABLE orders ADD COLUMN id DEFAULT 1")
                    for q, owner in queries.items():
                        self.assertEqual(sorted(db.execute(q)), {"c": [(1,)], "s": [], "o": [(1,), (2,)]}[owner])

    def test_labels_interface_and_fixed_structure(self):
        before = "SELECT a.id AS employee FROM staff a"
        good = "select B.id employee from staff AS b;"
        assert_sql_bindings(before, good, expected=("b",), schema=lesson.SCHEMA)
        self.assertRaises(ExpectationError, assert_sql_bindings, before, good, expected=("B",))
        for bad in ("SELECT b.id FROM staff b", "SELECT b.id AS manager FROM staff b",
                    "SELECT b.manager AS employee FROM staff b", "SELECT b.id AS employee FROM teams b",
                    "SELECT id AS employee FROM staff", "SELECT x.id AS employee FROM staff b",
                    "SELECT b.rowid AS employee FROM staff b", "SELECT b.id AS employee FROM staff b; SELECT 1"):
            with self.subTest(query=bad), self.assertRaises(Unsupported):
                assert_sql_bindings(before, bad)
        for expected in ("b", {"b"}, {"b": "b"}, [1]):
            self.assertRaises(TypeError, assert_sql_bindings, before, good, expected=expected)

    def test_nested_alias_and_schema_contracts(self):
        q = "SELECT t.id FROM t WHERE EXISTS (SELECT 1 FROM u WHERE u.id=t.id)"
        redundant = q.replace("FROM u", "FROM u AS u")
        assert_sql_bindings(q, redundant, expected=("t", "u"))
        self.assertRaises(ExpectationError, assert_sql_bindings, q, redundant, require_unaliased=True)
        for schema in ({"t": ["id"]}, {"t": ["id"], "u": ["other"]},
                       {"t": ["id", "ID"], "u": ["id"]}, {"t": "id", "u": ["id"]}):
            self.assertRaises(Unsupported, assert_sql_bindings, q, q, schema=schema)

    def test_formatting_and_declared_bounds(self):
        query = "SELECT x.id FROM t x INNER JOIN t y ON (x.id=y.id) WHERE (x.id=1 AND y.id=2)"
        same = "SELECT b.id FROM t b JOIN t c ON b.id=c.id WHERE b.id=1 AND c.id=2;"
        assert_sql_bindings(query, same)
        for query, bad in (
            ("SELECT 1 FROM t", "SELECT 1 FROM t".ljust(8193)),
            ("SELECT 1 FROM t WHERE " + "("*16 + "1=1" + ")"*16,
             "SELECT 1 FROM t WHERE " + "("*17 + "1=1" + ")"*17),
            ("SELECT 1 FROM t WHERE EXISTS ("*8 + "SELECT 1 FROM t" + ")"*8,
             "SELECT 1 FROM t WHERE EXISTS ("*9 + "SELECT 1 FROM t" + ")"*9),
        ):
            assert_sql_bindings(query, query)
            self.assertRaises(Unsupported, assert_sql_bindings, bad, bad)
