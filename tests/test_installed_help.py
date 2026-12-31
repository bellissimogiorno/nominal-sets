"""Check the library's help, version and copyable first example."""

if __name__ == "__main__":
    from pathlib import Path
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from _direct import run
    raise SystemExit(run(__file__, __doc__))

from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
import os
from pathlib import Path
import shlex
import subprocess
import sys
import unittest
from unittest.mock import patch

from nominal_sets.__main__ import main, python_command
from nominal_sets.properties.__main__ import main as properties


ROOT = Path(__file__).resolve().parents[1]


class InstalledHelp(unittest.TestCase):
    def test_printed_example_works_without_a_source_checkout(self):
        out = StringIO()
        with redirect_stdout(out):
            main([])
        text = out.getvalue()
        self.assertIn("Nominal Sets " + (ROOT / "VERSION").read_text("ascii").strip(), text)
        self.assertIn("-m nominal_sets.properties --help", text)
        self.assertIn("pyproject.toml", text)
        self.assertIn("-m examples --list", text)
        self.assertIn("-m examples route --shell", text)
        self.assertIn("-m examples functions --shell", text)
        code = text.split("one at a time.\n", 1)[1].split("\n\n", 1)[0]
        result = StringIO()
        with redirect_stdout(result):
            exec(code, {})
        self.assertEqual(result.getvalue().strip(), "['home', 'park', 'home']")

    def test_misplaced_catalogue_options_explain_both_entry_points(self):
        for args in (["--list"], ["examples", "--shell"], ["route"]):
            with self.subTest(args=args):
                err = StringIO()
                with redirect_stderr(err), self.assertRaises(SystemExit) as stopped:
                    main(args)
                self.assertEqual(stopped.exception.code, 2)
                for command in ("-m examples --list", "-m examples route --shell",
                                "-m nominal_sets --help"):
                    self.assertIn(command, err.getvalue())
                self.assertIn("pyproject.toml", err.getvalue())

    def test_source_version_is_available_without_an_install(self):
        output = subprocess.check_output(
            [sys.executable, "-S", "-m", "nominal_sets", "--version"],
            cwd=ROOT / "src", env={**os.environ, "PYTHONSAFEPATH": "", "PYTHONPATH": ""},
            encoding="utf-8",
        )
        self.assertEqual(output.strip(), "Nominal Sets " + (ROOT / "VERSION").read_text("ascii").strip())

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
