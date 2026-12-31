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


def _version() -> str:
    # A checkout on PYTHONPATH can mask a different installed release.
    src = Path(__file__).resolve().parents[1]
    local = src.parent / "VERSION"
    if src.name == "src" and local.is_file():
        return local.read_text("ascii").strip()
    from importlib.metadata import PackageNotFoundError, version

    try:
        return version("nominal-sets")
    except PackageNotFoundError:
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

To start this same Python, run the following in your terminal.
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
    _, remaining = parser.parse_known_args(argv)
    if remaining:
        parser.error(f"""This command shows installed help and --version.

{lessons}

If you have only the wheel, use the example in
  {python} -m nominal_sets --help""")
    parser.print_help()


if __name__ == "__main__":
    main()
