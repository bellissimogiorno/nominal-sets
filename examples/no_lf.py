"""How can we tell which input a program uses?

Try python -m examples no_lf --shell from the source directory. Start at
main(). These Python models of examples from No show two ways to represent
a variable, then check that a customer can spend a ticket exactly once.

Edward Kmett's No supplies the example program, proof and ticket problem.
https://github.com/ekmett/no

Compare the typing derivation and the two alternatives in the original files.
https://github.com/ekmett/no/blob/2a85f5034f6df69f534b0028106ecd1628b6190a/examples/linear-stlc.no#L12-L45
https://github.com/ekmett/no/blob/2a85f5034f6df69f534b0028106ecd1628b6190a/examples/ticket.lno#L12-L32

Try the exercises in README.md#no_lf
https://github.com/bellissimogiorno/nominal-sets/blob/main/examples/README.md#no_lf

Compare names with indices in ../docs/NO_LF.md
https://github.com/bellissimogiorno/nominal-sets/blob/main/docs/NO_LF.md
"""

# Direct launches by path or module can fall back to the adjacent source.
if __name__ == "__main__":
    from pathlib import Path
    from runpy import run_path
    launcher = Path(__file__).resolve().with_name("__main__.py")
    if launcher.parent.name != "examples" or not launcher.is_file():
        raise SystemExit("Run this lesson in the full Nominal Sets source tree. "
                         "Keep the complete examples/ folder beside pyproject.toml, VERSION, src/ and optional/.")
    runner = run_path(str(launcher))
    raise SystemExit(runner["run_script"](__file__))

from nominal_sets import Abs, Name, free_counts, support
from nominal_sets import debruijn as db, no_core as lf
from nominal_sets.no_lf import (
    BASE, App, Arrow, IApp, ILam, Index, Indexed, Lam, Lit, Term, from_indices,
    to_indices,
)
from nominal_sets.no_preservation import derive, preservation, proof_syntax, verify


WALKTHROUGH = "docs/NO_LF.md"

TRY = (
    'display(to_indices(applied, [Name("extra"), x]))',
    "'(λ. (#2 #0))'",
    "In step 3, adding a name moves the outside x one slot further away.",
)


def program() -> Term:
    """Build the program (lambda f: f(0))(lambda x: x) as a tree."""
    # f takes a number and returns a number. Its use in App(f, Lit(0))
    # is tied to its declaration by Abs. The second function returns x.
    f, x = Name("f"), Name("x")
    call = Lam(Arrow(BASE, BASE), Abs(f, App(f, Lit(0))))
    identity = Lam(BASE, Abs(x, x))
    return App(call, identity)


def display(tree: Indexed | db.Scope) -> str:
    """Show indices with a # to distinguish them from natural number literals.

    This view omits parameter types and binder sorts. Compare the trees
    themselves with alpha_eq when these distinctions matter.
    """
    # Keep layout instructions distinct from input. A plain string such
    # as "#0" inside a scope must never pass for a variable reference.
    space, close = object(), object()
    pieces = []
    pending: list[object] = [tree]
    while pending:
        node = pending.pop()
        # Print the opening parenthesis now. Push the closing one first
        # so it comes off the stack last.
        match node:
            case _ if node is space:
                pieces.append(" ")
            case _ if node is close:
                pieces.append(")")
            case Index():
                pieces.append(f"#{node.index}")
            case ILam() | db.Scope():
                pieces.append("(λ. ")
                pending.extend((close, node.body))
            case IApp() | lf.App():
                pieces.append("(")
                pending.extend((close, node.argument, space, node.function))
            case Lit():
                pieces.append(str(node.value))
            case lf.Const():
                # Keep ofApp readable, but distinguish a constant called
                # "#0" from an index, or "0" from the number zero.
                pieces.append(node.name if node.name.isidentifier() else repr(node.name))
            case _ if type(node) is int:
                pieces.append(str(node))
            case _:
                raise TypeError("Expected an indexed term")
    return "".join(pieces)


