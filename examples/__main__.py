"""Run python -m examples from the folder containing pyproject.toml.

Choose a lesson with --list. Add --shell to keep its objects at a Python
prompt, for example python -m examples functions --shell. The source
runner uses src/ directly.

Choose a lesson in README.md
https://github.com/bellissimogiorno/nominal-sets/blob/main/examples/README.md
"""
import argparse
from importlib import import_module
from pathlib import Path
import shlex
import sys


HERE = Path(__file__).resolve().parent
# A reader can use an unactivated virtual environment. Keep its interpreter
# in follow-up commands, even before a library has been selected.
PYTHON = ("& '" + sys.executable.replace("'", "''") + "'" if sys.platform == "win32"
          else shlex.quote(sys.executable))
if sys.flags.isolated:
    PYTHON += " -I"
else:
    for attribute, flag in (("ignore_environment", "-E"), ("no_user_site", "-s"), ("safe_path", "-P")):
        if getattr(sys.flags, attribute, False):
            PYTHON += " " + flag
# An isolated interpreter cannot import examples from the current directory.
BY_PATH = sys.flags.isolated or getattr(sys.flags, "safe_path", False)
CATALOGUE = PYTHON + (" examples/__main__.py" if BY_PATH else " -m examples")
DEMOS = {
    "route": "Start here. Change two stops. Keep the button label.",
    "functions": "Change a value remembered by a Python function.",
    "private_graph": "Reuse a path twice. Which stops should stay shared?",
    "assembly": "Store two numbers, then swap their register names.",
    "automata": "Which session ID did a log checker forget?",
    "shifts": "How soon can two workers return in the opposite order?",
    "rotation": "Do two cameras see the same repeating signal?",
    "parcels": "Which pair of parcels came out in the opposite order?",
    "checkpoints": "Did the hikers retrace their steps? Compare two scanners.",
    "balances": "Move crates between depots and check that none disappear.",
    "intervals": "Can a booking app reuse a check for room clashes?",
    "logic": "Test a rule for infinitely many possible names.",
    "idealised_eutxo": "A counter reads 7. Can a transaction change it to 9?",
    "pi": "Send a private reply. Race two senders for one receiver.",
    "pi_fm": "Can a listener tell whether a sender reused an address?",
    "untyped_lambda": "Give a function two inputs. How does it keep the first?",
    "system_f": "Check what a function can accept, then calculate 2 + 3.",
    "no_lf": "Find a variable by de Bruijn index. Use a ticket once.",
    "loop": "Which 2 stops the loop? Can one edit give 8, 16 or 32?",
    "aliases": "Who manages whom? Swap SQL aliases. Try all 16 choices.",
}


# Insertion order defines lesson numbers for both launchers.
BY_NUMBER = {str(n): name for n, name in enumerate(DEMOS, 1)}
SHORTCUTS = {"sql": "aliases", "who manages whom": "aliases", "which 2 stops the loop": "loop"}


def lesson_name(value):
    """Accept names, script filenames, lesson numbers and the two puzzle titles."""
    if value is None:
        return "route"
    name = value.strip().lower().removesuffix(".py").replace("-", "_")
    key = name.removeprefix("lesson ")
    return BY_NUMBER.get(key) or SHORTCUTS.get(name.removesuffix("?"), name)


def catalogue():
    return "\n".join(f"{name:18} {n:>2}  {DEMOS[name]}" for n, name in BY_NUMBER.items())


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
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(allow_abbrev=False, **options)
    action = parser.add_mutually_exclusive_group()
    action.add_argument("--shell", action="store_true", help="stay in Python with this lesson's values")
    return parser, action


def _run_lesson(name, *, interactive, directory, program=None):
    """Run main exactly once, with the same signposts for every way in."""
    # A later import at the prompt must reuse these same objects.
    lesson = vars(import_module(f"examples.{name}"))
    print(f"\n--- {name} ---")
    print(f"Running {directory}/{name}.py")
    print("Open that file at main() to follow along.\n")
    objects = lesson["main"]()
    if guide := lesson.get("WALKTHROUGH"):
        print(f"Walkthrough in {(Path(directory).parent / guide).as_posix()}.")
        if section := lesson.get("SECTION"):
            print(f'Look for the heading "{section}".')
    if follow_up := lesson.get("FOLLOW_UP"):
        key, invitation = follow_up
        print(f"\n{invitation}")
        if interactive:
            print("When you finish this lesson, type exit() at the Python prompt.")
        if program is None:
            print(f"Open a terminal beside pyproject.toml in {HERE.parent}")
        elif directory == "repository/examples":
            print("Use a terminal beside START-HERE.txt.")
        else:
            print("Use a terminal beside pyproject.toml.")
        command = program or CATALOGUE
        print(f"Run in your terminal\n  {command} {key} --shell")
    if interactive:
        print(f"More things to try in {directory}/README.md under {name}.")
        shell(lesson, objects)
    elif program is None:
        # A direct script can have been launched from any working directory.
        print(f"\nTo experiment, run this beside pyproject.toml in {HERE.parent}")
        print(f"{PYTHON} examples/{name}.py --shell")
    else:
        command = program if name == "route" else f"{program} {name}"
        print(f"\nTry it yourself\n  {command} --shell")


