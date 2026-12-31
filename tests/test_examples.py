"""Run the lessons and check the catalogue, interactive prompts and printed answers."""

if __name__ == "__main__":
    from pathlib import Path
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from _direct import run
    raise SystemExit(run(__file__, __doc__))

import contextlib
from io import StringIO
import os
from pathlib import Path
import re
import runpy
import subprocess
import sys
import tempfile
import unittest

import nominal_sets


ROOT = Path(__file__).resolve().parents[1]
EXAMPLES = ROOT / "examples"
SCRIPTS = sorted(p for p in EXAMPLES.glob("*.py") if not p.stem.startswith("_"))


class ExampleScripts(unittest.TestCase):
    def test_every_script_is_listed_in_both_guides(self):
        self.assertTrue(SCRIPTS)
        for folder, prefix in ((ROOT, "examples/"), (EXAMPLES, "")):
            with self.subTest(folder=folder):
                guide = (folder / "README.md").read_text(encoding="utf-8")
                links = re.findall(r"\]\(" + prefix + r"(\w+\.py)\)", guide)
                # Package setup and the runner are linked alongside the lessons.
                lessons = set(links) - {"__init__.py", "__main__.py"}
                self.assertEqual(lessons, {script.name for script in SCRIPTS})

    def test_local_examples_take_priority_over_an_installed_examples_package(self):
        with tempfile.TemporaryDirectory() as folder:
            other = Path(folder) / "examples"
            other.mkdir()
            (other / "__init__.py").touch()
            # Put a competing regular package later on the import path.
            result = subprocess.run(
                [sys.executable, "-I", "-c",
                 "import sys; sys.path[:0] = sys.argv[1:]; from examples.automata import first_only",
                 str(ROOT), folder, str(Path(nominal_sets.__file__).resolve().parents[1])],
                capture_output=True, encoding="utf-8", errors="replace",
            )
            self.assertEqual(result.returncode, 0, result.stderr)

    def test_loading_definitions_does_not_run_a_demonstration(self):
        for script in SCRIPTS:
            with self.subTest(script=script.name):
                stream = StringIO()
                with contextlib.redirect_stdout(stream), contextlib.redirect_stderr(stream):
                    namespace = runpy.run_path(str(script))
                self.assertEqual(stream.getvalue(), "")
                self.assertTrue(callable(namespace.get("main")))

    def test_comparing_offers_requires_two_unambiguous_sends(self):
        from examples.pi_fm import repeats_channel
        from nominal_sets.pi import Parallel, Send, Tau, new, receive

        a = nominal_sets.Name("public")
        self.assertTrue(repeats_channel(new(lambda r: Send(a, r, Send(a, r)))))
        self.assertFalse(repeats_channel(new(lambda r: Send(a, r, new(lambda s: Send(a, s))))))
        # The input parameter also has a .message, but receiving then
        # forwarding that value is not the same as sending it twice.
        for sender, reason in ((receive(a, lambda r: Send(a, r)), "first.*Input"),
                               (Send(a, a, Tau(Send(a, a))), "second.*Silent"),
                               (Send(a, a), "second.*0 possible"),
                               (Parallel(Send(a, a), Send(a, a)), "first.*2 possible")):
            with self.subTest(reason=reason), self.assertRaisesRegex(ValueError, reason):
                repeats_channel(sender)

    def test_no_display_cannot_mistake_text_for_an_index_or_layout(self):
        from examples.no_lf import display
        from nominal_sets.debruijn import Index, Scope

        self.assertEqual(display(Scope(Index(0))), "(λ. #0)")
        for text in ("#0", " ", ")"):
            with self.subTest(text=text), self.assertRaisesRegex(TypeError, "indexed term"):
                display(Scope(text))

    def test_original_haskell_reductions_remain_available(self):
        from examples.untyped_lambda import haskell_examples
        from nominal_sets.untyped_lambda import App, Var

        x, y = nominal_sets.Name("x"), nominal_sets.Name("y")
        self.assertEqual(haskell_examples(x, y), (Var(y), App(Var(x), Var(y))))

    def test_each_script_runs_as_documented(self):
        # A fresh interpreter catches dependencies on an earlier example's
        # imports or variables. This also checks the base installation in CI.
        guide = (EXAMPLES / "README.md").read_text(encoding="utf-8")
        # Check the observable result shown to readers. Leave the rest
        # of each script's narration free to change.
        results = dict(re.findall(r"\]\((\w+\.py)\) \| [^|]+ \| `([^`]+)`", guide))
        self.assertEqual(set(results), {script.name for script in SCRIPTS})
        # An inherited PYTHONIOENCODING overrides -X utf8. Make both ends
        # of the pipe agree even on a terminal using a legacy encoding.
        env = {**os.environ, "PYTHONIOENCODING": "utf-8"}
        for script in SCRIPTS:
            with self.subTest(script=script.name):
                run = subprocess.run(
                    [sys.executable, "-X", "utf8", str(script.relative_to(ROOT))],
                    cwd=ROOT, env=env, capture_output=True, encoding="utf-8",
                )
                self.assertEqual(run.returncode, 0, run.stderr)
                self.assertIn(results[script.name], run.stdout)


