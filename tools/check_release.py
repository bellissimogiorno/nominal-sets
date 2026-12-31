"""Check the wheel and source archive against this checkout. Never publish.

By default run Twine and test both installations on this interpreter.
Use --offline for just the base tests without downloads. The --all option
tests all supported CPython versions on this computer's operating system.

See ../CONTRIBUTING.md#build-and-check-the-distributions
https://github.com/bellissimogiorno/nominal-sets/blob/main/CONTRIBUTING.md#build-and-check-the-distributions
"""
import argparse
import csv
from importlib.util import find_spec
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile
import tempfile
import venv
import zipfile
import zlib

# Use this checkout's helper even in isolated or safe-path mode.
sys.path.insert(0, str(Path(__file__).resolve().parent))
from artifacts import ROOT, check_files, check_sums, checksums, require

CURRENT = "%d.%d" % sys.version_info[:2]
SYSTEM = {"linux": "Linux", "darwin": "macOS", "win32": "Windows"}.get(sys.platform, sys.platform)
VERSIONS = ("3.10", "3.11", "3.12", "3.13", "3.14", "3.15")


def run(*args):
    env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUTF8="1")
    for key in ("PYTHONPATH", "PYTHONHOME", "PYTHONOPTIMIZE", "PYTHONSAFEPATH"):
        env.pop(key, None)
    subprocess.run(args, cwd=ROOT, check=True, env=env)


def interpreter(env):
    return env / ("Scripts/python.exe" if os.name == "nt" else "bin/python")


def offline_suite(wheel, release):
    """Read the wheel as a zip import from a clean environment. No pip needed."""
    with tempfile.TemporaryDirectory() as tmp:
        env = Path(tmp) / "offline"
        venv.create(env, with_pip=False)
        py = interpreter(env)
        site = Path(subprocess.check_output(
            [py, "-I", "-X", "utf8", "-c", "import sysconfig; print(sysconfig.get_path('purelib'))"],
            text=True, encoding="utf-8", env={**os.environ, "PYTHONIOENCODING": "utf-8"},
        ).strip())
        shutil.copyfile(wheel, site / wheel.name)
        (site / "wheel.pth").write_text(wheel.name + "\n", encoding="ascii")
        run(py, "-I", "-X", "utf8", "tools/run_suite.py", release, "base", CURRENT)
    print("Offline checks passed. The release matrix and Twine still require a full run.")


def test_version(version, interpreter_spec, wheel, source, release):
    uv = (sys.executable, "-I", "-m", "uv")
    with tempfile.TemporaryDirectory() as directory:
        for artifact, mode in ((wheel, "base"), (source, "full")):
            print(f"Testing {artifact.name} on {version}", flush=True)
            env = Path(directory) / mode
            run(*uv, "venv", "--no-project", "--python", interpreter_spec, env)
            py = interpreter(env)
            spec = "nominal-sets" + ("[test]" if mode == "full" else "") + " @ " + artifact.as_uri()
            run(*uv, "pip", "install", "--python", py, spec)
            run(*uv, "pip", "check", "--python", py)
            run(py, "-I", "-X", "utf8", "tools/run_suite.py", release, mode, version)


