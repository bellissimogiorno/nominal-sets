"""Show how to use this Python installation with python -m nominal_sets.

Try the recipes in ../../README.md#try-it-in-python
https://github.com/bellissimogiorno/nominal-sets/blob/main/README.md#try-it-in-python
"""
import argparse
from pathlib import Path
import shlex
import sys


def _quote(path: str) -> str:
    if sys.platform == "win32":
        return "'" + path.replace("'", "''") + "'"
    return shlex.quote(path)


def python_command(*, local=False) -> str:
    """Quote this Python for the terminal and keep the import settings it used."""
    executable = ("& " if sys.platform == "win32" else "") + _quote(sys.executable)
    if local:
        return executable
    if sys.flags.isolated:
        return executable + " -I"
    flags = (("ignore_environment", "-E"), ("no_user_site", "-s"), ("safe_path", "-P"))
    return " ".join([executable] + [flag for attr, flag in flags if getattr(sys.flags, attr, False)])


def _cli_output() -> None:
    """Keep interpreter and script paths copyable even on legacy output pipes."""
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure") and stream.encoding:
            try:
                (sys.executable + str(Path(__file__).resolve())).encode(stream.encoding)
            except UnicodeEncodeError:
                stream.reconfigure(encoding="utf-8", errors="backslashreplace")


def _version() -> str:
    # A checkout on PYTHONPATH can mask a different installed release.
    src = Path(__file__).resolve().parents[1]
    local = src.parent / "VERSION"
    if src.name == "src" and (local.exists() or (src.parent / "pyproject.toml").is_file()):
        try:
            release = local.read_text("ascii").strip()
        except (OSError, UnicodeError):
            release = ""
        if not release:
            raise SystemExit(f"Incomplete source tree. Restore {local} from the same release.")
        return release
    from importlib.metadata import distributions

    # A different directory on sys.path can hold stale metadata without
    # a package. Only consult the folder or wheel we actually imported.
    releases = {d.version for d in distributions(name="nominal-sets", path=[str(src)])}
    if len(releases) == 1 and (release := releases.pop()):
        return release
    return "(version unavailable)"


def main(argv: list[str] | None = None) -> None:
    python = python_command()
    title = "Nominal Sets " + _version()
    # In isolated or safe-path mode, -m cannot find the checkout in the
    # working directory. Launch the catalogue by file without dropping flags.
    by_path = sys.flags.isolated or getattr(sys.flags, "safe_path", False)
    source = python + (" examples/__main__.py" if by_path else " -m examples")
    command = f"{python} -m nominal_sets"
    prompt = f"To build your own, start the same interpreter in your terminal.\n  {python}"
    properties = f"{python} -m nominal_sets.properties --help"
    if not __package__:
        # A reader can open this file from the README and press Run in an editor.
        script = Path(__file__).resolve()
        command = f"{python} {_quote(str(script))}"
        prompt = ("To experiment, open a terminal beside the source pyproject.toml and run\n"
                  f"  {source} route --shell")
        properties = f"{python} {_quote(str(script.with_name('properties') / '__main__.py'))} --help"
    lessons = f"""The 20 interactive lessons come with the Nominal Sets source.
Download the source archive (.tar.gz) on PyPI and extract it, or use a checkout.
https://github.com/bellissimogiorno/nominal-sets/blob/main/docs/README.md
In the source folder containing both pyproject.toml and examples/, run
  {source} --list
For a lesson that waits at the Python prompt, choose one command below.
  {source} route --shell
  {source} functions --shell
  {source} loop --shell
  {source} aliases --shell
For a short loop experiment using just the installed library, see
https://github.com/bellissimogiorno/nominal-sets/blob/main/docs/LOOP.md#try-it-with-just-the-library"""
    parser = argparse.ArgumentParser(
        prog="python -m nominal_sets" if __package__ else command, allow_abbrev=False,
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=lessons,
        description=f"""{title}

Print two journeys and exit.
  {command} --demo

{prompt}

At the >>> prompt, enter these three lines, one at a time.
from nominal_sets import Abs, Name
stop = Name("start")
print(Abs(stop, [stop, "park", stop]).instantiate("home"))

Expect ['home', 'park', 'home']. Both uses of stop change together.
Try help(Abs) for more details. Type exit() to return to the terminal.

The wheel contains the library and optional property tests.
To see how to run the tests, use
  {properties}""",
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--version", action="store_true", help="show the library version and exit")
    mode.add_argument("--demo", action="store_true", help="fill two stops and leave a button label alone")
    args, remaining = parser.parse_known_args(argv)
    if remaining:
        unknown = " ".join(repr(arg) for arg in remaining)
        parser.error(f"""The installed command did not recognise {unknown}.
To print the demo and exit, run
  {command} --demo
For a recipe you can try with just the installed library, run
  {command} --help

{lessons}""")
    if args.version:
        print(title)
    elif args.demo:
        from nominal_sets import Abs, Name

        start = Name("start")
        route = Abs(start, {"hops": [start, "park", start], "button": "start"})
        print("Both stops use one name. The button just says 'start'.")
        for place in ("home", "work"):
            print(route.instantiate(place))
        print(f"For a smaller example, run\n  {command} --help")
    else:
        parser.print_help()


if __name__ == "__main__":
    if not __package__:
        package = Path(__file__).resolve().parent
        if not (package / "__init__.py").is_file():
            raise SystemExit("To run this file, keep the complete nominal_sets package together.")
        loaded = sys.modules.get("nominal_sets")
        if loaded and Path(getattr(loaded, "__file__", "") or "").resolve() != package / "__init__.py":
            raise SystemExit("Another copy of nominal_sets is loaded. Restart with a clean interpreter.")
        sys.path.insert(0, str(package.parent))
    _cli_output()
    main()