def open_result():
    """Reconstruct the four-parameter openResult from linear-stlc.no."""
    # In (lambda x: f(x))(y), f and y come from outside. Name each
    # assumption about their types so a proof can refer to it directly.
    f, y, x = Name("f"), Name("y"), Name("x")
    hf, hy = Name("hf", sort="proof"), Name("hy", sort="proof")
    subject = App(Lam(BASE, Abs(x, App(f, x))), y)
    proof = derive(subject, {f: (Arrow(BASE, BASE), hf), y: (BASE, hy)})
    return Abs(f, Abs(y, Abs(hf, Abs(hy, proof_syntax(proof)))))


def redeem():
    """Describe an offer, then give the checker a separate specification."""
    # Choose a service from the desk. Its first option issues a seat and
    # its second issues a refund. Each requires the same ticket.
    trip, desk, ticket = Name("trip"), Name("desk"), Name("ticket")
    offer = lf.Pair(lf.App(lf.Proj("fst", desk), ticket),
                    lf.App(lf.Proj("snd", desk), ticket))
    service = Abs(trip, Abs(desk, Abs(ticket, offer)))

    # A different identity in the specification demonstrates how the
    # checker aligns the implementation's trip with the type's parameter.
    n = Name("n")
    fare = lf.App(lf.Const("ticket"), n)
    seat = lf.App(lf.Const("seat"), n)
    refund = lf.App(lf.Const("refund"), n)
    services = lf.With(lf.arrow(fare, seat), lf.arrow(fare, refund))
    result = lf.With(seat, refund)
    # A trip number determines the ticket and service types. Grade 0
    # allows the number in those types without spending it as a resource.
    specification = lf.Pi(0, lf.Const("nat"), Abs(n, lf.arrow(services, lf.arrow(fare, result))))
    return service, specification