def _check_loaded_package(expected, filename, package="nominal_sets"):
    """Changing sys.path cannot replace modules imported during Python startup."""
    if package not in sys.modules:
        return
    loaded = getattr(sys.modules[package], "__file__", None)
    if loaded and Path(loaded).resolve() == expected.resolve():
        return
    # Keep one consistent set of Name classes. Never unload a package that
    # other objects in the original process may still depend on.
    import subprocess

    label = "Nominal Sets" if package == "nominal_sets" else package
    print(f"Python already loaded another copy of {label}. "
          "Restarting the lesson with the local src/ folder.", file=sys.stderr, flush=True)
    raise SystemExit(subprocess.call([sys.executable, "-I", "-S", "-B", "-X", "utf8",
                                      str(filename), *sys.argv[1:]]))


def _local_module(filename, name, path):
    if not path.is_file():
        raise SystemExit(f"Incomplete source tree. Restore {path}.")
    _check_loaded_package(path, filename, name)


def _use_source(filename):
    """Keep a partial checkout from silently falling back to an older installation."""
    source = HERE.parent / "src"
    _local_module(filename, "nominal_sets", source / "nominal_sets/__init__.py")
    sys.path.insert(0, str(source))


def _check_examples(filename, names):
    """The lessons and their SQL checker must all come from this checkout."""
    # A launch by path also needs the project root for imports from examples.
    sys.path.insert(0, str(HERE.parent))
    _local_module(filename, "examples", HERE / "__init__.py")
    for name in names:
        _local_module(filename, f"examples.{name}", HERE / f"{name}.py")
    if "aliases" in names:
        optional = HERE.parent / "optional"
        _local_module(filename, "optional", optional / "__init__.py")
        _local_module(filename, "optional.bindingcheck", optional / "bindingcheck/__init__.py")
        for name in ("core", "sql"):
            _local_module(filename, f"optional.bindingcheck.{name}", optional / f"bindingcheck/{name}.py")


def run_script(filename):
    """Start a lesson by its path, using the adjacent runner before any imports."""
    # A shortcut may have the name of a different lesson.
    name = Path(filename).resolve().stem
    parser, _ = _parser(
        description=DEMOS.get(name), formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=f"Open examples/{name}.py at main() and follow the steps.\n"
               f"For the full catalogue, open a terminal beside pyproject.toml in\n  {HERE.parent}\n"
               f"Then run\n  {CATALOGUE} --list",
    )
    args = parser.parse_args()
    # A direct launch can test a matching installation. An older wheel may
    # lack the very names this lesson needs, so select the source *before*
    # importing nominal_sets. The catalogue always uses the checkout.
    from importlib.metadata import PackageNotFoundError, distribution
    from importlib.util import find_spec

    _check_examples(filename, (name,))
    version = HERE.parent / "VERSION"
    try:
        expected = version.read_text(encoding="ascii").strip()
    except (OSError, UnicodeError):
        expected = ""
    if not expected:
        raise SystemExit(f"Incomplete source tree. Restore {version} from the same release.")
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
    _run_lesson(name, interactive=args.shell, directory=HERE.as_posix())


def main():
    """Run the catalogue using the checkout beside these examples."""
    program = CATALOGUE
    parser, action = _parser(
        prog=program, formatter_class=argparse.RawDescriptionHelpFormatter,
        description="Run a lesson offline, without installing anything.\n"
                    "Start with examples/route.py. Open it at main() as you read.",
        epilog=f"""Watch the round trip, try your own stops or list the lessons.
  {program}
  {program} --shell
  {program} --list

Choose one lesson. Type exit() at the Python prompt before starting another.
  {program} functions --shell
  {program} loop --shell
  {program} aliases --shell

Replace the lesson name with a name or number below.
{catalogue()}""",
    )
    parser.add_argument("lesson", nargs="?", help="name or number from --list (default: route)")
    action.add_argument("--list", action="store_true", help="list examples with descriptions")
    action.add_argument("--all", action="store_true", help=f"run all {len(DEMOS)} examples")
    if Path.cwd() != HERE.parent:
        print(f"For the paths and commands below, open a terminal beside pyproject.toml in\n  {HERE.parent}")
    args = parser.parse_args()
    if args.lesson is not None and (args.list or args.all):
        parser.error(f"Use --list or --all on its own. For a single lesson, try\n  {program} functions --shell")
    names = choose_lessons(parser, args)
    if names:
        _check_examples(__file__, names)
        _use_source(__file__)
        run_lessons(names, interactive=args.shell, directory="examples", program=program)


def choose_lessons(parser, args):
    """Handle listings and typos before either launcher needs a library or cache."""
    program = parser.prog
    if args.list:
        print(f"Choose by name or number. To try lesson 2, run\n  {program} functions --shell")
        print(catalogue())
        return ()

    name = lesson_name(args.lesson)
    if name not in DEMOS:
        from difflib import get_close_matches

        match = get_close_matches(name, DEMOS, n=1, cutoff=0.5)
        option = " --shell" if args.shell else ""
        hint = f" Did you mean {match[0]}?\n  {program} {match[0]}{option}\n" if match else "\n"
        parser.error(f"Unknown lesson {args.lesson!r}.{hint}To see the choices, run\n  {program} --list")
    return tuple(DEMOS) if args.all else (name,)


def run_lessons(names, *, interactive, directory, program):
    """Use the same prompts with the checkout and the verified handover wheel."""
    for name in names:
        _run_lesson(name, interactive=interactive, directory=directory, program=program)
    if not interactive:
        print(f"Walkthroughs in {directory}/README.md. To choose another lesson, run\n  {program} --list")


if __name__ == "__main__":
    main()
