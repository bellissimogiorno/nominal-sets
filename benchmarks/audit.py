"""Reproduce the audit probes on the installed package with Python 3.10+.

In a virtual environment, start beside pyproject.toml and run
  python -m pip install .
  python benchmarks/audit.py

Measure the time and memory needed to build dictionary keys and hash
shared or wide trees. Count reconstructed records and validation passes.
The measurements vary by interpreter. There are no timing thresholds.

See ../CONTRIBUTING.md#reproduce-a-result
https://github.com/bellissimogiorno/nominal-sets/blob/main/CONTRIBUTING.md#reproduce-a-result
"""

import argparse
from dataclasses import dataclass
import gc
from importlib.metadata import PackageNotFoundError, version
from statistics import median
from timeit import repeat
import tracemalloc
from unittest.mock import patch

if __name__ == "__main__":
    argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter).parse_args()
    try:
        version("nominal-sets")
    except PackageNotFoundError:
        raise SystemExit("Install the project in this environment first. From the folder "
                         "with pyproject.toml run python -m pip install .") from None

from nominal_sets import (
    Abs, Labelled, Name, Nom, _tree, alpha_key, free_counts, freshen, rewrite, substitute,
    support, unify,
)
from nominal_sets import assembly, eutxo as e, no_core as no, system_f as f


@dataclass(frozen=True)
class Var:
    name: Name


def site(node):
    return node.name if isinstance(node, Var) else None


def rebuilds(run):
    with patch.object(_tree, "_rebuild_record", wraps=_tree._rebuild_record) as rebuild:
        run()
        return rebuild.call_count


def nested_lambdas(depth, operation):
    term = f.tlam("X", lambda a: f.lam("x", a, lambda x: x))
    annotation = f.type_of(term)
    for _ in range(depth):
        term = f.lam("u", annotation, lambda _: term)
    return rebuilds(lambda: operation(term))


def nested_adds(depth):
    program = assembly.Ret(assembly.Lit(0))
    for i in range(depth):
        program = assembly.Add(assembly.Lit(1), assembly.Lit(i), Abs(Name(), program))
    return rebuilds(lambda: assembly.normalise(program))


def validation_work(run):
    with patch.object(e, "_scan", wraps=e._scan) as scan:
        run()
        return len(scan.call_args_list), sum(len(call.args[0]) for call in scan.call_args_list)


def wide_spend(width, rule):
    positions = tuple(e.position() for _ in range(width))
    issue = e.Transaction(outputs=tuple(e.Output(p, validator=rule) for p in positions))
    spend = e.Transaction(inputs=tuple(e.Input(p) for p in positions))
    with patch.object(e, "_point", wraps=e._point) as point:
        e.Chunk.from_transactions((issue, spend))
        return point.call_count


def append_all(start, rows):
    for row in rows:
        start = start.append(row)
    return start


def nested_rules(depth):
    outputs = ()
    for _ in range(depth):
        tx = e.Transaction((e.Input(e.position(), 0), e.Input(e.position(), 0)), outputs)
        outputs = tuple(e.Output(c.position, 0, e.ValFin([(0, c, True)]))
                        for c in e.contexts_of_tx(tx))
    return len(repr(outputs))


def peak_bytes(operation, value):
    gc.collect()
    tracemalloc.start()
    try:
        result = operation(value)
        _, peak = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()
    assert result is not None
    return peak


def measure(label, operation, value):
    """Build the input once and trace allocations separately from timing."""
    samples = repeat(lambda: operation(value), repeat=9, number=5)
    print(f"{label}  {median(samples) * 1000 / 5:.3f} ms per call, "
          f"{peak_bytes(operation, value):,} peak traced bytes")


