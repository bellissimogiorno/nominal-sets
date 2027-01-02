"""Check the library's help, version and copyable first example."""

if __name__ == "__main__":
    from pathlib import Path
    from runpy import run_path
    helper = Path(__file__).resolve().with_name("_direct.py")
    if not helper.is_file():
        raise SystemExit(f"No tests ran. Incomplete source tree. Restore {helper}.")
    run = run_path(str(helper))["run"]
    raise SystemExit(run(__file__, __doc__))

from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
import os
from pathlib import Path
import shlex
import tempfile
import subprocess
import sys
from unittest.mock import patch

from nominal_sets.__main__ import _version, main, python_command
from nominal_sets.properties.__main__ import main as properties
from tests._checks import CommandCase, ROOT, capture


class InstalledHelp(CommandCase):
    def test_an_earlier_startup_import_cannot_override_the_lesson(self):
        # A path check alone cannot replace an object already in sys.modules.
        # Reuse the source with its own path so a stale run still looks correct.
        import shutil

        with tempfile.TemporaryDirectory() as folder:
            shutil.copytree(ROOT / "src/nominal_sets", Path(folder) / "nominal_sets",
                            ignore=shutil.ignore_patterns("__pycache__"))
            (Path(folder) / "sitecustomize.py").write_text(
                "import nominal_sets\nnominal_sets.preloaded = True\n", encoding="ascii")
            env = {**os.environ, "PYTHONPATH": folder, "PYTHONSAFEPATH": ""}
            for entry in (["-m", "examples", "route"], ["-m", "examples.route"], ["examples/route.py"]):
                with self.subTest(entry=entry):
                    result = subprocess.run(
                        [sys.executable, "-B", *entry, "--shell"], cwd=ROOT, env=env,
                        input="print('Old copy', hasattr(nominal_sets, 'preloaded'))\n"
                              "route.instantiate('back')\nexit()\n",
                        capture_output=True, encoding="utf-8", timeout=30,
                    )
                    self.assertEqual(result.returncode, 0, result.stderr)
                    self.assertIn("Restarting the lesson", result.stderr)
                    self.assert_contains(result.stdout, "Old copy False", "['back', 'park', 'back']")
                    self.assertNotIn("Traceback", result.stderr)

    def test_printed_example_works_without_a_source_checkout(self):
        _, text = capture(main, [])
        self.assert_contains(
            text, "Nominal Sets " + (ROOT / "VERSION").read_text("ascii").strip(),
            "-m nominal_sets --demo", "-m nominal_sets.properties --help", "pyproject.toml",
            "-m examples --list", "-m examples route --shell", "-m examples functions --shell",
            "-m examples loop --shell", "-m examples aliases --shell", "/blob/main/docs/README.md",
            "docs/LOOP.md#try-it-with-just-the-library",
        )
        code = text.split("one at a time.\n", 1)[1].split("\n\n", 1)[0]
        _, result = capture(exec, code, {})
        self.assertEqual(result.strip(), "['home', 'park', 'home']")

    def test_non_ascii_interpreter_path_stays_copyable_on_a_legacy_pipe(self):
        setup = ("import runpy, sys\nsys.executable = 'env \\u03b2/python'\n"
                 "runpy.run_module(sys.argv.pop(1), run_name='__main__')")
        for module, flag in (("nominal_sets", "--demo"), ("nominal_sets", "--help"),
                             ("nominal_sets.properties", "--help"), ("nominal_sets.properties.names", "--help")):
            with self.subTest(module=module, flag=flag):
                result = subprocess.run(
                    [sys.executable, "-B", "-S", "-c", setup, module, flag], cwd=ROOT / "src",
                    env={**os.environ, "PYTHONIOENCODING": "ascii", "PYTHONSAFEPATH": "", "PYTHONPATH": ""},
                    capture_output=True, encoding="utf-8",
                )
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertIn("env β/python", result.stdout)

    def test_demo_reuses_the_two_stops_without_a_source_checkout(self):
        import ast

        _, text = capture(main, ["--demo"])
        lines = text.splitlines()
        self.assertEqual([ast.literal_eval(value) for value in lines[1:-1]], [
            {"hops": ["home", "park", "home"], "button": "start"},
            {"hops": ["work", "park", "work"], "button": "start"},
        ])
        self.assertIn(python_command() + " -m nominal_sets --help", lines[-1])

    def test_misplaced_catalogue_options_explain_both_entry_points(self):
        for args in (["--list"], ["examples", "--shell"], ["route"], ["--demo", "missing"]):
            with self.subTest(args=args):
                self.assert_usage_error(main, args, "-m examples --list", "-m examples route --shell",
                                        "-m nominal_sets --help", "pyproject.toml")

    def test_source_version_is_available_without_an_install(self):
        output = subprocess.check_output(
            [sys.executable, "-S", "-m", "nominal_sets", "--version"],
            cwd=ROOT / "src", env={**os.environ, "PYTHONSAFEPATH": "", "PYTHONPATH": ""},
            encoding="utf-8",
        )
        self.assertEqual(output.strip(), "Nominal Sets " + (ROOT / "VERSION").read_text("ascii").strip())

    def test_damaged_source_version_explains_what_to_restore(self):
        with tempfile.TemporaryDirectory() as folder:
            script = Path(folder) / "src/nominal_sets/__main__.py"
            (Path(folder) / "pyproject.toml").touch()
            for data in (None, b"  ", b"\xff"):
                if data is not None:
                    (Path(folder) / "VERSION").write_bytes(data)
                with patch("nominal_sets.__main__.__file__", str(script)):
                    self.assertRaisesRegex(SystemExit, "Restore .*VERSION", _version)

    def test_version_uses_only_metadata_beside_the_imported_package(self):
        with tempfile.TemporaryDirectory() as folder:
            stale = Path(folder) / "stale"
            site = Path(folder) / "installed"
            for root, version in ((stale, "0.0.1"), (site, "1.2.3")):
                info = root / f"nominal_sets-{version}.dist-info"
                info.mkdir(parents=True)
                (info / "METADATA").write_text(f"Name: nominal-sets\nVersion: {version}\n", encoding="ascii")
            with patch.object(sys, "path", [str(stale), str(site), *sys.path]):
                for root, expected in ((site, "1.2.3"), (Path(folder), "(version unavailable)")):
                    script = root / "nominal_sets/__main__.py"
                    with patch("nominal_sets.__main__.__file__", str(script)):
                        self.assertEqual(_version(), expected)

    def test_install_instructions_target_this_interpreter_even_with_spaces(self):
        for platform, executable in (("linux", "/a user's test/env/bin/python"),
                                     ("win32", r"C:\a user's test\env\Scripts\python.exe")):
            with self.subTest(platform=platform), patch.object(sys, "executable", executable), \
                    patch.object(sys, "platform", platform):
                command = python_command()
                if platform == "win32":
                    self.assertEqual(command, r"& 'C:\a user''s test\env\Scripts\python.exe'")
                else:
                    self.assertEqual(shlex.split(command), [executable])
                out, err = StringIO(), StringIO()
                with redirect_stdout(out), self.assertRaises(SystemExit):
                    properties(["--help"])
                with patch("nominal_sets.properties.import_module", side_effect=ModuleNotFoundError(name="hypothesis")), \
                        redirect_stderr(err), self.assertRaises(SystemExit):
                    properties([])
                for text in (out.getvalue(), err.getvalue()):
                    self.assertIn(command + ' -m pip install "hypothesis>=6.100,<7"', text)