class SourceRunner(unittest.TestCase):
    def experiment(self, name):
        """Replay the same short exercise alone or after a longer walkthrough."""
        guide = (EXAMPLES / "README.md").read_text(encoding="utf-8")
        section = guide.split(f"### {name}\n", 1)[1].split("\n#", 1)[0]
        self.assertIn(f"python -m examples {name} --shell", section)
        block = section.split("```python\n", 1)[1].split("```", 1)[0]
        answers = [line.split("  # ", 1)[1] for line in block.splitlines() if "  # " in line]
        self.assertGreaterEqual(len(answers), 2)
        return block, answers

    def launch(self, *args, commands="", cwd=ROOT, pythonpath=""):
        # No site packages or environment variables should be needed. The
        # script also needs to handle a legacy encoding on a redirected pipe.
        return subprocess.run(
            [sys.executable, "-S", *args], cwd=cwd, capture_output=True, input=commands,
            encoding="utf-8", env={**os.environ, "PYTHONPATH": pythonpath, "PYTHONSAFEPATH": "",
                                    "PYTHONIOENCODING": "ascii"},
        )

    def run_source(self, *args, commands=""):
        return self.launch("-m", "examples", *args, commands=commands)

    def write_metadata(self, folder, version=None):
        if version is None:
            version = (ROOT / "VERSION").read_text("ascii").strip()
        meta = Path(folder) / f"nominal_sets-{version}.dist-info"
        meta.mkdir()
        (meta / "METADATA").write_text(f"Name: nominal-sets\nVersion: {version}\n", encoding="ascii")

    def test_help_explains_where_to_start_and_how_to_choose(self):
        result = self.run_source("--help")
        self.assertEqual(result.returncode, 0, result.stderr)
        for text in ("examples/route.py", "main()", "--shell", "-m examples --list", "-m examples functions"):
            self.assertIn(text, result.stdout)

    def test_catalogue_and_checkout_are_runnable_without_installation(self):
        listing = self.run_source("--list")
        self.assertEqual(listing.returncode, 0, listing.stderr)
        self.assertIn("-m examples functions", listing.stdout)
        names = [line.split()[0] for line in listing.stdout.splitlines()[1:]]
        self.assertEqual(names[0], "route")
        self.assertCountEqual(names, [path.stem for path in SCRIPTS])
        for args in ((), ("system_f.py",), ("--all",)):
            with self.subTest(args=args):
                run = self.run_source(*args)
                self.assertEqual(run.returncode, 0, run.stderr)
                self.assertEqual(re.findall(r"^--- (\w+) ---$", run.stdout, re.M),
                                 names if args == ("--all",) else ["system_f" if args else "route"])

    def test_first_lesson_is_an_editable_python_dictionary(self):
        run = self.run_source()
        self.assertEqual(run.returncode, 0, run.stderr)
        for part in ("Running examples/route.py", "from nominal_sets import Abs, Name",
                     "['home', 'park', 'home']", "['school', 'park', 'school']",
                     "'button': 'start'", "-m examples --shell"):
            self.assertIn(part, run.stdout)

    def test_shell_has_the_actual_template_and_can_recover_from_a_typo(self):
        result = self.run_source("--shell", commands=(
            'route.instatiate("work")\nroute.instantiate("work")\n'
            'start == Name("start")\nsupport(route) == set()\nexit()\n'))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("AttributeError", result.stderr)
        self.assertIn("['work', 'park', 'work']", result.stdout)
        self.assertIn("False", result.stdout)
        self.assertIn("True", result.stdout)

    def test_route_recipe_can_run_before_the_short_experiment(self):
        # Creating an ID with the same label must not overwrite the object
        # the lesson still needs for the second, partially filled template.
        guide = (ROOT / "README.md").read_text(encoding="utf-8")
        lesson = guide.split("### A round trip", 1)[1].split("\n### ", 1)[0]
        commands = re.findall(r"^>>> (.*)$", lesson, re.M)
        self.assertTrue(commands)
        result = self.run_source("route", "--shell", commands=(
            'original = start, route, other, mixed\n' + "\n".join(commands) +
            '\nprint("Still here", original == (start, route, other, mixed), '
            'support(mixed) == {other})\nquit()\n'))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stderr, "")
        self.assertIn("Still here True True", result.stdout)

    def test_callback_recipe_uses_the_live_closure_in_the_functions_shell(self):
        lesson = self.run_source("functions")
        self.assertEqual(lesson.returncode, 0, lesson.stderr)
        recipe = [line for line in lesson.stdout.splitlines()
                  if line.startswith(("field = ", "form = ", "filled_pair = ", "ticket, ", "number, "))]
        self.assertEqual(len(recipe), 5)
        self.assertIn("incoming(ticket) == (x, ticket)  gives True", lesson.stdout)
        self.assertIn("handler(number) == (x, 42)  gives True", lesson.stdout)
        # Replay the printed steps with the actual pair created by main().
        # Rebinding the prompt's x must not affect this local closure.
        commands = [
            'first_ticket = ticket',
            *recipe,
            'print("Second ticket", marker == ticket, first_ticket != ticket)',
            'original, x = x, Name("x")',
            'print("Remembered", pair(ticket) == (original, ticket), '
            'incoming(first_ticket) == (original, first_ticket))',
            'print("Numbered", number == 42, handler(number) == (original, 42))',
            'exit()',
        ]
        run = self.run_source("functions", "--shell", commands="\n".join(commands) + "\n")
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertEqual(run.stderr, "")
        output = run.stdout.split("Type exit() to return to the terminal.")[-1]
        self.assertIn("Second ticket True True", output)
        self.assertIn("Remembered True True", output)
        self.assertIn("Numbered True True", output)

    def test_every_experiment_runs_in_its_own_shell(self):
        # These snippets start with the live values printed by main().
        # Run the literal lines, including comments, in a fresh interpreter
        # so names from an earlier lesson cannot hide missing dependencies.
        for script in SCRIPTS:
            name = script.stem
            with self.subTest(lesson=name):
                block, expected = self.experiment(name)
                result = self.run_source(name, "--shell", commands=block + "exit()\n")
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertNotIn("Traceback", result.stderr)
                self.assertNotIn("Error:", result.stderr)
                # The hint must agree with the guide. Only count results
                # actually printed at the prompt, after that hint.
                intro, marker, output = result.stdout.partition("Type exit() to return to the terminal.")
                self.assertTrue(marker)
                self.assertIn(f"Running examples/{name}.py", intro)
                self.assertIn(block.splitlines()[0].split("  # ")[0] + "\nExpect " + expected[0], intro)
                answers = output.replace(">>> ", "").strip().splitlines()
                self.assertEqual(answers, expected)

    def test_long_walkthrough_preserves_the_short_experiment_in_the_same_shell(self):
        # A new Name with an old label can accidentally disconnect IDs shared
        # by the example. Read the long guide first, then retry every short
        # experiment in that same live session. Include its deliberate error.
        guide = (ROOT / "SLIGHTLY_INFINITE.md").read_text(encoding="utf-8")
        for name in ("shifts", "rotation", "parcels", "checkpoints", "balances", "intervals"):
            with self.subTest(lesson=name):
                section = guide.split(f"## {name.title()}\n", 1)[1].split("\n## ", 1)[0]
                commands = re.findall(r"^>>> (.*)$", section, re.M)
                self.assertTrue(commands)
                short, expected = self.experiment(name)
                run = self.run_source(name, "--shell", commands=(
                    "\n".join(commands) + '\nprint("Back to the catalogue")\n' + short + "exit()\n"))
                self.assertEqual(run.returncode, 0, run.stderr)
                self.assertEqual(run.stderr.count("Traceback"), int(name == "parcels"), run.stderr)
                if name == "parcels":
                    self.assertIn("ValueError: unloaded repeats", run.stderr)
                answers = run.stdout.split("Back to the catalogue")[-1].replace(">>> ", "").strip()
                self.assertEqual(answers.splitlines(), expected)

    def test_shell_supports_both_argument_orders_and_rejects_conflicting_actions(self):
        run = self.run_source("--shell", "private-graph.py", commands="len(edges)\nexit()\n")
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertIn("private_graph.py", run.stdout)
        self.assertIn("4", run.stdout.split("Type exit() to return to the terminal.")[-1])
        for args in (("--list", "pi"), ("--all", "pi"), ("--shell", "--all"),
                     ("--list", "--shell"), ("--shell", "../pi.py")):
            with self.subTest(args=args):
                result = self.run_source(*args)
                self.assertEqual(result.returncode, 2)
                self.assertNotIn("--- ", result.stdout)

    def test_direct_scripts_work_from_an_uninstalled_checkout(self):
        for path in SCRIPTS:
            with self.subTest(script=path.name):
                result = self.launch(path)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertIn(f"/{path.name}", result.stdout)
                self.assertIn("main() to follow along", result.stdout)
                self.assertIn(f"examples/{path.name} --shell", result.stdout)

    def test_shared_lesson_code_is_available_from_outside_the_checkout(self):
        with tempfile.TemporaryDirectory() as folder:
            for entry in ((EXAMPLES / "shifts.py",), (EXAMPLES / "__main__.py", "shifts")):
                with self.subTest(entry=entry):
                    result = self.launch("-I", *entry, "--shell", cwd=folder,
                                         commands="valid_rota(plan)\nexit()\n")
                    self.assertEqual(result.returncode, 0, result.stderr)
                    self.assertIn("README.md under shifts", result.stdout)
                    self.assertIn("True", result.stdout.split("Type exit() to return to the terminal.")[-1])

    def test_metadata_alone_does_not_disable_source_fallback(self):
        with tempfile.TemporaryDirectory() as folder:
            self.write_metadata(folder)
            result = self.launch(EXAMPLES / "route.py", cwd=folder, pythonpath=folder)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("Using the local src/", result.stderr)
            self.assertIn("['home', 'park', 'home']", result.stdout)

    def test_direct_lookups_honour_shell_and_help_on_a_legacy_pipe(self):
        # Both dotted module names and direct file paths used to discard
        # all arguments. Try both forms with no installed library.
        for target in (["-m", "examples.untyped_lambda"], ["examples/untyped_lambda.py"]):
            with self.subTest(target=target):
                for option, status in (("--help", 0), ("--shel", 2), ("--shell", 0)):
                    result = self.launch(
                        "-OO", *target, option, commands='print("Same ID", support(result) == {y})\nexit()\n',
                    )
                    self.assertEqual(result.returncode, status, result.stderr)
                    if option == "--shell":
                        self.assertIn("λz.y", result.stdout)
                        self.assertIn("Same ID True", result.stdout)
                    else:
                        self.assertIn("--shell", result.stderr + result.stdout)
                        self.assertNotIn("λz.y", result.stdout)

    def test_script_uses_installed_library_and_local_lesson(self):
        # The catalogue explicitly reads src/. A direct script can exercise
        # a wheel from the same repository even if another examples package
        # is already present elsewhere on the import path.
        library = Path(nominal_sets.__file__).resolve()
        with tempfile.TemporaryDirectory() as folder:
            other = Path(folder) / "examples"
            other.mkdir()
            (other / "__init__.py").write_text('raise RuntimeError("wrong runner")', encoding="utf-8")
            # Supply matching metadata even for source-only development tests.
            self.write_metadata(folder)
            result = self.launch(
                EXAMPLES / "route.py", "--shell", cwd=folder,
                pythonpath=os.pathsep.join((folder, str(library.parents[1]))),
                commands='import os\nprint("Library", os.path.realpath(nominal_sets.__file__))\nexit()\n',
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("Library " + str(library), result.stdout)

    def test_old_install_cannot_break_help_or_a_new_lesson(self):
        with tempfile.TemporaryDirectory() as folder:
            old = Path(folder) / "nominal_sets"
            old.mkdir()
            (old / "__init__.py").write_text('raise RuntimeError("old installation")', encoding="ascii")
            self.write_metadata(folder, "0")
            for target in (["-m", "examples.route"], ["examples/route.py"], ["-m", "examples", "route"]):
                with self.subTest(target=target):
                    run = self.launch(*target, pythonpath=folder)
                    self.assertEqual(run.returncode, 0, run.stderr)
                    self.assertIn("['home', 'park', 'home']", run.stdout)
                    if target[-1] != "route":
                        self.assertIn("Using the local src/", run.stderr)
                        help_text = self.launch(*target, "--help", pythonpath=folder)
                        self.assertEqual(help_text.returncode, 0, help_text.stderr)
                        self.assertIn("--shell", help_text.stdout)

    def test_lambda_lesson_shows_why_the_second_input_matters(self):
        run = self.run_source("untyped-lambda")
        self.assertEqual(run.returncode, 0, run.stderr)
        # Check the order of the worked steps, leaving the explanations free to change.
        self.assertIn("Running examples/untyped_lambda.py", run.stdout)
        self.assertIn("examples/README.md", run.stdout)
        lines = iter(run.stdout.splitlines())
        for step in ('pick("y")("z") → \'y\'', "keep_first = lam(x, lam(y, Var(x)))",
                     "result = whnf(App(keep_first, Var(y)))", "(λx.λy.x) y → λz.y",
                     "alpha_eq(result, lam(z, Var(y))) → True", "(λz.y) z → y", "(λy.y) z → z",
                     "Is the argument y still free? True"):
            self.assertTrue(any(step in line for line in lines), f"Missing or out of order: {step}")

    def test_typos_and_paths_do_not_run_scripts(self):
        for item in ("systemf", "no", "../anything", "", "__main__"):
            result = self.run_source(item)
            self.assertEqual(result.returncode, 2)
            self.assertIn("--list", result.stderr)
            if item in ("systemf", "no"):
                self.assertIn("system_f" if item == "systemf" else "no_lf", result.stderr)
            self.assertNotIn("Traceback", result.stderr)
            self.assertNotIn("--- ", result.stdout)