def main():
    print("Nominal Sets", version("nominal-sets"))
    print("Compare work on the same inputs. Traced bytes can vary between interpreters.")
    print("Rebuilds count reconstructed records. Validation counts scans and transaction visits.")
    x, y = Name(), Name()
    # Keep construction outside the timed calls. Repeated references and
    # distinct identities exercise different parts of key construction.
    for label, record in (
        ("one repeated name", {str(i): x for i in range(20_000)}),
        ("distinct names", {str(i): Name() for i in range(20_000)}),
    ):
        assert alpha_key(record) == alpha_key(dict(reversed(record.items())))
        measure(f"alpha_key for 20,000 fields ({label})", alpha_key, record)

    tree = f.tvar("A")
    pairs = (1, 2)
    for _ in range(5000):
        tree = f.Arrow(tree, tree)
        pairs = (pairs, pairs)
    measure("Hash 5,000 shared arrows", hash, tree)
    measure("Hash 5,000 shared pairs", hash, Labelled(x, pairs))
    measure("Hash 20,000 strings", hash, Labelled(x, tuple(map(str, range(20_000)))))
    measure("Hash 2,500 short pairs", hash, Labelled(x, tuple((x, i) for i in range(2500))))

    # One existing x1 used to send every later x back to the start of
    # the suffix search. The last name should now be x1000.
    a = f.tvar("A")
    term = f.var("x1", a)
    for _ in range(1000):
        term = f.App(term, f.var("x", a))
    assert f.pretty(term).endswith(" x999 x1000")
    samples = repeat(lambda: f.pretty(term), repeat=9, number=1)
    print(f"Median ms to print x1 followed by 1,000 x variables {median(samples)*1000:.3f}")

    # A chain of calls headed by a variable has no redex. This measures
    # the syntax search by itself, without type checking or reduction.
    leaf = f.var("x", f.tvar("A"))
    calls = leaf
    for _ in range(10_000):
        calls = f.App(calls, leaf)
    print("Peak traced bytes to check 10,000 nested calls", peak_bytes(f.is_normal, calls))

    # No delays the applications and projections until it knows the head.
    # A free head leaves the sequence in place. Unchanged projections
    # and applications can reuse the original nodes.
    projections = applications = x
    for _ in range(10_000):
        projections = no.Proj("snd", projections)
        applications = no.App(applications, 7)
    print("Peak traced bytes for 10,000 No projections", peak_bytes(no.normalise, projections))
    print("Peak traced bytes for 10,000 No applications", peak_bytes(no.normalise, applications))

    # Unlike the chain above, every call here must be rebuilt. The free
    # function stays in place while its argument normalises one level deeper.
    param, fn, nested = Name("x"), Name("f"), Name("z")
    for _ in range(400):
        nested = no.App(Abs(param, no.App(fn, param)), nested)
    print("Peak traced bytes for 400 nested No reductions", peak_bytes(no.normalise, nested))

    names = tuple(Name() for _ in range(15_000))
    targets = tuple(n.fresh() for n in names)
    print("Peak traced bytes to match two groups of 15,000 names",
          peak_bytes(lambda source: unify(source, targets), names))

    # Collecting free names and opening a fresh copy are separate costs.
    rows = [Abs(x, (x, y, i)) for i in range(350)]
    measure("Freshen 350 abstractions", freshen, rows)
    measure("Freshen and open 350 abstractions", lambda v: freshen(v).open(), rows)

    wide = [(x, y)] * 25_000
    for operation in (support, freshen):
        print("Peak traced bytes for", operation.__name__, peak_bytes(operation, wide))
    growing = x
    for _ in range(750):
        growing = (Name(), growing, growing)
    assert len(support(growing)) == 751 and free_counts(growing)[x] == 2**750
    for operation in (support, free_counts):
        print("Peak traced bytes with 751 distinct names for", operation.__name__,
              peak_bytes(operation, growing))
    shared = x
    for _ in range(1200):
        shared = (shared, shared)
    assert free_counts(shared) == {x: 2**1200}
    print("Rows in the key for a 1,200-layer shared pair", len(alpha_key(shared)))
    body = ((Var(x), Var(y)),) * 50
    arg = Var(x)
    print("Rebuilds for direct substitution",
          rebuilds(lambda: substitute(body, x, arg, variable=site)))
    print("Rebuilds for instantiation",
          rebuilds(lambda: Abs(x, body).instantiate(arg, variable=site)))
    print("Rebuilds for unmatched rewrite over 100 records",
          rebuilds(lambda: rewrite(body, Var, lambda _: NotImplemented)))
    scope = Nom.fresh_many(["a", "b", "c"])
    counts = [len(scope.open()[0])]
    for _ in range(4):
        scope = Nom.collect(scope.distribute())
        counts.append(len(scope.open()[0]))
    print("Declarations across four distribute/collect rounds", counts)
    for operation in (f.is_normal, f._step, f.type_of, f.pretty):
        print("Rebuilds for", operation.__name__, "at depths 10, 20, 40",
              [nested_lambdas(n, operation) for n in (10, 20, 40)])
    print("Rebuilds for assembly.normalise at depths 10, 20, 40",
          [nested_adds(n) for n in (10, 20, 40)])
    print("Characters in nested rule display", nested_rules(8))
    for rule in (e.ValTriv(), e.ValFin(default=True), e.Val(lambda d, c: True)):
        print("Focused contexts for 100 spends with", type(rule).__name__, wide_spend(100, rule))

    rows = (e.Transaction(),) * 20
    chunk = e.Chunk.from_transactions(rows)
    checked = e.Blockchain(chunk)
    chain = e.Blockchain(e.Chunk.empty())
    print("Validation work in (scans, transaction visits)")
    for label, run in (
        ("20 separate appends", lambda: append_all(e.Chunk.empty(), rows)),
        ("One batch", lambda: e.Chunk.from_transactions(rows)),
        ("Split at 10", lambda: chunk.split_at(10)),
        ("Add a fragment to a blockchain", lambda: chain.then(chunk)),
        ("Separate endpoint properties", lambda: (chunk.utxis, chunk.utxos)),
        ("Shared boundary", lambda: chunk.boundary.open()),
        ("Positions under two scopes",
         lambda: e.input_positions(Nom.pure(Nom.pure(checked)))),
    ):
        print(label, validation_work(run))
    print("Add 20 rows in one extension", validation_work(lambda: chain.extend(rows)))


if __name__ == "__main__":
    main()
