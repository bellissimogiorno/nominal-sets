"""Who manages whom? Swap the two table aliases and follow all four reads.

Run python -m examples aliases --shell beside pyproject.toml.
Try the short exercise in README.md#aliases
https://github.com/bellissimogiorno/nominal-sets/blob/main/examples/README.md#aliases

Follow the comparison in ../docs/ALIASES.md
https://github.com/bellissimogiorno/nominal-sets/blob/main/docs/ALIASES.md

For abstraction see Gabbay, Foundations of nominal techniques, section 3.
https://doi.org/10.2178/bsl/1305810911
"""

if __name__ == "__main__":
    from pathlib import Path
    from runpy import run_path
    runner = run_path(str(Path(__file__).resolve().with_name("__main__.py")))
    raise SystemExit(runner["run_script"](__file__))

WALKTHROUGH = "docs/ALIASES.md"
FOLLOW_UP = ("loop", 'Try lesson 19, "Which 2 stops the loop?" No ONNX installation needed.')
TRY = (
    "alpha_eq(original_term, missed_term), alpha_eq(original_term, fixed_term)",
    "(False, True)",
    "Try print(candidate('abba')). Why do the first two letters need to change?",
)

from contextlib import closing
from itertools import product
import re

from nominal_sets import alpha_eq
from optional.bindingcheck import BindingChange, ExpectationError, Unsupported, as_nominal
from optional.bindingcheck import assert_sql_bindings, parse_sql


ORIGINAL = """SELECT a.id AS employee, b.id AS manager
FROM staff AS a LEFT JOIN staff AS b ON a.manager = b.id"""
SCHEMA = {"staff": ("id", "manager")}
DATA = {
    "solo": ((1, 1),),
    "pair": ((1, 2), (2, 1)),
    "chain": ((1, 2), (2, 3), (3, None)),
    "roots": ((1, None), (2, None)),
    "team": ((1, 2), (2, None)),
}
CODES = tuple(map("".join, product("ab", repeat=4)))


def swap(sql):
    """A simultaneous exchange, deliberately limited to the lesson's exact input."""
    if sql != ORIGINAL:
        raise ValueError("This example rewrite accepts only the original lesson query.")
    # We know that every stand-alone a or b in this particular input is an
    # alias. An arbitrary query can also contain quoted text and other names.
    return re.sub(r"\b[ab]\b", lambda m: "b" if m[0] == "a" else "a", sql)


def check_rewrite(transform):
    """Call a rewrite once, then check its result without executing any SQL."""
    after = transform(ORIGINAL)
    assert_sql_bindings(ORIGINAL, after, expected=("b", "a"), schema=SCHEMA)
    return after


def candidate(code):
    """Fix the new declarations to b,a. Choose the four qualifiers left to right."""
    if type(code) is not str or code not in CODES:
        raise ValueError("Choose four letters, each a or b, e.g. 'abba'.")
    e, m, source, target = code
    return (f"SELECT {e}.id AS employee, {m}.id AS manager\n"
            f"FROM staff AS b LEFT JOIN staff AS a ON {source}.manager = {target}.id")


def term(sql):
    """Resolve the query and build its Nominal Sets representation."""
    return as_nominal(parse_sql(sql, schema=SCHEMA))


def survivors():
    """Which of the 16 combinations pass both the rename and the binding check?"""
    passed = []
    for code in CODES:
        try:
            assert_sql_bindings(ORIGINAL, candidate(code), expected=("b", "a"), schema=SCHEMA)
        except BindingChange:
            continue
        passed.append(code)
    return passed


def explain(code):
    """Show any changed reads for one of the sixteen codes, without a traceback."""
    edited = candidate(code)
    try:
        assert_sql_bindings(ORIGINAL, edited, expected=("b", "a"), schema=SCHEMA)
    except BindingChange as error:
        return str(error)
    return "All four reads still use the intended table occurrences."


def experiment(dataset, code="abba"):
    """Return original rows, chosen rows and all codes matching the original.

    Choose solo, pair, chain, roots or team. With the default code abba the
    second list contains the two output values in the wrong order. Only
    built-in statements run, on a private in-memory SQLite database.
    """
    if type(dataset) is not str or dataset not in DATA:
        raise ValueError("Choose solo, pair, chain, roots or team.")
    candidate(code)  # Validate before doing any database work.
    try:
        import sqlite3
    except ImportError:
        raise RuntimeError("This Python lacks SQLite. Try survivors() or print(explain('abba')).") from None
    with closing(sqlite3.connect(":memory:")) as db:
        db.execute("CREATE TABLE staff(id INTEGER PRIMARY KEY, manager INTEGER)")
        db.executemany("INSERT INTO staff VALUES(?,?)", DATA[dataset])

        def rows(query):
            # Keep duplicates and compare without relying on SQLite row order.
            return sorted(db.execute(query), key=lambda row: tuple((v is None, v) for v in row))

        reference = rows(ORIGINAL)
        results = {choice: rows(candidate(choice)) for choice in CODES}
    matches = [choice for choice in CODES if results[choice] == reference]
    return reference, results[code], matches


