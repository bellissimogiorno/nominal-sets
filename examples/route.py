"""Fill in two stops together without changing the text on a button.

From the folder containing pyproject.toml run python -m examples route --shell.
Start at main(). Try different stops at the prompt after the lesson.

For the mathematics behind the template see Murdoch J. Gabbay,
Foundations of nominal techniques, §3 on name abstraction.
https://doi.org/10.2178/bsl/1305810911

Try the exercises in README.md#route
https://github.com/bellissimogiorno/nominal-sets/blob/main/examples/README.md#route

Learn how a template binds a name in ../docs/CORE.md#names-in-python-data
https://github.com/bellissimogiorno/nominal-sets/blob/main/docs/CORE.md#names-in-python-data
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

from nominal_sets import Abs, Name, support

WALKTHROUGH = "docs/CORE.md"
SECTION = "Names in Python data"

TRY = (
    'route.instantiate("work")',
    "{'hops': ['work', 'park', 'work'], 'button': 'start'}",
    'Try route.instantiate("work")["button"]. Why does it still say start?',
)


def make_route():
    """One place is still undecided. Reuse its marker at both ends."""
    start = Name("start")
    route = Abs(start, {"hops": [start, "park", start], "button": "start"})
    return start, route


def main() -> dict[str, object]:
    print('A round trip starts and ends at home. The button must still say "start".')
    print('How can we fill in both stops and leave the button alone?')

    start, route = make_route()
    print(
        "\n1. Make one marker and put it in two places.",
        "from nominal_sets import Abs, Name",
        'start = Name("start")',
        'route = Abs(start, {"hops": [start, "park", start], "button": "start"})',
        "Name makes a marker. The list uses start twice. The button uses plain text.",
        "Abs binds the marker. This means both uses are slots in one template.",
        sep="\n",
    )

    print('\n2. Fill in the slots. What kind of value comes back?')
    print('route.instantiate("home")')
    print(route.instantiate("home"))
    print('The result is an ordinary dictionary. The template stays ready to use.')

    print('\n3. Where would the trip end if we started at school?')
    print('route.instantiate("school")')
    print(route.instantiate("school"))
    print('Both stops changed together. The button kept its text.')

    other = Name("start")
    mixed = Abs(start, [start, other])
    print('\n4. Would a new marker with the same spelling work for the return trip?')
    print('other = Name("start")')
    print('start == other  gives', start == other)
    print('mixed = Abs(start, [start, other])')
    print('mixed.instantiate("home") == ["home", other]  gives',
          mixed.instantiate("home") == ["home", other])
    print(
        "Only the first slot was filled. The second marker is still free.",
        "from nominal_sets import support",
        "support finds the free names. Is other the only one?",
        sep="\n",
    )
    print('support(mixed) == {other}  gives', support(mixed) == {other})
    return {"start": start, "route": route, "other": other, "mixed": mixed}
