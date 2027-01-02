"""Which 2 stops the loop?

Run python -m examples loop --shell beside pyproject.toml.
Start at main(). Try changing the last argument of condition().

The prefix operation in ONNX pull request 9241 inspired this example.
We model just one comparison and deliberately leave one use unchanged.
https://github.com/onnx/onnx/pull/9241

Try the exercises in README.md#loop
https://github.com/bellissimogiorno/nominal-sets/blob/main/examples/README.md#loop

Follow the loop one pass at a time in ../docs/LOOP.md
https://github.com/bellissimogiorno/nominal-sets/blob/main/docs/LOOP.md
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

from nominal_sets import Abs, Name, alpha_eq

WALKTHROUGH = "docs/LOOP.md"

TRY = (
    "run(before, 1), run(captured, 1)",
    "(16, 8)",
    "Now try run(renamed, 1). Which two versions read the constant?",
)


# These two ordinary Python functions are the opening puzzle in docs/LOOP.md.
# They show just the choice of limit, independently of the model below.
def old_limit(N):
    p_N = 2
    return p_N


def new_limit(p_N):
    p_p_N = 2
    return p_N  # The deliberately missed rename.


def condition(input_name: str, constant_name: str, operand: str) -> Abs:
    """Build i < operand. Only the input and the constant can supply the limit."""
    if any(type(label) is not str for label in (input_name, constant_name, operand)):
        raise TypeError("Give the input, constant and operand names as strings.")
    if not input_name or not constant_name or input_name == constant_name:
        raise ValueError("Give the input and constant distinct, nonempty names.")

    if "i" in (input_name, constant_name):
        raise ValueError("The name 'i' is reserved for the pass number.")

    # Resolve the spelling in this version of the graph. Reuse the Name
    # of the chosen definition wherever the comparison reads its value.
    parameter = Name(input_name)
    limit = Name(constant_name)
    scope = {input_name: parameter, constant_name: limit}
    if operand not in scope:
        raise ValueError(f"Unknown operand {operand!r}. Choose {input_name!r} or {constant_name!r}.")
    iteration = Name("i")
    test = ("Less", iteration, scope[operand])
    return Abs(parameter, Abs(limit, Abs(iteration, test)))


def spellings(term: Abs) -> tuple[str, str, str]:
    """Read back the three labels supplied to condition(), in the same order."""
    parameter, inner = term.open()
    limit, body = inner.open()
    _, test = body.open()
    # The last item of ("Less", iteration, operand) is the name being read.
    return parameter.hint, limit.hint, test[2].hint


def run(term: Abs, n: int) -> int:
    """Run a term built by condition(). Double once per pass, up to 1,000 passes."""
    if type(n) is not int:
        raise TypeError("Use an integer for N.")
    # Compare the shape before passing in numbers. If i and the input both
    # happen to be zero, comparing their values would miss a swapped use.
    if not (alpha_eq(term, condition("input", "constant", "constant"))
            or alpha_eq(term, condition("input", "constant", "input"))):
        raise ValueError("Expected a Less test of the pass number against the input or constant.")
    # Supply the input and the local constant once. Only i changes.
    step = term.instantiate(n).instantiate(2)
    state = 2
    for i in range(1000):
        state = state + state
        _, current, bound = step.instantiate(i)
        if current >= bound:
            return state
    raise ValueError("The loop still wants to continue after 1,000 passes. Try a smaller N.")


def main() -> dict[str, object]:
    before = condition("N", "p_N", "p_N")
    renamed = condition("p_N", "p_p_N", "p_p_N")
    captured = condition("p_N", "p_p_N", "p_N")

    print(
        "Which 2 stops the loop?",
        "Two functions, old_limit and new_limit, both end with return p_N.",
        "In old_limit, p_N is always 2. In new_limit, p_N is your input.",
        sep="\n",
    )
    print("old_limit(2), new_limit(2)  give", (old_limit(2), new_limit(2)))
    print("old_limit(3), new_limit(3)  give", (old_limit(3), new_limit(3)))
    print(
        "\nThe original (before) and the correct rename (renamed) use the fixed 2.",
        "The faulty rename (captured) uses your input.",
        "Start at 2. Each pass doubles the value. Passes 0, 1 and 2 give 4, 8 and 16.",
        "The limit is the last pass number for the inputs below.",
        " N    before    renamed    captured",
        sep="\n",
    )
    for n in (2, 1, 0, 3):
        print(f"{n:2}  {run(before, n):8}  {run(renamed, n):9}  {run(captured, n):10}")

    print("At N = 2 the fault is hidden. At N = 1, captured stops on pass 1 at 8.")
    print("At N = 0 it still doubles once. At N = 3 it runs an extra pass, reaching 32.")

    print("\nCan we spot the change without trying any inputs?")
    print("alpha_eq checks whether the loop still reads the same definition.")
    print("alpha_eq(before, renamed)  gives", alpha_eq(before, renamed))
    print("alpha_eq(before, captured)  gives", alpha_eq(before, captured))
    print("Did the names actually change? Read the input, the constant and the use.")
    print("spellings(before)   gives", spellings(before))
    print("spellings(renamed)  gives", spellings(renamed))
    print("spellings(captured) gives", spellings(captured))
    return {"before": before, "renamed": renamed, "captured": captured}
