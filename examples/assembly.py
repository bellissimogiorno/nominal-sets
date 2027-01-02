"""Write two tiny programs that add the same numbers but return different sums.

Run python -m examples assembly from the folder containing pyproject.toml.
Start at main(). The helpers build instructions as Python objects, so
you can inspect a program before running it.

Compare the original Haskell code in Murdoch J. Gabbay's nom package.
https://github.com/bellissimogiorno/nominal/blob/master/src/Language/Nominal/Examples/Assembly1.hs
https://github.com/bellissimogiorno/nominal/blob/master/src/Language/Nominal/Examples/Assembly2.hs

Try the exercises in README.md#assembly
https://github.com/bellissimogiorno/nominal-sets/blob/main/examples/README.md#assembly

Trace the registers in ../docs/PROGRAMS.md#assembly
https://github.com/bellissimogiorno/nominal-sets/blob/main/docs/PROGRAMS.md#assembly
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

from nominal_sets.assembly import Add, Lit, Ret, Swp, Var, add, evaluate, normalise


WALKTHROUGH = "docs/PROGRAMS.md"
SECTION = "Assembly"

TRY = (
    'direct == add(Lit(1), Lit(2), double, hint="w")',
    "True",
    'Both can say "w". Each call to add gives its register a separate identity.',
)


def double(v: Var) -> Add:
    """Read the first sum twice, add the two copies and return that new sum."""
    return add(v, v, lambda w: Ret(w), hint="w")


def double_and_swap(v: Var) -> Add:
    """Exchange the registers just before the return instruction."""
    return add(v, v, lambda w: Swp(v, w, Ret(w)), hint="w")


def programs() -> tuple[Add, Add]:
    """Choose how to continue after storing 1 + 2 in the first register."""
    direct = add(Lit(1), Lit(2), double, hint="v")
    swapped = add(Lit(1), Lit(2), double_and_swap, hint="v")
    return direct, swapped


def main() -> dict[str, object]:
    print(
        "What could make a calculator return 3 after doubling 3?",
        "Our tiny assembly language gives the calculator one instruction at a time.",
        "A register is a named place to store a number.",
        "",
        "1. Build a program, then run it.",
        "from nominal_sets.assembly import Lit, Ret, Swp, add, evaluate, normalise",
        "simple = add(Lit(1), Lit(2), Ret)",
        "Lit wraps an integer. add builds an Add instruction and gives its sum",
        "a new register. Ret tells the calculator to return the sum and stop.",
        sep="\n",
    )
    simple = add(Lit(1), Lit(2), Ret)
    print("evaluate(simple) runs the program and returns", evaluate(simple))

    print(
        "\n2. Use the first sum twice. What number will the second register hold?",
        "def double(v):",
        '    return add(v, v, lambda w: Ret(w), hint="w")',
        "",
        'direct = add(Lit(1), Lit(2), double, hint="v")',
        "While building the program, add calls double with a Var object.",
        "This is a reference to the first register, v. The lambda gets the",
        "reference to the second, w. Each register has its own Name object.",
        "The hint is a label you can choose to help you read the program.",
        "When we run it, v holds 1 + 2 and w holds v + v.",
        sep="\n",
    )
    direct, swapped = programs()
    print("evaluate(direct) gives", evaluate(direct))

    print(
        "\n3. Insert an exchange before returning. What will Ret(w) read now?",
        "def double_and_swap(v):",
        '    return add(v, v, lambda w: Swp(v, w, Ret(w)), hint="w")',
        "",
        'swapped = add(Lit(1), Lit(2), double_and_swap, hint="v")',
        "Swp exchanges the two register names in the instructions that follow.",
        "The arrow shows the value returned by evaluate.",
        sep="\n",
    )
    print("  Return w                    →", evaluate(direct))
    print("  Swap v and w, then return w →", evaluate(swapped))
    print("So Ret(w) now reads the first sum, just as if we had written Ret(v).")

    # Compare whole programs. normalise rewrites register references without
    # computing the sums. The separately built programs can have fresh names.
    print(
        "\n4. Check that explanation without doing the arithmetic.",
        "normalise rewrites the later reads to remove swaps.",
        "read_first = add(Lit(1), Lit(2), lambda v: add(v, v, lambda w: Ret(v)))",
        sep="\n",
    )
    read_first = add(Lit(1), Lit(2), lambda v: add(v, v, lambda w: Ret(v)))
    print("normalise(swapped) == read_first gives", normalise(swapped) == read_first)
    print("The comparison checks which addition each read refers to.")
    print("Changing a local register's display label alone leaves that link intact.")
    return {"simple": simple, "direct": direct, "swapped": swapped, "read_first": read_first}
