"""Fail once, before discovery tries to import a missing package in every test."""
if __name__ == "__main__":
    from pathlib import Path
    from runpy import run_path
    helper = Path(__file__).resolve().with_name("_direct.py")
    if not helper.is_file():
        raise SystemExit(f"No tests ran. Incomplete source tree. Restore {helper}.")
    run = run_path(str(helper))["run"]
    raise SystemExit(run())

from importlib.util import find_spec


if find_spec("nominal_sets") is None:
    raise ImportError(
        "This Python cannot import nominal_sets. In the folder with pyproject.toml, "
        "use the same virtual environment for both commands.\n"
        '  python -m pip install -e ".[test]"\n'
        "  python -m unittest discover\n"
        "To try the examples without installing anything, run python -m examples."
    )