def main():
    before = ORIGINAL
    renamed = check_rewrite(swap)
    missed = candidate("abba")
    print("Who manages whom?")
    print("Each row in staff gives a person's id and their manager's id, if any.")
    print("The first occurrence of staff represents the employee, the second their manager.")
    print("\nOriginal query\n" + before)
    print("\nSwap the table aliases but forget to change the first line.\n" + missed)
    print("\nIf 1 reports to 2, the output changes from (1, 2) to (2, 1).")
    print("The column labels stayed put. The IDs underneath them changed places.")
    print("Declaration 1 is the table after FROM. Declaration 2 is the table after JOIN.")
    print(explain("abba"))
    print("\nRepair the SELECT line.\n" + renamed)
    original_term, fixed_term, missed_term = map(term, (before, renamed, missed))
    print("alpha_eq compares the links while allowing the aliases to change.")
    print("alpha_eq(original_term, missed_term) gives", alpha_eq(original_term, missed_term))
    print("alpha_eq(original_term, fixed_term)  gives", alpha_eq(original_term, fixed_term))
    try:
        check_rewrite(lambda sql: sql)
    except ExpectationError:
        print("Leaving the query alone preserves the links but fails the requested swap.")
    else:
        raise RuntimeError("A no-op passed the requested rename.")
    print("\nKeep FROM staff AS b and JOIN staff AS a. Choose a or b before each dot.")
    print("Read left to right, twice in SELECT and twice in ON. That gives 16 choices.")
    print("The missed edit uses a.id, b.id, b.manager, a.id. Its code is abba.")
    try:
        import sqlite3
    except ImportError:
        print("SQLite unavailable. Skipping the optional row comparisons.")
    else:
        print("\nHow many choices give the same rows, keeping duplicates and ignoring order?")
        for dataset, label in (("solo", "One person manages themselves"),
                               ("pair", "Two people manage each other"),
                               ("chain", "A chain of three people")):
            original, changed, matches = experiment(dataset)
            print(f"{label:<31} {len(matches):2} of 16 match the original rows")
        print("The column labels are (employee, manager) in both queries.")
        print("Chain, original ", original)
        print("Chain, abba     ", changed)
        print("In abba the values come from (manager ID, employee ID), in that order.")
        print("Employee 3 has no manager. The LEFT JOIN keeps that employee.")
        print("SQL NULL appears as None. The faulty query puts it in the employee column.")
    accepted = survivors()
    print("\nThe reference check needs no sample rows.")
    print("Binding Check accepts", accepted)
    if accepted != ["baba"] or candidate(accepted[0]) != renamed:
        raise RuntimeError("The unique repair must be the simultaneous swap.")
    print("baba reads from the employee, manager, employee and manager rows, in order.")
    print("\nWhere did this example come from?")
    print("In the original query, b.id AS manager reads the manager's ID.")
    print("In the faulty query, the same text reads the employee's ID.")
    print("A bug in a proposed ONNX change inspired this puzzle (PR #9241).")
    print("ONNX is a format for exchanging machine learning models.")
    print("A rename changed input N to p_N and constant p_N to p_p_N.")
    print("The loop still read p_N. Its limit now came from the input.")
    print("An adapter traced the reads. Nominal Sets could detect the change")
    print("without running either model. Both models passed ONNX validation.")
    print("Start at 2. Passes 0, 1 and 2 double it to 4, 8 and 16.")
    print("After pass i, continue only if i < p_N. Pass 0 always runs here.")
    print("With N = 2, both returned 16.")
    print("With N = 1, the original returned 16 and the faulty version returned 8.")
    print("The contributor confirmed the bug and revised the proposal.")
    print("Validation then rejected this particular name collision.")
    print("https://github.com/onnx/onnx/pull/9241")
    print("In both examples the spelling stayed the same. The source changed.")
    return dict(before=before, missed=missed, renamed=renamed, accepted=accepted,
                original_term=original_term, missed_term=missed_term, fixed_term=fixed_term)
