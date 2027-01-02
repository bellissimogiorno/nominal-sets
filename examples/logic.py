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
    from pathlib import Path
    from runpy import run_path
    launcher = Path(__file__).resolve().with_name("__main__.py")
    if launcher.parent.name != "examples" or not launcher.is_file():
        raise SystemExit("Run this lesson in the full Nominal Sets source tree. "
                         "Keep the complete examples/ folder beside pyproject.toml, VERSION, src/ and optional/.")
    runner = run_path(str(launcher))
    raise SystemExit(runner["run_script"](__file__))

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
    print(
        "Two badges are reserved. Can we describe every badge still available,",
        "including badges that have yet to be made?",
        "",
        "1. Reserve two specific badges.",
        "from nominal_sets import Name, closure, supported, equivariant",
        "from nominal_sets.logic import answers, forall, exists, for_fresh",
        'guest, admin = Name("guest"), Name("admin")',
        "reserved = (guest, admin)",
        "available = closure(lambda taken, x: x not in taken, reserved)",
        sep="\n",
    )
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
    print(
        "The answers function checks guest, admin and one fresh badge.",
        "Fresh here means different from both badges the test remembers.",
        "Every such badge passes the same membership test, so one covers them all.",
        "The Answers object stores a default answer and the exceptions.",
        "A set is cofinite if it includes all but finitely many badges.",
        sep="\n",
    )
    print("result.cofinite gives", result.cofinite)
    print("Labels of the exceptions =", sorted(x.hint for x in result.exceptions))
    print("forall(available)     Is every name available?", forall(available))
    print("exists(available)     Is any name available?", exists(available))
    print("for_fresh(available)  Is every fresh name available?", for_fresh(available))

    print(
        "\n3. Play a game. Can you always pick a badge different from mine?",
        "def different(x):",
        "    return supported(lambda y: y != x, x)",
        "",
        "supported tells the search that the test depends on the badge x.",
        "equivariant says the whole game singles out no badge in advance.",
        "Both are promises. Hiding a dependency can give the wrong answer.",
        "Read forall (∀) as 'for every choice' and exists (∃) as 'there is a choice'.",
        "",
        "∀x ∃y   I choose x first. Can you then find a different y?",
        "forall(equivariant(lambda x: exists(different(x))))",
        sep="\n",
    )
    print(forall(equivariant(lambda x: exists(different(x)))))
    print(
        "You can always make another badge.",
        "",
        "∃y ∀x   You pick y first. Can it differ from every x I could choose?",
        "exists(equivariant(lambda y: forall(different(y))))",
        sep="\n",
    )
    print(exists(equivariant(lambda y: forall(different(y)))))
    print("I can choose your very same badge. The order of the choices matters.")
    return {"guest": guest, "admin": admin, "reserved": reserved,
            "available": available, "result": result}
