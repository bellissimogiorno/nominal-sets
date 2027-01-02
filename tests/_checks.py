"""Fixtures shared by tests of the command line and interactive examples.

These fixtures are for the tests themselves. Keep the direct runner
independent so it can diagnose an incomplete checkout before discovery.
"""
from contextlib import redirect_stderr, redirect_stdout
from functools import cache
from io import StringIO
from pathlib import Path
import subprocess
import sys
import unittest


ROOT = Path(__file__).resolve().parents[1]
EXAMPLES = ROOT / "examples"


@cache
def _catalogue():
    return (EXAMPLES / "README.md").read_text(encoding="utf-8")


def lesson_section(name):
    """Read the same entry for both guide checks and interactive replay."""
    return _catalogue().split(f"### {name}\n", 1)[1].split("\n#", 1)[0]


def capture(function, *args):
    """Return the live objects and the text printed in that same call."""
    with redirect_stdout(StringIO()) as output:
        result = function(*args)
    return result, output.getvalue()


class CommandCase(unittest.TestCase):
    def assert_contains(self, text, *fragments):
        for fragment in fragments:
            self.assertIn(fragment, text)

    def assert_usage_error(self, main, args, *messages):
        """An invalid command must exit with status 2 and no partial output."""
        with redirect_stdout(StringIO()) as out, redirect_stderr(StringIO()) as err, \
                self.assertRaises(SystemExit) as stopped:
            main(args)
        self.assertEqual(stopped.exception.code, 2)
        self.assertEqual(out.getvalue(), "")
        self.assert_contains(err.getvalue(), *messages)

    def assert_foreign_install_blocked(self, entry, *, status=2):
        # Simulate the effect of a startup hook without installing anything.
        setup = (
            "other = types.ModuleType('nominal_sets')\n"
            "other.__file__ = 'earlier/nominal_sets/__init__.py'\n"
            "sys.modules['nominal_sets'] = other\n"
        )
        self.assert_blocked(entry, "No tests ran", "another copy", setup=setup, status=status)

    def assert_blocked(self, entry, *messages, setup="", path=None, cwd=None, args=(), status=2):
        """Run one script with a conflicting import or an incomplete checkout."""
        script = "import runpy, sys, types, unittest\n"
        if path:
            script += "sys.path.insert(0, sys.argv.pop(1))\n"
        script += setup + "runpy.run_path(sys.argv.pop(1), run_name='__main__')\n"
        command = [sys.executable, "-I", "-B", "-S", "-c", script]
        if path:
            command.append(path)
        with self.subTest(entry=entry):
            run = subprocess.run([*command, entry, *args], cwd=cwd, timeout=30,
                                 capture_output=True, encoding="utf-8")
            self.assertNotEqual(run.returncode, 0, run.stdout)
            if status is not None:
                self.assertEqual(run.returncode, status, run.stderr)
            self.assert_contains(run.stderr, *messages)
            self.assertNotIn("Traceback", run.stderr)
            self.assertNotIn("OK", run.stdout)
