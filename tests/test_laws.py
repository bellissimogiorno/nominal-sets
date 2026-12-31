"""Check name sorts and nested scopes on reproducible random inputs."""

if __name__ == "__main__":
    from pathlib import Path
    from runpy import run_path
    helper = Path(__file__).resolve().with_name("_direct.py")
    if not helper.is_file():
        raise SystemExit(f"No tests ran. Incomplete source tree. Restore {helper}.")
    run = run_path(str(helper))["run"]
    raise SystemExit(run(__file__, __doc__))

import random
import unittest

from nominal_sets import (
    Abs, Name, Nom, OrbitMap, Permutation, alpha_eq, freshen, orbit_key,
    rewrite, substitute_many, support, unify,
)


def cases():
    rng = random.Random(886)
    groups = [[Name(str(i), sort=s) for i in range(4)] for s in ("term", "type")]
    names = groups[0] + groups[1]

    def tree(depth):
        # Reuse the same small pool for declarations, uses and substitutions
        # so that shadowing and potential capture occur often.
        if depth == 0:
            return rng.choice(names + [0, "constant"])
        kind = rng.choice(("abs", "nom", "pair", "list", "record"))
        if kind == "abs":
            return Abs(rng.choice(names), tree(depth - 1))
        if kind == "nom":
            return Nom(rng.sample(names, 2), tree(depth - 1))
        x, y = tree(depth - 1), tree(depth - 1)
        if kind == "record":
            return {"x": x, "y": y}
        return [x, y] if kind == "list" else (x, y)

    for i in range(128):
        body = tree(4)
        term = Abs(rng.choice(names), body) if i % 2 else Nom(rng.sample(names, 2), body)
        targets = [n for group in groups for n in rng.sample(group, len(group))]
        replacements = {n: tree(2) for n in rng.sample(names, 3)}
        yield term, Permutation(dict(zip(names, targets))), replacements


class NominalLaws(unittest.TestCase):
    def test_open_and_reseal(self):
        for i, (term, _, _) in enumerate(cases()):
            with self.subTest(case=i):
                self.assertEqual(type(term)(*term.open()), term)

    def test_matching_one_sort_and_preserving_the_other(self):
        for i, (term, _, _) in enumerate(cases()):
            for selected in ("type", "term"):
                with self.subTest(case=i, sort=selected):
                    moving = {n for n in support(term) if n.sort == selected}
                    names, other = freshen(term, sort=selected).open()
                    self.assertEqual(support(term, sort=selected), moving)
                    self.assertEqual(support(other), (support(term) - moving) | set(names))
                    self.assertEqual(orbit_key(term, sort=selected), orbit_key(other, sort=selected))
                    witness = unify(term, other, sort=selected)
                    self.assertIsNotNone(witness)
                    self.assertTrue(alpha_eq(witness.apply(term), other))
                    self.assertTrue(all(n.sort == selected for n in witness.mapping))

    def test_rewriting_opened_names_matches_free_renaming(self):
        # These targets may also be used as binders. The visitor must see
        # their freshly opened forms there, leaving all bound uses intact.
        for i, (term, p, _) in enumerate(cases()):
            with self.subTest(case=i):
                result = rewrite(term, Name, lambda n: p.mapping.get(n, n))
                self.assertTrue(alpha_eq(result, p.apply(term)))

    def test_simultaneous_substitution(self):
        for i, (term, p, replacements) in enumerate(cases()):
            with self.subTest(case=i):
                result = substitute_many(term, replacements)
                expected = set()
                for free in support(term):
                    expected.update(support(replacements.get(free, free)))
                self.assertEqual(support(result), expected)
                moved = {p.apply(k): p.apply(v) for k, v in replacements.items()}
                self.assertTrue(alpha_eq(
                    p.apply(result), substitute_many(p.apply(term), moved)
                ))

    def test_transport_across_an_orbit(self):
        for i, (term, p, _) in enumerate(cases()):
            with self.subTest(case=i):
                target = p.apply(term)
                witness = unify(term, target)
                self.assertIsNotNone(witness)
                self.assertTrue(alpha_eq(witness.apply(term), target))
                result = {"copy": term, "again": term}
                table = OrbitMap([(term, result)])
                self.assertTrue(alpha_eq(table[target], p.apply(result)))