def main() -> dict[str, object]:
    """Follow references in a calculation, its proof and a choice of services."""
    print(
        "1. Which input does the function use?",
        "No is a language for describing programs and proofs. This Python",
        "example models a tiny part of it. Start with a familiar calculation.",
        sep="\n",
    )
    print("(lambda f: f(0))(lambda x: x) gives", (lambda f: f(0))(lambda x: x))
    print(
        "The first function calls its input on zero. The second returns its input.",
        "term = program()    # build the calculation as a tree of Python objects",
        "Lit(0) represents zero. App(f, Lit(0)) represents a call to f. Lam builds",
        "a function. Abs links a parameter, a Name object, to its uses.",
        sep="\n",
    )
    term = program()
    print(
        "No uses numbers called de Bruijn indices to record how far back to look.",
        "Read (λ. body) as a function, (f x) as f(x), and #0 as the nearest",
        "parameter. So (λ. #0) returns its input. Plain 0 is still the number zero.",
        "The display leaves out parameter types and binder sorts. The tree keeps them.",
        "Can we change names to distances and back without changing the program?",
        "to_indices replaces variable references with distances. from_indices",
        "gives each parameter a new name and links its uses back to it.",
        sep="\n",
    )
    print("from_indices(to_indices(term)) == term gives", from_indices(to_indices(term)) == term)

    print("\n2. Will the result still have the type BASE, meaning a number, at each step?")
    print("A proof records why the type is correct. derive builds the first proof.")
    proof = derive(term)
    print("proof = derive(term)")
    print("verify(term, proof) == BASE gives", verify(term, proof) == BASE)
    print("preservation(term, proof) carries the proof along as each call runs.")
    print("OfApp is the rule for a call and OfLit is the rule for a number.")
    trace = list(preservation(term, proof))
    for step, step_proof in trace:
        if verify(step, step_proof) != BASE:
            raise RuntimeError("This step lost the original type")
        print(f"{display(to_indices(step)):<25} BASE by {type(step_proof).__name__}")
    final_term, final_proof = trace[-1]
    print("Final evidence", final_proof)
    print("Both calls have disappeared. The proof now needs just the rule for zero.")

    # We deliberately supply the same x that the inner function uses locally.
    # Accidentally making the local x refer to itself would give (#0 #0).
    print("\n3. In lambda x: f(x), replace f with an outside function also called x.")
    f, x = Name("f"), Name("x")
    body = Abs(f, Lam(BASE, Abs(x, App(f, x))))
    applied = body.instantiate(x)
    print(
        "from nominal_sets import Name, Abs, support",
        "from nominal_sets.no_lf import BASE, Lam, App, to_indices",
        'f, x = Name("f"), Name("x")',
        "body = Abs(f, Lam(BASE, Abs(x, App(f, x))))",
        "applied = body.instantiate(x)",
        "The outer Abs makes f a slot to fill. The inner Abs marks the local input.",
        "Give to_indices the list of outside names, nearest first.",
        sep="\n",
    )
    print("display(to_indices(applied, [x])) gives", display(to_indices(applied, [x])))
    print("#1 skips the local input to find the outside function. #0 reads that input.")
    print("Does support still find the outside name?")
    print("support(applied) == {x} gives", support(applied) == {x})

    # The full indexed proof is available as display(proof_tree) in the shell.
    evidence = open_result()
    proof_tree = db.encode(evidence)
    print(
        "Try the same counting in a proof. In (lambda x: f(x))(y) the names",
        "f and y come from outside. The function adds a local name x.",
        "Each name has a matching assumption about its type.",
        "Call them hf, hx and hy. Where is hf inside the function? Count from zero.",
        "The helper open_result declares f, y, hf, hy and then x and hx.",
        "Counting backwards gives [hx, x, hy, hf, y, f]. Skip three to reach hf at #3.",
        sep="\n",
    )
    print("Does the proof from open_result() survive conversion both ways?", db.decode(proof_tree) == evidence)

    print(
        "\n4. One ticket for trip 17 buys a seat or a refund. Can we offer both?",
        "We can also check how often a program uses each input. A ticket",
        "must be used exactly once on whichever path the passenger takes.",
        "from nominal_sets import no_core as lf, free_counts",
        "Here lf models choices. lf.Pair lists alternatives.",
        "lf.With describes their types. Each choice must use the ticket once.",
        sep="\n",
    )
    service, goal = redeem()
    lf.check(service, goal)
    desk, ticket = Name("desk"), Name("ticket")
    offered = lf.App(lf.App(lf.App(service, 17), desk), ticket)
    choices = lf.whnf(offered)
    print(
        "service, goal = redeem()    # the program and its promised type",
        "lf.check(service, goal) passed. Now supply the trip, desk and ticket.",
        "Each lf.App supplies one argument. Read the innermost call first.",
        'desk, ticket = Name("desk"), Name("ticket")',
        "offered = lf.App(lf.App(lf.App(service, 17), desk), ticket)",
        "choices = lf.whnf(offered)    # evaluate just until the pair is visible",
        "Count mentions of the ticket across both alternatives.",
        sep="\n",
    )
    print("free_counts(choices)[ticket] gives", free_counts(choices)[ticket])
    print("lf.Proj picks the first or second alternative. Try each separately.")
    for side, label in (("fst", "seat"), ("snd", "refund")):
        answer = lf.whnf(lf.Proj(side, choices))
        assert answer == lf.App(lf.Proj(side, desk), ticket)
        print(f'lf.Proj("{side}", choices) selects a {label}. Ticket uses on this path =',
              free_counts(answer)[ticket])
    print("The offer mentions the ticket twice. A passenger takes only one path.")
    return {"term": term, "proof": proof, "trace": trace,
            "final_term": final_term, "final_proof": final_proof,
            "f": f, "x": x, "body": body, "applied": applied,
            "evidence": evidence, "proof_tree": proof_tree, "service": service, "goal": goal,
            "desk": desk, "ticket": ticket, "offered": offered, "choices": choices}
