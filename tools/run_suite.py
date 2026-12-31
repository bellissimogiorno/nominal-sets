"""Run the tests against the adjacent source tree, with no uploads or downloads.

Use python tools/run_suite.py --help for options. The release checker
separately supplies a version, installation mode and CPython minor version
when it needs to test an installed distribution in isolation.

See ../CONTRIBUTING.md#build-and-check-the-distributions
https://github.com/bellissimogiorno/nominal-sets/blob/main/CONTRIBUTING.md#build-and-check-the-distributions
"""
from importlib.metadata import version
from importlib.util import find_spec
from pathlib import Path
import sys
import unittest


def main():
    root = Path(__file__).resolve().parents[1]
    # A direct run uses local sources. A release check must keep the
    # installed package on its search path, even in a populated checkout.
    if not sys.argv[1:] or sys.argv[1].startswith("-"):
        from runpy import run_path
        helper = root / "tests" / "_direct.py"
        if not helper.is_file():
            raise SystemExit(f"No tests ran. Incomplete source tree. Restore {helper}.")
        run = run_path(str(helper))["run"]
        raise SystemExit(run())
    if len(sys.argv) != 4 or sys.argv[2] not in {"base", "full"}:
        raise SystemExit("Run python tools/run_suite.py --help for the local test commands.")
    expected, mode, target = sys.argv[1:]
    if sys.flags.optimize or sys.implementation.name != "cpython":
        raise SystemExit("Use standard CPython without optimisation flags")
    if target != "%d.%d" % sys.version_info[:2]:
        raise SystemExit(f"Expected Python {target}, got {sys.version}")
    import nominal_sets
    if not Path(nominal_sets.__file__).is_relative_to(sys.prefix) or version("nominal-sets") != expected:
        raise SystemExit("Tests would run against the wrong installation")
    extra = mode == "full"
    if (find_spec("hypothesis") is not None) != extra:
        raise SystemExit(f"Unexpected dependencies in the {mode} installation")
    print(sys.version, nominal_sets.__file__, flush=True)
    if extra:
        print("Hypothesis", version("hypothesis"), flush=True)

    print(f"Testing the installed {mode} distribution with the repository tests.", flush=True)
    suite = unittest.defaultTestLoader.discover(str(root / "tests"), top_level_dir=str(root))
    result = unittest.TextTestRunner().run(suite)
    if not result.wasSuccessful() or not result.testsRun:
        raise SystemExit("Incomplete or failing test run")
    skips = [reason for _, reason in result.skipped]
    if skips != ([] if extra else ["Install the test extra to run the nominal properties"]):
        raise SystemExit(f"Unexpected skips in {mode} suite: {skips}")


if __name__ == "__main__":
    main()
