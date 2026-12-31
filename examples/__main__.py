"""Run python -m examples from the folder containing pyproject.toml.

Choose a lesson with --list. Add --shell to keep its objects at a Python
prompt, for example python -m examples functions --shell. The source
runner uses src/ directly.

Choose a lesson in README.md
https://github.com/bellissimogiorno/nominal-sets/blob/main/examples/README.md
"""
import argparse
from functools import partial
from pathlib import Path
import runpy
import sys


HERE = Path(__file__).resolve().parent
PYTHON = "py -3" if sys.platform == "win32" else "python3"
DEMOS = {
    "route": "Start here. Change two stops in a list and leave a button label alone.",
    "functions": "Change a value remembered by a Python function.",
    "private_graph": "Reuse a path twice. Which stops should the two paths share?",
    "assembly": "Trace a tiny program that stores two numbers and swaps their names.",
    "automata": "Which session ID did a log checker forget?",
    "shifts": "How soon can two workers return in the opposite order?",
    "rotation": "Do two cameras see the same repeating signal?",
    "parcels": "Which pair of parcels came out in the opposite order?",
    "checkpoints": "Did the hikers retrace their steps? Compare two scanners.",
    "balances": "Move crates between depots and check that none disappear.",
    "intervals": "Can a booking app reuse an earlier check for room clashes?",
    "logic": "Test a rule for infinitely many possible names.",
    "idealised_eutxo": "A counter reads 7. Can a transaction change it to 9?",
    "pi": "Send a private reply, then let two senders race for one receiver.",
    "pi_fm": "Can a listener tell whether a sender reused an address?",
    "untyped_lambda": "Give a function two inputs and see how it keeps the first.",
    "system_f": "Check what a function can accept, then calculate 2 + 3.",
    "no_lf": "Count back to a variable with de Bruijn indices. Use a ticket once.",
    "loop": "Which 2 stops the loop? Why does one edit turn 16 into 32?",
}


def shell(lesson, objects):
    """Reuse this run's objects. Rebuilding them would create different names."""
    import code
    import pydoc
    from textwrap import fill

    import nominal_sets
    from nominal_sets import Abs, Name, support

    # A reader can repeat the printed steps using the same imports and helpers.
    # Keep help and exit available even when Python starts with -S.
    session = {key: value for key, value in lesson.items() if not key.startswith("_")}
    session.update(objects)
    session.update(__name__="__main__", nominal_sets=nominal_sets, Name=Name, Abs=Abs,
                   support=support, help=pydoc.help, exit=sys.exit, quit=sys.exit)
    expression, expected, explanation = lesson["TRY"]
    print("\nYou are now in Python. The lesson's imports and functions are ready.")
    print(fill("You can inspect " + ", ".join(objects) + ".", width=78))
    print("At >>> type the next line and press Enter.")
    print(expression)
    print("Expect", expected)
    print(explanation)
    print("Use dir() to see what's available. Type exit() to return to the terminal.", flush=True)
    # The guide includes Unicode in its expected answers. Accept the
    # complete UTF-8 examples on a pipe, preserving a real terminal's input.
    if hasattr(sys.stdin, "reconfigure") and not sys.stdin.isatty():
        sys.stdin.reconfigure(encoding="utf-8")
    code.interact(banner="", exitmsg="", local=session)


def _parser(**options):
    """Direct scripts and the catalogue share the same interpreter requirements."""
    if sys.version_info < (3, 10):
        raise SystemExit("Use Python 3.10 or newer.")
    # Redirected output may otherwise lose the arrows and Greek letters.
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(allow_abbrev=False, **options)
    action = parser.add_mutually_exclusive_group()
    action.add_argument("--shell", action="store_true", help="stay in Python with this lesson's values")
    return parser, action


def _run_lesson(lesson, *, interactive, directory, program=None):
    """Run main exactly once, with the same signposts for every way in."""
    name = Path(lesson["__file__"]).stem
    print(f"\n--- {name} ---")
    print(f"Running {directory}/{name}.py")
    print("Open that file at main() to follow along.\n")
    objects = lesson["main"]()
    if guide := lesson.get("WALKTHROUGH"):
        print(f"Walkthrough in {(Path(directory).parent / guide).as_posix()}.")
        if section := lesson.get("SECTION"):
            print(f'Look for the heading "{section}".')
    if interactive:
        print(f"More things to try in {directory}/README.md under {name}.")
        shell(lesson, objects)
    elif program is None:
        # A direct script can have been launched from any working directory.
        print(f"\nTo experiment, run this beside pyproject.toml in {HERE.parent}")
        print(f"{PYTHON} examples/{name}.py --shell")
    else:
        command = program if name == "route" else f"{program} {name}"
        print(f"\nTry it yourself with {command} --shell")


