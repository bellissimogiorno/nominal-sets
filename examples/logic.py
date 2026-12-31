"""Ask which badges are free when two are already in use.

Run python -m examples logic from the folder containing pyproject.toml.
Only the identity of a badge matters. Several badges can say "guest".

Why can one fresh badge stand for all the others? See Murdoch J. Gabbay,
Foundations of nominal techniques, Theorem 6.5.
https://doi.org/10.2178/bsl/1305810911

Try the exercises in README.md#logic
https://github.com/bellissimogiorno/nominal-sets/blob/main/examples/README.md#logic

Follow the finite search in ../docs/LOGIC.md
https://github.com/bellissimogiorno/nominal-sets/blob/main/docs/LOGIC.md
"""

# Direct launches by path or module can fall back to the adjacent source.
if __name__ == "__main__":
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from examples.__main__ import prepare_script
    _run = prepare_script(__file__)

from nominal_sets import Name, closure, equivariant, supported
from nominal_sets.logic import answers, exists, for_fresh, forall


WALKTHROUGH = "docs/LOGIC.md"

TRY = (
    "different(guest)(guest), different(guest)(admin)",
    "(False, True)",
    "The first call remembers guest. The second asks if the badge differs.",
)


def different(x: Name):
    """Make a yes-or-no test that remembers the first badge, x."""
    # Declaring x tells the search to try x itself as well as a new badge.
    return supported(lambda y: y != x, x)


def main() -> dict[str, object]:
    print("Two badges are reserved. Can we describe every badge still available,")
    print("including badges that have yet to be made?")
    print("\n1. Reserve two specific badges.")
    print("from nominal_sets import Name, closure, supported, equivariant")
    print("from nominal_sets.logic import answers, forall, exists, for_fresh")
    print('guest, admin = Name("guest"), Name("admin")')
    print("reserved = (guest, admin)")
    print("available = closure(lambda taken, x: x not in taken, reserved)")
    guest, admin = Name("guest"), Name("admin")
    reserved = (guest, admin)
    available = closure(lambda taken, x: x not in taken, reserved)
    print("closure remembers the tuple as taken. You supply just x when calling it.")
    print("available(guest) gives", available(guest))
    print('What if we print "guest" on a second badge?')
    print('available(Name("guest")) gives', available(Name("guest")))
    print("Each Name has its own identity. The printed text is just a hint.")

    print("\n2. Cover infinitely many badges with three checks.")
    print("result = answers(available)")
    result = answers(available)
    print("The answers function checks guest, admin and one fresh badge.")
    print("Fresh here means different from both badges the test remembers.")
    print("Every such badge passes the same membership test, so one covers them all.")
    print("The Answers object stores a default answer and the exceptions.")
    print("A set is cofinite if it includes all but finitely many badges.")
    print("result.cofinite gives", result.cofinite)
    print("Labels of the exceptions =", sorted(x.hint for x in result.exceptions))
    print("forall(available)     Is every name available?", forall(available))
    print("exists(available)     Is any name available?", exists(available))
    print("for_fresh(available)  Is every fresh name available?", for_fresh(available))

    print("\n3. Play a game. Can you always pick a badge different from mine?")
    print("def different(x):\n"
          "    return supported(lambda y: y != x, x)\n")
    print("supported tells the search that the test depends on the badge x.")
    print("equivariant says the whole game singles out no badge in advance.")
    print("Both are promises. Hiding a dependency can give the wrong answer.")
    print("Read forall (∀) as 'for every choice' and exists (∃) as 'there is a choice'.")
    print("\n∀x ∃y   I choose x first. Can you then find a different y?")
    print("forall(equivariant(lambda x: exists(different(x))))")
    print(forall(equivariant(lambda x: exists(different(x)))))
    print("You can always make another badge.")
    print("\n∃y ∀x   You pick y first. Can it differ from every x I could choose?")
    print("exists(equivariant(lambda y: forall(different(y))))")
    print(exists(equivariant(lambda y: forall(different(y)))))
    print("I can choose your very same badge. The order of the choices matters.")
    return {"guest": guest, "admin": admin, "reserved": reserved,
            "available": available, "result": result}


if __name__ == "__main__":
    _run(globals())
