"""Keep the first of two inputs, even when the second parameter has its name.

Try python -m examples untyped_lambda --shell from the source directory.
Start at main(). The final experiment compares a correct substitution with
the result of replacing letters without checking which parameter they use.

Compare the original Haskell code in Murdoch J. Gabbay's nom package.
https://github.com/bellissimogiorno/nominal/blob/master/src/Language/Nominal/Examples/UntypedLambda.hs

Try the exercises in README.md#untyped_lambda
https://github.com/bellissimogiorno/nominal-sets/blob/main/examples/README.md#untyped_lambda

See how substitution protects free names in ../docs/PROGRAMS.md#untyped-lambda-calculus
https://github.com/bellissimogiorno/nominal-sets/blob/main/docs/PROGRAMS.md#untyped-lambda-calculus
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

from nominal_sets import Abs, Name, alpha_eq, support
from nominal_sets.untyped_lambda import App, Lam, Var, lam, whnf


WALKTHROUGH = "docs/PROGRAMS.md"
SECTION = "Untyped lambda calculus"

TRY = (
    "whnf(App(result, Var(x))).name.hint",
    "'y'",
    "Now replace result with captured. Will the answer change?",
)


def main() -> dict[str, object]:
    """Compare Python calls with a program we can inspect one piece at a time."""
    print("1. Take two inputs, one at a time. Can you keep the first?")
    pick = lambda x: lambda y: x
    print(
        "pick = lambda x: lambda y: x",
        'pick("y") returns a function that remembers "y". Now call it with "z".',
        "The final x tells Python which input to return. The arrow shows the answer.",
        sep="\n",
    )
    print(f'pick("y")("z") → {pick("y")("z")!r}')

    print(
        "\n2. Build the same function as data so we can inspect its parameters.",
        "This tiny language has variables, functions and calls. We can build",
        "them without giving inputs types. That is what ‘untyped’ means here.",
        sep="\n",
    )
    x, y, z = Name("x"), Name("y"), Name("z")
    print(
        "from nominal_sets import Name, alpha_eq, support",
        "from nominal_sets.untyped_lambda import App, Var, lam, whnf",
        'x, y, z = Name("x"), Name("y"), Name("z")',
        "Each Name is a distinct marker. Var(x) represents a use of x.",
        "lam(y, body) builds Lam(Abs(y, body)). Abs links the parameter y",
        "to its uses in the body. The inner function below only uses x.",
        sep="\n",
    )
    keep_first = lam(x, lam(y, Var(x)))
    print(
        "keep_first = lam(x, lam(y, Var(x)))",
        "Read λx. as Python's lambda x followed by a colon. The body comes next.",
        "In this notation keep_first is λx.λy.x. A space means a call, so f y means f(y).",
        sep="\n",
    )

    # Deliberately pass the very same y that the inner function binds.
    print(
        "\n3. Supply y first. How will we tell it apart from the inner parameter y?",
        "App builds a call. Here whnf evaluates until it reaches a function",
        "waiting for input two.",
        sep="\n",
    )
    result = whnf(App(keep_first, Var(y)))
    print("result = whnf(App(keep_first, Var(y)))")
    # Choose a convenient name to display the parameter. The stored function
    # can use any local name that leaves its outside references intact.
    assert isinstance(result, Lam) and isinstance(result.binding, Abs)
    body = result.binding.open_at(z)
    assert isinstance(body, Var)
    print("We can display the local parameter as z. The first y stays free,")
    print("meaning it still refers to the name we supplied from outside.")
    print(f"(λx.λy.x) y → λ{z.hint}.{body.name.hint}")
    print("alpha_eq checks equality up to renaming local parameters.")
    print("alpha_eq(result, lam(z, Var(y))) →", alpha_eq(result, lam(z, Var(y))))

    print("\n4. Supply z second. Which input comes back?")
    answer = whnf(App(result, Var(z)))
    print("whnf(App(result, Var(z))) == Var(y) →", answer == Var(y))
    captured = lam(y, Var(y))
    wrong = whnf(App(captured, Var(z)))
    assert isinstance(answer, Var) and isinstance(wrong, Var)
    print(f"(λz.y) z → {answer.name.hint}    the first input")
    print("Just replacing x with y in λy.x would give λy.y.")
    print("captured = lam(y, Var(y))")
    print(f"(λy.y) z → {wrong.name.hint}    the second input")
    print("That mistake is called capture. The local parameter took over a name")
    print("from outside. Use support(result) to find the names that remain free.")
    print("Is the argument y still free?", y in support(result))
    print("Each answer is a Var. Read its display label with answer.name.hint.")
    return {"pick": pick, "x": x, "y": y, "z": z, "keep_first": keep_first,
            "result": result, "captured": captured, "answer": answer, "wrong": wrong}


def haskell_examples(x: Name, y: Name):
    """Two more reductions from Language.Nominal.Examples.UntypedLambda."""
    # (λx.x) y → y
    first = whnf(App(lam(x, Var(x)), Var(y)))
    # (λx.x y) x → x y. The x supplied as an argument stays free.
    second = whnf(App(lam(x, App(Var(x), Var(y))), Var(x)))
    return first, second