def main(argv=None):
    parser = argparse.ArgumentParser(
        description=__doc__, allow_abbrev=False, formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog='From the folder containing pyproject.toml, use a fresh virtual environment.\n'
               '  python -m pip install build twine==7.0.0 uv "packaging>=24.2"\n'
               '  python -m build\n'
               '  python tools/check_release.py\n'
               'GitHub Actions runs these checks on Linux, macOS and Windows.',
    )
    parser.add_argument("--dist", type=Path, default=ROOT / "dist",
                        help="folder containing both archives (default: dist in this checkout)")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--all", action="store_true", help="test every target interpreter")
    mode.add_argument("--offline", action="store_true", help="only run the local wheel and base tests")
    mode.add_argument("--files-only", action="store_true", help="compare the artifacts with the checkout")
    mode.add_argument("--write-sums", action="store_true",
                      help="check a fresh pair against the checkout, write SHA256SUMS and exit")
    parser.add_argument("--check-sums", action="store_true",
                        help="require exactly the distributions and SHA256SUMS, rechecking after tests")
    parser.add_argument("--skip-twine", action="store_true", help="Twine was run separately, e.g. in CI")
    parser.add_argument("--expect-python", help="require this CPython minor, e.g. 3.12")
    parser.add_argument("--expect-os", help="require this host, e.g. Linux, macOS or Windows")
    args = parser.parse_args(argv)
    if args.write_sums and args.check_sums:
        parser.error("Choose either --write-sums or --check-sums")
    if args.expect_python is not None:
        if args.all or args.files_only or args.write_sums:
            parser.error("--expect-python requires a single interpreter run")
        require(args.expect_python == CURRENT, f"Expected Python {args.expect_python}, got {CURRENT}")
    if args.expect_os is not None:
        require(args.expect_os == SYSTEM, f"Expected {args.expect_os}, got {SYSTEM}")
    if not args.dist.is_dir():
        parser.error(f"Cannot find {args.dist}. Run python -m build in the project folder "
                     "or use --dist to select the folder containing your wheel and source archive.")
    wheel, source, release = check_files(args.dist.resolve())
    if args.write_sums:
        print(check_sums(wheel, source, write=True).decode("ascii"), end="")
        return
    before = check_sums(wheel, source) if args.check_sums else checksums(wheel, source)
    if args.files_only:
        return
    print(before.decode("ascii"), end="", flush=True)
    if args.offline:
        offline_suite(wheel, release)
    else:
        full_suite(args, wheel, source, release)
    # Compare to the original bytes even if a test replaced the manifest too.
    after = check_sums(wheel, source) if args.check_sums else checksums(wheel, source)
    require(after == before, "Distributions changed during testing")
    if args.check_sums:
        print("Both distributions and SHA256SUMS are unchanged.")


def full_suite(args, wheel, source, release):
    # Archive inspection and --offline must work with the standard library alone.
    tools = {"packaging": '"packaging>=24.2"', "uv": "uv"}
    if not args.skip_twine:
        tools["twine"] = "twine"
    missing = [requirement for name, requirement in tools.items() if find_spec(name) is None]
    if missing:
        raise SystemExit(
            "Missing release tools. Install them in the same environment and retry.\n"
            f"  python -m pip install {' '.join(missing)}\n"
            "For base tests without downloads, use --offline in place of a full run."
        )

    from packaging.metadata import Metadata
    from packaging.requirements import Requirement
    with zipfile.ZipFile(wheel) as z:
        pkg = Metadata.from_email(z.read(f"nominal_sets-{release}.dist-info/METADATA"))
    require(pkg.requires_dist == [Requirement('hypothesis>=6.100,<7; extra == "test"')],
            "Expected Hypothesis only as a test extra")
    if args.skip_twine:
        print("Twine check skipped in this invocation.", flush=True)
    else:
        run(sys.executable, "-I", "-m", "twine", "check", "--strict", wheel, source)
    results = {}
    for version in VERSIONS if args.all else (CURRENT,):
        try:
            # Pin single runs to the selected executable, even if uv can find
            # several installations of the same Python minor.
            test_version(version, version if args.all else sys.executable, wheel, source, release)
        except subprocess.CalledProcessError as exc:
            print(f"{version} failed: {exc}", file=sys.stderr)
            results[version] = "FAILED OR INCOMPLETE"
        else:
            results[version] = "PASS"
    for version, status in results.items():
        print(SYSTEM, "CPython", version, status)
    require(all(s == "PASS" for s in results.values()), "Incomplete matrix. Resolve failures before release.")


if __name__ == "__main__":
    try:
        main()
    except (OSError, EOFError, ValueError, csv.Error, tarfile.TarError, zipfile.BadZipFile, zlib.error,
            NotImplementedError, subprocess.CalledProcessError) as exc:
        raise SystemExit(f"Release check failed: {exc}") from None
