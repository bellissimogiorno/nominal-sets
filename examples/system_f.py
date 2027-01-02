"""Give a function its own type, then add two numbers made from functions.

Try python -m examples system_f --shell from the source directory. Start at
main(). The objects below are Python records describing programs in System F.
Python builds the records and the System F interpreter evaluates them.

Compare the original Haskell code in Murdoch J. Gabbay's nom package.
https://github.com/bellissimogiorno/nominal/blob/master/src/Language/Nominal/Examples/SystemF.hs

For the step-first encoding of numbers see the second variant in
Jean-Yves Girard, Proofs and Types, §11.5.1.
https://www.paultaylor.eu/stable/prot.pdf#page=96

Try the exercises in README.md#system_f
https://github.com/bellissimogiorno/nominal-sets/blob/main/examples/README.md#system_f

Follow a type check and a reduction in ../docs/SYSTEM_F.md
https://github.com/bellissimogiorno/nominal-sets/blob/main/docs/SYSTEM_F.md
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

from nominal_sets import Abs
from nominal_sets.system_f import (
    App, Arrow, Lam, TApp, TLam, Term, TypingError, check, church, decode_church,
    lam, nat, normalise, pretty, reductions, suc, tall, tlam, tvar, type_of, var,
)


WALKTHROUGH = "docs/SYSTEM_F.md"

TRY = (
    "decode_church(add(three, three))",
    "6",
    "Start with three and count up three times. What if you start at zero instead?",
)


def _explicit_identity() -> TLam:
    """Choose a type X, then take an x of that type and return it."""
    a = tvar("X")
    x = var("x", a)
    # Abs links each parameter with the places where its name is used.
    # The outer parameter X occurs even in the type recorded inside x.
    return TLam(Abs(a.name, Lam(a, Abs(x.name, x))))


# The Haskell example calls the identity's type "transform". The first
# builder makes the two Abs objects by hand. The second uses tlam and lam,
# which supply fresh variables to the Python functions building the bodies.
transform = tall("X", lambda a: Arrow(a, a))
id_trm = _explicit_identity()
id_trm2 = tlam("X", lambda a: lam("x", a, lambda x: x))

# Any x with this type accepts a type argument. Choosing its own type
# means the resulting function accepts x as a value.
selfapp = lam("x", transform, lambda x: App(TApp(x, transform), x))

# To represent one, take a function s and a starting value z, then call s(z).
one = tlam("X", lambda a: lam(
    "s", Arrow(a, a), lambda s: lam("z", a, lambda z: App(s, z))
))


def add(m: Term, n: Term) -> Term:
    """Build a program which counts up m times starting at n."""
    # A numeral repeats any step that preserves the type of its input.
    # Here the input is itself a numeral and each step adds one.
    iterate = TApp(m, nat)
    add_m = App(iterate, suc)
    return App(add_m, n)


def main() -> dict[str, object]:
    """Follow a choice of type and a choice of value through two calculations."""
    print("1. Can a function that returns its input take itself as that input?")
    identity = lambda x: x
    print("identity = lambda x: x")
    print("identity(identity) is identity gives", identity(identity) is identity)
    print("System F is a small language where we can give a function a type")
    print("before giving it a value. Let's build the same idea as Python data.")

    print(
        "\n2. Give the identity function two parameters.",
        "from nominal_sets.system_f import tlam, lam, pretty, type_of, TApp, App",
        'id_trm2 = tlam("X", lambda a: lam("x", a, lambda x: x))',
        "tlam builds a TLam for the type parameter X. In Python, a stands for X.",
        "lam builds a Lam for a value x of that type. Its body returns x.",
        "Each builder uses an Abs object to link a parameter to its uses.",
        "Read ΛX. as ‘choose a type X’ and λx:X. as ‘take an x of type X’.",
        sep="\n",
    )
    print("pretty(id_trm2) gives", pretty(id_trm2))
    print("Read ∀ as ‘for any’ and X → X as ‘take an X, return an X’.")
    print("transform = type_of(id_trm2)    #", pretty(type_of(id_trm2)))
    print("The file also builds id_trm using Abs directly. Same function?", id_trm == id_trm2)
    renamed = tlam("A", lambda a: lam("y", a, lambda y: y))
    print("Rename X and x to A and y. Does", pretty(renamed), "still compare equal?", renamed == id_trm2)
    print("Both versions return the input. Only the local names have changed.")

    # Check that the general self-application also has the promised type.
    check(selfapp, Arrow(transform, transform))
    print(
        "\n3. Supply the function's own type, then the function itself.",
        "TApp builds a type choice, written in brackets. App builds a call,",
        "written with a space. Read f[A] x as choosing A and then calling with x.",
        sep="\n",
    )
    example = App(TApp(id_trm2, transform), id_trm2)
    print(
        "example = App(TApp(id_trm2, transform), id_trm2)",
        "from nominal_sets.system_f import reductions",
        "reductions(example) shows what is left after each step.",
        sep="\n",
    )
    for label, term in zip(("Initial term", "Type step", "Term step"),
                           reductions(example), strict=True):
        check(term, transform)
        print(f"{label:<14}{pretty(term)}")
    print(
        "The type step fills in X. The term step fills in x, returning the identity.",
        "Polymorphic means usable at many types. Can we leave the type unspecified?",
        "type_of(App(id_trm2, id_trm2))",
        sep="\n",
    )
    try:
        type_of(App(id_trm2, id_trm2))
    except TypingError as error:
        print(f"Rejected because the {error}")

    print(
        "\n4. Can a function stand for a number?",
        "A Church numeral takes a type X, a step function s and a starting",
        "value z of type X. One step gives s(z). The answer also has type X.",
        "For three, expect s(s(s(z))). In System F we write that as s (s (s z)).",
        "from nominal_sets.system_f import church, normalise, decode_church",
        "three = church(3)    # build a program from a Python integer",
        "normalise simplifies the program fully. decode_church counts calls to s.",
        "In this file add(m, n) repeats the step ‘add one’ m times, starting at n.",
        sep="\n",
    )
    three = church(3)
    total = add(church(2), three)
    for label, name, expression in (
        ("Can you count the calls to s after the last dot?", "three", three),
        ("total = add(church(2), three)    # count up twice from three", "total", total),
    ):
        inferred = type_of(expression)
        assert inferred == nat
        result = normalise(expression)
        print(label)
        print(f"pretty(normalise({name})) gives", pretty(result))
        print("Decoded as", decode_church(result))

    return {"identity": identity, "id_trm": id_trm, "id_trm2": id_trm2,
            "transform": transform, "renamed": renamed, "example": example,
            "three": three, "total": total}
