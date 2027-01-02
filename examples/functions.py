"""Change what a Python function remembers, then put it into a template.

Run python -m examples functions --shell beside pyproject.toml.
Start at main(). The shell keeps the actual local function pair alive.

For the rule that changes the function while preserving its argument
see Murdoch J. Gabbay, Foundations of nominal techniques, Theorem 2.33.
https://doi.org/10.2178/bsl/1305810911

Try the exercises in README.md#functions
https://github.com/bellissimogiorno/nominal-sets/blob/main/examples/README.md#functions

Explore closures in ../docs/FUNCTIONS.md
https://github.com/bellissimogiorno/nominal-sets/blob/main/docs/FUNCTIONS.md

Follow the last experiment in ../docs/FUNCTIONS.md#can-a-function-itself-fill-a-slot
https://github.com/bellissimogiorno/nominal-sets/blob/main/docs/FUNCTIONS.md#can-a-function-itself-fill-a-slot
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

from nominal_sets import Abs, Name, closure, support, supported, swap

WALKTHROUGH = "docs/FUNCTIONS.md"

TRY = (
    'renamed(y) == (y, y)',
    'True',
    'Now try pair(y) == (x, y). The original function is still available.',
)


def remember(sender):
    return lambda recipient: (sender, recipient)


def main() -> dict[str, object]:
    print("A function returns two values. It remembers one and you supply the other.")
    print("If both values happen to be the same, can you change just the first?")

    x, y = Name("x"), Name("y")
    pair = remember(x)
    print(
        "\n1. Start with an ordinary Python lambda.",
        "from nominal_sets import Abs, Name, closure, support, supported, swap",
        'x, y = Name("x"), Name("y")',
        "def remember(sender):",
        "    return lambda recipient: (sender, recipient)",
        "",
        "pair = remember(x)",
        "Each Name is a distinct marker. The lambda keeps the sender supplied",
        "to remember. Here that sender is x. This function is a closure.",
        sep="\n",
    )
    print('pair(x) == (x, x)  gives', pair(x) == (x, x))
    print('Swapping the markers in the finished tuple would change both entries.')
    print('swap(pair(x), x, y) == (y, y)  gives', swap(pair(x), x, y) == (y, y))

    # Opening wraps the function. The original closure cell stays intact.
    fresh, opened = Abs(x, pair).open()
    print(
        "\n2. Change what the function remembers before you call it.",
        "fresh, opened = Abs(x, pair).open()",
        "Abs marks x as replaceable. open() gives us a new, unused name",
        "and a callable that uses it. The caller still controls the second slot.",
        sep="\n",
    )
    print('opened(x) == (fresh, x)  gives', opened(x) == (fresh, x))
    print('pair(x) == (x, x)  gives', pair(x) == (x, x))

    # Declaring the complete dependency lets open_at check that y is safe.
    bound = Abs(x, supported(pair, x))
    renamed = bound.open_at(y)
    print(
        "\n3. Can we choose y ourselves?",
        "bound = Abs(x, supported(pair, x))",
        "supported is our promise that x is the only name pair depends on.",
        "After Abs binds x, support lists the remaining outside names.",
        sep="\n",
    )
    print('support(bound)  gives', support(bound), '  an empty set')
    print('No other name can be confused with y here, so open_at allows it.')
    print('renamed = bound.open_at(y)')
    print('renamed(x) == (y, x)  gives', renamed(x) == (y, x))
    print('Read just the display labels with tuple(n.hint for n in renamed(x))')
    print(tuple(n.hint for n in renamed(x)))

    # An integer cannot take part in a swap of names. Store the remembered
    # data separately so the library can replace it without rewriting code.
    explicit = closure(lambda saved, arg: (saved, arg), x)
    with_number = Abs(x, explicit).instantiate(42)
    print(
        "\n4. What if you want the number 42 in the first slot?",
        "Make the remembered value explicit. closure supplies saved for you.",
        "explicit = closure(lambda saved, arg: (saved, arg), x)",
        "with_number = Abs(x, explicit).instantiate(42)",
        "instantiate fills the slot with data. You supply only the second item.",
        sep="\n",
    )
    print('with_number("hello")  gives', with_number("hello"))

    # Deliberately reuse x in two roles. The inner binder owns the x
    # written in the form. The callback already remembered its own x.
    field = Name("callback")
    form = Abs(field, Abs(x, (x, field)))
    filled_pair = form.instantiate(pair)
    ticket, (marker, incoming) = filled_pair.open()
    print(
        "\n5. Can a whole function fill a slot?",
        "A ticket system stores a ticket ID and a function to call later.",
        "The function pair already remembers x. What if we use that same",
        "x as the placeholder for the ticket ID?",
        'field = Name("callback")',
        "form = Abs(field, Abs(x, (x, field)))",
        "Read from the inside out. The tuple holds the ID and the function.",
        "The inner Abs binds x. The outer Abs lets us fill field first.",
        "filled_pair = form.instantiate(pair)",
        "We supplied pair without calling it. Now open the remaining Abs.",
        "ticket, (marker, incoming) = filled_pair.open()",
        "ticket is a fresh ID. marker is the first item in the tuple.",
        sep="\n",
    )
    print('marker == ticket and ticket != x  gives', marker == ticket and ticket != x)
    print('Which ID does the incoming function remember? Call it to find out.')
    print('incoming(ticket) == (x, ticket)  gives', incoming(ticket) == (x, ticket))
    print('The first item is still the original x. Only the argument is the new ID.')

    # Reuse the same form. This time choose a concrete ticket number.
    number, handler = filled_pair.instantiate(42)
    print('\nWhat if the ticket already has a number? Reuse the form with 42.')
    print('number, handler = filled_pair.instantiate(42)')
    print('number == 42  gives', number == 42)
    print('handler(number) == (x, 42)  gives', handler(number) == (x, 42))
    print('In step 4 we changed the remembered value. Here we filled the ID')
    print('slot and passed that ID to the function. It still remembers x.')
    return dict(x=x, y=y, pair=pair, fresh=fresh, opened=opened, bound=bound,
                renamed=renamed, explicit=explicit, with_number=with_number,
                field=field, form=form, filled_pair=filled_pair, ticket=ticket,
                marker=marker, incoming=incoming, number=number, handler=handler)
