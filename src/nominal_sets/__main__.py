"""Show how to use this Python installation with python -m nominal_sets.

Try the recipes in ../../README.md#try-it-in-python
https://github.com/bellissimogiorno/nominal-sets/blob/main/README.md#try-it-in-python
"""
import argparse
from pathlib import Path
import shlex
import sys


def python_command() -> str:
    """Quote the current interpreter for PowerShell on Windows or a POSIX shell."""
    if sys.platform == "win32":
        return "& '" + sys.executable.replace("'", "''") + "'"
    return shlex.quote(sys.executable)


def _cli_output() -> None:
    """Keep interpreter paths copyable even on legacy output pipes."""
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure") and stream.encoding:
            try:
                sys.executable.encode(stream.encoding)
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
    lessons = f"""The example scripts come with the source archive or repository.
https://github.com/bellissimogiorno/nominal-sets/blob/main/docs/README.md
From the folder containing pyproject.toml, run
  {python} -m examples --list
Add --shell to explore a lesson at the Python prompt without extra packages.
  {python} -m examples route --shell
  {python} -m examples functions --shell
  {python} -m examples loop --shell
  {python} -m examples aliases --shell
For a short loop experiment using just the installed library, see
https://github.com/bellissimogiorno/nominal-sets/blob/main/docs/LOOP.md#try-it-with-just-the-library"""
    parser = argparse.ArgumentParser(
        prog="python -m nominal_sets", allow_abbrev=False,
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=lessons,
        description=f"""{title}

Try a round trip in this installation.
  {python} -m nominal_sets --demo

To build your own, start the same interpreter in your terminal.
  {python}

At the >>> prompt, enter these three lines, one at a time.
from nominal_sets import Abs, Name
start = Name("start")
print(Abs(start, [start, "park", start]).instantiate("home"))

Expect ['home', 'park', 'home']. Both uses of start change together.
Try help(Abs) for more details. Type exit() to return to the terminal.

The wheel contains the library and optional property tests.
To see how to run the tests, use
  {python} -m nominal_sets.properties --help""",
    )
    parser.add_argument("--version", action="version", version=title)
    parser.add_argument("--demo", action="store_true", help="fill two stops and leave a button label alone")
    args, remaining = parser.parse_known_args(argv)
    if remaining:
        parser.error(f"""For a lesson in this installation, run {python} -m nominal_sets --demo.

{lessons}

If you have only the wheel, use the example in
  {python} -m nominal_sets --help""")
    if args.demo:
        from nominal_sets import Abs, Name

        start = Name("start")
        route = Abs(start, {"hops": [start, "park", start], "button": "start"})
        print("Both stops use one name. The button just says 'start'.")
        for place in ("home", "work"):
            print(route.instantiate(place))
        print(f"Try a smaller example with {python} -m nominal_sets --help")
    else:
        parser.print_help()


if __name__ == "__main__":
    _cli_output()
    main()