def _check_loaded_package(expected, filename):
    """Changing sys.path cannot replace modules imported during Python startup."""
    if "nominal_sets" not in sys.modules:
        return
    loaded = getattr(sys.modules["nominal_sets"], "__file__", None)
    if loaded and Path(loaded).resolve() == expected.resolve():
        return
    # Keep one consistent set of Name classes. Never unload a package that
    # other objects in the original process may still depend on.
    import subprocess

    print("Python already loaded another copy of Nominal Sets. "
          "Restarting the lesson with the local src/ folder.", file=sys.stderr, flush=True)
    raise SystemExit(subprocess.call([sys.executable, "-I", "-S", "-B", "-X", "utf8",
                                      str(filename), *sys.argv[1:]]))


def _use_source(filename):
    """Keep a partial checkout from silently falling back to an older installation."""
    source = HERE.parent / "src"
    expected = source / "nominal_sets" / "__init__.py"
    if not expected.is_file():
        raise SystemExit(f"Incomplete source tree. Restore {expected}.")
    _check_loaded_package(expected, filename)
    sys.path.insert(0, str(source))


def prepare_script(filename):
    """Handle a direct script's options before it imports the library.

    Return a runner for the second guard, when main and TRY are defined.
    Ordinary imports execute neither guard and leave sys.path alone.
    """
    name = Path(filename).stem
    parser, _ = _parser(
        description=DEMOS.get(name),
        epilog=f"Open examples/{name}.py at main() and follow the steps. "
               "From the folder containing pyproject.toml, "
               "run python -m examples --list for the full catalogue.",
    )
    args = parser.parse_args()
    # A direct launch can test a matching installation. An older wheel may
    # lack the very names this lesson needs, so select the source *before*
    # importing nominal_sets. The catalogue always uses the checkout.
    from importlib.metadata import PackageNotFoundError, distribution
    from importlib.util import find_spec

    root = HERE.parent
    expected = (root / "VERSION").read_text(encoding="ascii").strip()
    try:
        package = distribution("nominal-sets")
    except PackageNotFoundError:
        package = None
    reason = ""
    if package is not None and package.version != expected:
        reason = f"Installed Nominal Sets {package.version} differs from lesson version {expected}."
    elif package is not None:
        # An old checkout on PYTHONPATH can supply the code while a wheel
        # later on the path supplies plausible matching version metadata.
        installed = Path(str(package.locate_file("nominal_sets/__init__.py")))
        _check_loaded_package(installed, filename)
        if "nominal_sets" not in sys.modules:
            spec = find_spec("nominal_sets")
            if not spec or not spec.origin or Path(spec.origin).resolve() != installed.resolve():
                reason = "The import path does not match the installed package metadata."
    if package is None or reason:
        _use_source(filename)
        if reason:
            print(reason, "Using the local src/ folder.", file=sys.stderr)
    return partial(_run_lesson, interactive=args.shell, directory=HERE.as_posix())


def main():
    """Run the catalogue using the checkout beside these examples."""
    program = f"{PYTHON} -m examples"
    directory = "examples"
    catalogue = "\n".join(f"{name:18} {topic}" for name, topic in DEMOS.items())
    parser, action = _parser(
        prog=program, formatter_class=argparse.RawDescriptionHelpFormatter,
        description=f"Run a lesson offline, without installing anything.\n"
                    f"Start with {directory}/route.py. Open it at main() as you read.",
        epilog=f"""Try these commands, one at a time.
  {program}                    Fill in two stops in a list.
  {program} --shell            Try your own stops at a Python prompt.
  {program} --list             See what each lesson teaches.
  {program} functions --shell  Experiment with a real Python closure.
  {program} loop --shell       Which 2 stops the loop? No ONNX needed.

Choose a lesson with {program} NAME --shell
{catalogue}""",
    )
    parser.add_argument("example", nargs="?", help="lesson name from --list (default: route)")
    action.add_argument("--list", action="store_true", help="list examples with descriptions")
    action.add_argument("--all", action="store_true", help=f"run all {len(DEMOS)} examples")
    if Path.cwd() != HERE.parent:
        print(f"For the paths and commands below, open a terminal beside pyproject.toml in\n  {HERE.parent}")
    args = parser.parse_args()
    if args.example is not None and (args.list or args.all):
        parser.error(f"Choose a single lesson with {program} functions or {program} functions --shell.")
    if args.list:
        print(f"Choose a lesson by name. For example, run {program} functions --shell")
        print(catalogue)
        return

    name = "route" if args.example is None else args.example.removesuffix(".py").replace("-", "_")
    if name not in DEMOS:
        from difflib import get_close_matches

        match = get_close_matches(name, DEMOS, n=1, cutoff=0.5)
        option = " --shell" if args.shell else ""
        hint = f" Try {program} {match[0]}{option}." if match else ""
        parser.error(f"Unknown example {args.example!r}.{hint} Run {program} --list to see the examples.")
    # A launch by path also needs the project root for imports from examples.
    sys.path.insert(0, str(HERE.parent))
    _use_source(__file__)
    for example in (DEMOS if args.all else (name,)):
        lesson = runpy.run_path(str(HERE / f"{example}.py"))
        _run_lesson(lesson, interactive=args.shell, directory=directory, program=program)
    if not args.shell:
        print(f"Choose another lesson with {program} --list. Walkthroughs in {directory}/README.md.")


if __name__ == "__main__":
    main()
