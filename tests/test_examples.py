"""Run the lessons and check the catalogue, interactive prompts and printed answers."""

if __name__ == "__main__":
    from pathlib import Path
    from runpy import run_path
    helper = Path(__file__).resolve().with_name("_direct.py")
    if not helper.is_file():
        raise SystemExit(f"No tests ran. Incomplete source tree. Restore {helper}.")
    run = run_path(str(helper))["run"]
    raise SystemExit(run(__file__, __doc__))

import contextlib
import doctest
from io import StringIO
import os
from pathlib import Path
import re
import runpy
import shutil
import subprocess
import sys
import tempfile

import nominal_sets
from tests._checks import CommandCase, EXAMPLES, ROOT, capture, lesson_section

SCRIPTS = sorted(p for p in EXAMPLES.glob("*.py") if not p.stem.startswith("_"))


class ExampleScripts(CommandCase):
    def test_add_works_before_either_numeral_is_known(self):
        # Reversing operands or decoding and adding in Python can give
        # the right answer on every pair of literal numerals.
        from nominal_sets import system_f as f
        add = runpy.run_path(str(EXAMPLES / "system_f.py"))["add"]
        steps, seed = f.var("n", f.nat), f.var("n", f.nat)
        expression = add(steps, seed)
        self.assertEqual(expression, f.App(f.App(f.TApp(steps, f.nat), f.suc), seed))
        self.assertEqual(f.type_of(expression), f.nat)

    def test_exchange_uses_two_distinct_registers_even_with_the_same_label(self):
        from nominal_sets import assembly as asm
        exchange = runpy.run_path(str(EXAMPLES / "assembly.py"))["double_and_swap"]
        source = asm.add(asm.Lit(4), asm.Lit(5), exchange, hint="w")
        first, second_add = source.continuation.open()
        second, last = second_add.continuation.open()
        self.assertNotEqual(first, second)
        self.assertEqual((second_add.left, second_add.right), (asm.Var(first), asm.Var(first)))
        self.assertEqual(last, asm.Swp(asm.Var(first), asm.Var(second), asm.Ret(asm.Var(second))))

    def test_every_script_is_listed_in_both_guides(self):
        self.assertTrue(SCRIPTS)
        home = (ROOT / "README.md").read_text(encoding="utf-8")
        self.assertIn("](docs/README.md)", home)
        self.assertIn("](examples/README.md#choose-a-script)", home)
        for folder, prefix in ((ROOT / "docs", "../examples/"), (EXAMPLES, "")):
            with self.subTest(folder=folder):
                guide = (folder / "README.md").read_text(encoding="utf-8")
                links = re.findall(r"\]\(" + re.escape(prefix) + r"(\w+\.py)\)", guide)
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

    def test_source_extension_is_local_and_inert_without_onnx(self):
        with tempfile.TemporaryDirectory() as folder:
            (Path(folder) / "optional.py").write_text('raise RuntimeError("unrelated module")')
            result = subprocess.run(
                [sys.executable, "-I", "-S", "-c",
                 "import sys; sys.path[:0] = sys.argv[1:]; import optional.onnx_loop; "
                 "print(sorted(set(sys.modules) & {'onnx', 'numpy'}))", str(ROOT), folder],
                cwd=folder, capture_output=True, text=True,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(result.stdout.strip(), "[]")

    def test_loading_definitions_does_not_run_a_demonstration(self):
        for script in SCRIPTS:
            with self.subTest(script=script.name):
                stream = StringIO()
                with contextlib.redirect_stdout(stream), contextlib.redirect_stderr(stream):
                    namespace = runpy.run_path(str(script))
                self.assertEqual(stream.getvalue(), "")
                self.assertTrue(callable(namespace.get("main")))

    def test_import_a_copied_lesson_with_only_the_library(self):
        # A learner may want one builder in a notebook without our launcher.
        shared = {"shifts", "rotation", "checkpoints", "aliases"}
        # Restoring sys.modules after importing a lesson leaves stale classes
        # on its parent package. Give each copied module its own interpreter.
        library = str(Path(nominal_sets.__file__).resolve().parents[1])
        program = (
            "import importlib, sys\n"
            "sys.path[:0] = sys.argv[1:3]\n"
            "lesson = importlib.import_module(sys.argv[3])\n"
            "print('Imported')\n"
            "lesson.main()\n"
        )
        for script in SCRIPTS:
            if script.stem in shared:
                continue
            with self.subTest(lesson=script.stem), tempfile.TemporaryDirectory() as folder:
                shutil.copy(script, folder)
                result = subprocess.run(
                    [sys.executable, "-ISB", "-X", "utf8", "-c", program, folder, library, script.stem],
                    cwd=folder, capture_output=True, encoding="utf-8", timeout=30,
                )
                self.assertEqual(result.returncode, 0, result.stderr)
                first, _, demonstration = result.stdout.partition("\n")
                self.assertEqual(first, "Imported")
                self.assertTrue(demonstration.strip())

    def test_copied_files_explain_how_to_run_a_lesson(self):
        with tempfile.TemporaryDirectory() as folder:
            for script in SCRIPTS:
                with self.subTest(lesson=script.name):
                    copy = shutil.copy(script, folder)
                    with self.assertRaisesRegex(SystemExit, "full Nominal Sets source tree.*examples/ folder.*VERSION.*src/.*optional/"):
                        runpy.run_path(copy, run_name="__main__")

    def test_private_reply_forwards_the_actual_message(self):
        from examples import pi
        from nominal_sets.pi import Parallel, Send, receive, steps

        demo, output = capture(pi.main)
        self.assertIn("final == Send(report, value) gives True", output)
        client, request, report = demo["client"], demo["request"], demo["report"]
        self.assertEqual(nominal_sets.support(client), {request, report})
        self.assertEqual(demo["final"], Send(report, demo["value"]))
        # A reader that ignores its input cannot detect a wrong payload.
        # Keep the client fixed while changing the reply under the same label.
        replacement = nominal_sets.Name(demo["value"].hint)
        other = receive(request, lambda address: Send(address, replacement))
        connected, = steps(Parallel(client, other))
        self.assertEqual(steps(connected), (Send(report, replacement),))
        self.assertEqual(steps(demo["race"]), (Send(request, demo["b"]), Send(request, demo["a"])))

    def test_listener_receives_both_messages_on_the_same_public_channel(self):
        from examples import pi_fm
        from nominal_sets.pi import Stop
        from nominal_sets.pi_fm import Output, transitions

        demo, _ = capture(pi_fm.main)
        # Distinguish a new address from a changed mailbox, a public
        # address or a third send. Any of these can break bisimilarity.
        for label in ("shared", "separate"):
            with self.subTest(sender=label):
                first, = transitions(demo[label])
                private, (action, rest) = first.open()
                self.assertEqual(action, Output(demo["a"], private))
                second, = transitions(rest)
                fresh, (action, done) = second.open()
                expected = private if label == "shared" else fresh
                self.assertEqual(action, Output(demo["a"], expected))
                self.assertEqual(done, Stop())

    def test_private_exchange_really_forwards_its_input(self):
        from examples import pi_fm
        from nominal_sets.pi import Send

        demo, _ = capture(pi_fm.main)
        # Tau(report) has matching behaviour but implements no exchange.
        (channel,), pair = demo["handshake"].scope.open()
        self.assertEqual(pair.left, Send(channel, demo["a"]))
        self.assertEqual(pair.right.channel, channel)
        message = nominal_sets.Name("public")
        self.assertEqual(pair.right.binding.instantiate(message), Send(demo["a"], message))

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
        from nominal_sets import alpha_eq
        from nominal_sets.debruijn import Index, Scope
        from nominal_sets.no_core import Const
        from nominal_sets.no_lf import BASE, Arrow, ILam

        self.assertEqual(display(Scope(Index(0))), "(λ. #0)")
        # A distance alone says nothing about the binder's type or sort.
        for left, right in (
            (ILam(BASE, Index(0)), ILam(Arrow(BASE, BASE), Index(0))),
            (Scope(Index(0), "term"), Scope(Index(0), "proof")),
        ):
            with self.subTest(left=left, right=right):
                self.assertEqual((display(left), display(right)), ("(λ. #0)", "(λ. #0)"))
                self.assertFalse(alpha_eq(left, right))
        self.assertEqual(display(Scope(0)), "(λ. 0)")
        self.assertEqual(display(Scope(Const("ofApp"))), "(λ. ofApp)")
        for text in ("#0", "0", " ", ")", "(λ. #0)", "\n"):
            with self.subTest(constant=text):
                self.assertEqual(display(Scope(Const(text))), f"(λ. {text!r})")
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


class SourceRunner(CommandCase):
    def experiment(self, name):
        """Replay the same short exercise alone or after a longer walkthrough."""
        section = lesson_section(name)
        self.assertIn(f"python -m examples {name} --shell", section)
        block = section.split("```python\n", 1)[1].split("```", 1)[0]
        answers = [line.split("  # ", 1)[1] for line in block.splitlines() if "  # " in line]
        self.assertGreaterEqual(len(answers), 2)
        return block, answers

    def launch(self, *args, commands="", cwd=ROOT, pythonpath="", status=0, errors=()):
        # No site packages or environment variables should be needed. The
        # script also needs to handle a legacy encoding on a redirected pipe.
        result = subprocess.run(
            [sys.executable, "-S", *args], cwd=cwd, capture_output=True, input=commands,
            encoding="utf-8", env={**os.environ, "PYTHONPATH": pythonpath, "PYTHONSAFEPATH": "",
                                    "PYTHONNOUSERSITE": "", "PYTHONIOENCODING": "ascii"},
        )
        self.assertEqual(result.returncode, status, result.stderr)
        self.assertEqual(result.stderr.count("Traceback"), len(errors), result.stderr)
        self.assert_contains(result.stderr, *errors)
        return result

    def run_source(self, *args, **options):
        return self.launch("-m", "examples", *args, **options)

    def write_metadata(self, folder, version=None):
        if version is None:
            version = (ROOT / "VERSION").read_text("ascii").strip()
        meta = Path(folder) / f"nominal_sets-{version}.dist-info"
        meta.mkdir()
        (meta / "METADATA").write_text(f"Name: nominal-sets\nVersion: {version}\n", encoding="ascii")

    def test_help_explains_where_to_start_and_how_to_choose(self):
        result = self.run_source("--help")
        self.assert_contains(result.stdout, "examples/route.py", "main()", "--shell", "-m examples --list",
                             "-m examples functions", "-m examples loop --shell")

        help_text = self.run_source("private_graph", "--help")
        self.assertRegex(help_text.stdout, r"private_graph +3 +Reuse a path twice")

    def test_catalogue_and_checkout_are_runnable_without_installation(self):
        listing = self.run_source("--list")
        self.assertIn("-m examples functions", listing.stdout)
        from examples.__main__ import lesson_name

        header, command, *lines = listing.stdout.splitlines()
        self.assertIn("Choose by name or number", header)
        self.assertTrue(command.startswith("  "))
        self.assertTrue(command.endswith(" functions --shell"))
        rows = [line.split(maxsplit=2) for line in lines]
        names = [row[0] for row in rows]
        for i, (name, number, description) in enumerate(rows, 1):
            self.assertEqual(number, str(i))
            self.assertEqual(lesson_name(number), name)
            self.assertEqual(lesson_name(f"Lesson {number}"), name)
            self.assertTrue(description)
        self.assertEqual(names[0], "route")
        self.assertCountEqual(names, [path.stem for path in SCRIPTS])
        for args in ((), ("system_f.py",), ("17",), ("--all",)):
            with self.subTest(args=args):
                run = self.run_source(*args)
                self.assertEqual(re.findall(r"^--- (\w+) ---$", run.stdout, re.M),
                                 names if args == ("--all",) else ["system_f" if args else "route"])

    def test_first_lesson_is_an_editable_python_dictionary(self):
        run = self.run_source()
        self.assert_contains(
            run.stdout, "Running examples/route.py", "from nominal_sets import Abs, Name",
            "['home', 'park', 'home']", "['school', 'park', 'school']",
            "'button': 'start'", "-m examples --shell",
        )

    def test_shell_has_the_actual_template_and_can_recover_from_a_typo(self):
        result = self.run_source("--shell", errors=("AttributeError",), commands=(
            'route.instatiate("work")\nroute.instantiate("work")\n'
            'start == Name("start")\nsupport(route) == set()\nexit()\n'))
        self.assert_contains(result.stdout, "['work', 'park', 'work']", "False", "True")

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
        self.assertEqual(result.stderr, "")
        self.assertIn("Still here True True", result.stdout)

    def test_callback_recipe_uses_the_live_closure_in_the_functions_shell(self):
        lesson = self.run_source("functions")
        recipe = [line for line in lesson.stdout.splitlines()
                  if line.startswith(("field = ", "form = ", "filled_pair = ", "ticket, ", "number, "))]
        self.assertEqual(len(recipe), 5)
        self.assert_contains(lesson.stdout, "incoming(ticket) == (x, ticket)  gives True",
                             "handler(number) == (x, 42)  gives True")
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
        self.assertEqual(run.stderr, "")
        output = run.stdout.split("Type exit() to return to the terminal.")[-1]
        self.assert_contains(output, "Second ticket True True", "Remembered True True", "Numbered True True")

    def test_every_experiment_runs_in_its_own_shell(self):
        # These snippets start with the live values printed by main().
        # Run the literal lines, including comments, in a fresh interpreter
        # so names from an earlier lesson cannot hide missing dependencies.
        for script in SCRIPTS:
            name = script.stem
            with self.subTest(lesson=name):
                block, expected = self.experiment(name)
                result = self.run_source(name, "--shell", commands=block + "exit()\n")
                self.assertNotIn("Error:", result.stderr)
                # The hint must agree with the guide. Only count results
                # actually printed at the prompt, after that hint.
                intro, marker, output = result.stdout.partition("Type exit() to return to the terminal.")
                self.assertTrue(marker)
                self.assertIn(f"Running examples/{name}.py", intro)
                # A working link in the README cannot rescue a stale console hint.
                guide = re.search(r"Walkthrough in (docs/[A-Z_]+\.md)\.", intro)
                self.assertIsNotNone(guide, intro)
                self.assertTrue((ROOT / guide[1]).is_file())
                section = lesson_section(name)
                link = re.search(r"\[Guide\]\(\.\./" + re.escape(guide[1]) + r"(?:#([\w-]+))?\)", section)
                self.assertIsNotNone(link, section)
                titles = re.findall(r'^Look for the heading "(.+)"\.$', intro, re.M)
                if link[1]:
                    title, = titles
                    self.assertIn(f"\n## {title}\n", (ROOT / guide[1]).read_text(encoding="utf-8"))
                    self.assertEqual(title.lower().replace(" ", "-"), link[1])
                else:
                    self.assertFalse(titles)
                self.assertIn(block.splitlines()[0].split("  # ")[0] + "\nExpect " + expected[0], intro)
                answers = output.replace(">>> ", "").strip().splitlines()
                self.assertEqual(answers, expected)

    def test_retyped_sender_keeps_its_name_when_the_prompt_changes(self):
        # The function created in main() can be a genuine closure while
        # a copy of the printed lambda at >>> reads a changing global.
        text = self.run_source("functions").stdout
        setup = text[text.index('x, y = Name('):text.index('pair = remember(x)') + len('pair = remember(x)')]
        run = self.run_source("functions", "--shell", commands=(
            setup + "\nsaved = x\nx = Name('x')\nprint('Same sender?', pair(x) == (saved, x))\nexit()\n"))
        self.assertIn("Same sender? True", run.stdout)

    def test_loop_walkthrough_and_catalogue_share_a_fresh_offline_prompt(self):
        guide = (ROOT / "docs/LOOP.md").read_text(encoding="utf-8")
        commands = re.findall(r"^>>> (.*)$", guide, re.M)
        self.assertTrue(commands)
        first = guide.split("## Try it\n", 1)[1].split("```python\n", 1)[1].split("```", 1)[0]
        short, answers = self.experiment("loop")
        result = self.run_source("loop", "--shell", commands=(
            first + "\n".join(commands) + '\nprint("Back to the catalogue")\n' + short + "exit()\n"))
        transcript, marker, after = result.stdout.partition("Back to the catalogue")
        self.assertTrue(marker)
        session = transcript.partition("Type exit() to return to the terminal.")[2]
        self.assertEqual(session.replace(">>> ", "").strip().splitlines()[:3],
                         ["(16, 8)", "(16, 16)", "16"])
        self.assertNotIn("fixed = condition(", transcript.split("At >>> type")[-1].split("Type exit()")[0])
        self.assertIn("('Less', 'i', 'input')", session)
        self.assertEqual(after.replace(">>> ", "").strip().splitlines(), answers)

    def test_long_walkthrough_preserves_the_short_experiment_in_the_same_shell(self):
        # Doctests in isolation miss a subtle failure. Reusing a spelling in
        # a walkthrough can disconnect a Name from an object built by main().
        # Try the complete guide, then the exercise without restarting Python.
        for script in SCRIPTS:
            name = script.stem
            with self.subTest(lesson=name):
                section = lesson_section(name)
                path = re.search(r"\[Guide\]\(\.\./(docs/[A-Z_]+\.md)", section)[1]
                text = (ROOT / path).read_text(encoding="utf-8")
                if path in ("docs/PROGRAMS.md", "docs/SLIGHTLY_INFINITE.md"):
                    text, = [part for part in re.split(r"(?m)^## ", text)[1:]
                             if f"](../examples/{script.name})" in part]
                examples = doctest.DocTestParser().get_examples(text)
                self.assertTrue(examples)
                commands = "".join(case.source + ("\n" if case.source.count("\n") > 1 else "")
                                   for case in examples)
                short, expected = self.experiment(name)
                # A guide may reconstruct an equivalent term or reimport
                # a helper. Catch a changed free name even in an object
                # which the short exercise never happens to inspect.
                # A second reference to the same list will also see a
                # destructive pop() or clear(). Keep independent data.
                save = (
                    "def _copy(x):\n"
                    "    if type(x) is dict:\n"
                    "        return {k:_copy(v) for k,v in x.items()}\n"
                    "    if type(x) in (list, set, tuple):\n"
                    "        return type(x)(_copy(v) for v in x)\n"
                    "    return x\n\n"
                    "_original = {k:v for k,v in globals().items() if not k.startswith('_')}\n"
                    "_saved = {k:_copy(v) for k,v in _original.items() "
                    "if type(v) in (list, dict, set, tuple)}\n"
                )
                check = (
                    "from nominal_sets import alpha_eq as _same\n"
                    "for _key, _old in _original.items():\n"
                    "    _new = globals()[_key]\n"
                    "    if _old is _new:\n"
                    "        continue\n"
                    "    if callable(_old):\n"
                    # Guides import helpers afresh and even redefine remember().
                    # Replacing a helper with an unrelated one must still fail.
                    "        _name = getattr(_old, '__name__', None)\n"
                    "        if type(_old) is not type(_new) or getattr(_new, '__name__', None) != _name:\n"
                    "            raise AssertionError(_key)\n"
                    "        continue\n"
                    "    if not _same(_old, _new):\n"
                    "        raise AssertionError(_key)\n\n"
                    "for _key, _old in _saved.items():\n"
                    "    if _original[_key] != _old:\n"
                    "        raise AssertionError(_key)\n\n"
                )
                # Check in both directions. A short exercise can also
                # replace a guide's saved process with an address, or a
                # ticket type with the result of spending the ticket.
                errors = [case.exc_msg.strip() for case in examples if case.exc_msg]
                run = self.run_source(name, "--shell", errors=errors, commands=(
                    save + commands + check + 'print("Back to the catalogue")\n'
                    + save + short + check + "exit()\n"))
                output = run.stdout.partition("Type exit() to return to the terminal.")[2]
                output = output.replace(">>> ", "").replace("... ", "")
                before, marker, after = output.partition("Back to the catalogue\n")
                self.assertTrue(marker, run.stderr)
                self.assertEqual(before.strip(), "".join(case.want for case in examples
                                                         if not case.exc_msg).strip())
                self.assertEqual(after.strip().splitlines(), expected)

    def test_shell_supports_both_argument_orders_and_rejects_conflicting_actions(self):
        run = self.run_source("--shell", "private-graph.py", commands="len(edges)\nexit()\n")
        self.assertIn("private_graph.py", run.stdout)
        self.assertIn("4", run.stdout.split("Type exit() to return to the terminal.")[-1])
        for args in (("--list", "pi"), ("--all", "pi"), ("--shell", "--all"),
                     ("--list", "--shell"), ("--shell", "../pi.py")):
            with self.subTest(args=args):
                result = self.run_source(*args, status=2)
                self.assertNotIn("--- ", result.stdout)

    def test_direct_scripts_work_from_an_uninstalled_checkout(self):
        for path in SCRIPTS:
            with self.subTest(script=path.name):
                result = self.launch(path)
                self.assert_contains(result.stdout, f"/{path.name}", "main() to follow along",
                                     f"examples/{path.name} --shell")

    def test_follow_up_uses_the_interpreter_that_ran_the_lesson(self):
        from nominal_sets.__main__ import python_command

        python = python_command(local=True)
        for command, suffix in ((("examples/route.py",), "examples/route.py --shell"),
                                (("-m", "examples"), "-m examples --shell")):
            with self.subTest(command=command):
                output = self.launch(*command).stdout
                self.assertIn(f"{python} {suffix}", [line.strip() for line in output.splitlines()])
        typo = self.run_source("systemf", "--shell", status=2)
        choices = [line.strip() for line in typo.stderr.splitlines()]
        self.assertIn(f"{python} -m examples system_f --shell", choices)
        self.assertIn(f"{python} -m examples --list", choices)

    def test_direct_help_and_isolated_catalogue_offer_copyable_commands(self):
        from nominal_sets.__main__ import python_command

        python = python_command(local=True)
        for flags, command in (([], " -m examples"), (["-s"], " -s -m examples"),
                               (["-I"], " -I examples/__main__.py")):
            with self.subTest(flags=flags):
                catalogue = python + command
                help_text = self.launch(*flags, "examples/route.py", "--help").stdout
                self.assertEqual(help_text.splitlines()[-1].strip(), catalogue + " --list")
                listing = self.launch(*flags, "examples/__main__.py", "--list").stdout
                self.assertEqual(listing.splitlines()[1].strip(), catalogue + " functions --shell")
                sql = self.launch(*flags, "examples/aliases.py").stdout
                self.assertIn(catalogue + " loop --shell", [line.strip() for line in sql.splitlines()])

    def test_shared_lesson_code_is_available_from_outside_the_checkout(self):
        with tempfile.TemporaryDirectory() as folder:
            for entry in ((EXAMPLES / "shifts.py",), (EXAMPLES / "__main__.py", "shifts")):
                with self.subTest(entry=entry):
                    result = self.launch("-I", *entry, "--shell", cwd=folder,
                                         commands="valid_rota(plan)\nexit()\n")
                    self.assertIn("README.md under shifts", result.stdout)
                    self.assertIn(ROOT.as_posix(), result.stdout.replace("\\", "/"))
                    self.assertIn("True", result.stdout.split("Type exit() to return to the terminal.")[-1])

    def test_catalogue_by_path_explains_where_to_run_the_next_command(self):
        with tempfile.TemporaryDirectory() as folder:
            for args in (("--list",), ("--help",), ("intervals",)):
                with self.subTest(args=args):
                    run = self.launch("-I", EXAMPLES / "__main__.py", *args, cwd=folder)
                    self.assertIn("beside pyproject.toml", run.stdout)
                    self.assertLess(run.stdout.index(str(ROOT)), run.stdout.index("-I examples/__main__.py"))

    def test_loop_number_and_title_open_the_lesson_named_in_the_sql_ending(self):
        for label in ("19", "lesson 19", "Which 2 stops the loop?", "loop.py"):
            with self.subTest(label=label):
                result = self.run_source(label, "--shell", commands="run(captured, 1)\nexit()\n")
                intro, marker, prompt = result.stdout.partition("Type exit() to return to the terminal.")
                self.assertTrue(marker)
                self.assertIn("--- loop ---", intro)
                self.assertIn("run(before, 1), run(captured, 1)\nExpect (16, 8)", intro)
                self.assertEqual(prompt.replace(">>> ", "").strip(), "8")

    def test_sql_shortcuts_and_extra_experiment(self):
        for alias in ("sql", "20"):
            run = self.run_source(alias)
            self.assert_contains(run.stdout, "--- aliases ---", "Binding Check accepts ['baba']",
                                 "-m examples loop --shell")
            self.assertNotIn("try_it.py", run.stdout)
        guide = (ROOT / "docs/ALIASES.md").read_text("utf-8")
        extra = guide.split("```python\n", 1)[1].split("```", 1)[0]
        if "SQLite unavailable" in run.stdout:
            self.assertIn("experiment(", extra)
        else:
            run = self.run_source("aliases", "--shell", commands=extra + "exit()\n")
            session = run.stdout.partition("Type exit() to return to the terminal.")[2]
            self.assertIn("[(1, None), (2, None)], [(1, None), (2, None)]", session)
            self.assertIn("[(1, 2), (2, None)], [(1, None), (2, 1)]", session)

    def test_guide_imports_keep_the_same_lesson_objects(self):
        commands = (
            "from examples import aliases as session_module\n"
            "print('Shared', session_module.DATA is DATA, session_module.SCHEMA is SCHEMA, "
            "session_module.experiment is experiment)\n"
            "print('Review', issubclass(Unsupported, ValueError))\nexit()\n"
        )
        for entry in (("-m", "examples", "aliases"), (EXAMPLES / "aliases.py",)):
            with self.subTest(entry=entry):
                run = self.launch(*entry, "--shell", commands=commands)
                self.assert_contains(run.stdout, "Shared True True True", "Review True")

    def assert_restart(self, folder, name, entry, module, source):
        """Preload a competing copy and verify the restarted prompt uses local definitions."""
        startup = (
            "import runpy, sys\n"
            "sys.path.insert(0, sys.argv.pop(1))\n"
            f"import {module}\n"
            "sys.path.pop(0)\n"
            "runpy.run_path(sys.argv.pop(1), run_name='__main__')\n"
        )
        with self.subTest(entry=entry):
            result = self.launch(
                "-I", "-B", "-c", startup, folder, *entry, "--shell", cwd=folder,
                commands=f"import {module} as loaded\nprint('Source', loaded.__file__)\nexit()\n")
            self.assertIn("another copy of " + module.partition(".")[0], result.stderr)
            self.assertEqual(result.stdout.count(f"--- {name} ---"), 1)
            self.assertIn("Source " + str(ROOT / source), result.stdout)

    def test_direct_lesson_uses_its_own_launcher_before_importing_examples(self):
        with tempfile.TemporaryDirectory() as folder:
            other = Path(folder) / "examples"
            other.mkdir()
            (other / "__init__.py").touch()
            (other / "__main__.py").write_text("raise RuntimeError('different runner')", encoding="ascii")
            cases = [(name, EXAMPLES / f"{name}.py") for name in ("route", "aliases")]
            # A shortcut named after another real lesson must still run its
            # target. Windows may require permission to create symlinks.
            shortcut = Path(folder) / "route.py"
            try:
                shortcut.symlink_to(EXAMPLES / "aliases.py")
            except (OSError, NotImplementedError):
                pass
            else:
                cases.append(("aliases", shortcut))
            for name, script in cases:
                self.assert_restart(folder, name, (script,), "examples", "examples/__init__.py")

    def test_preloaded_sql_checker_does_not_replace_the_local_one(self):
        with tempfile.TemporaryDirectory() as folder:
            shutil.copytree(ROOT / "optional", Path(folder) / "optional",
                            ignore=shutil.ignore_patterns("__pycache__"))
            for entry in ((EXAMPLES / "__main__.py", "aliases"), (EXAMPLES / "aliases.py",)):
                self.assert_restart(folder, "aliases", entry, "optional.bindingcheck.sql",
                                    "optional/bindingcheck/sql.py")

    def test_direct_script_needs_a_readable_version_to_choose_the_library(self):
        with tempfile.TemporaryDirectory() as folder:
            examples = Path(folder) / "examples"
            examples.mkdir()
            for name in ("__init__.py", "__main__.py", "route.py"):
                shutil.copyfile(EXAMPLES / name, examples / name)
            for data in (None, b"  ", b"\xff"):
                with self.subTest(version=data):
                    if data is not None:
                        (Path(folder) / "VERSION").write_bytes(data)
                    self.assert_blocked(examples / "route.py", "Restore", "VERSION", status=1)

    def test_metadata_alone_does_not_disable_source_fallback(self):
        with tempfile.TemporaryDirectory() as folder:
            self.write_metadata(folder)
            result = self.launch(EXAMPLES / "route.py", cwd=folder, pythonpath=folder)
            self.assertIn("Using the local src/", result.stderr)
            self.assertIn("['home', 'park', 'home']", result.stdout)

    def test_direct_lookups_honour_shell_and_help_on_a_legacy_pipe(self):
        # Both dotted module names and direct file paths used to discard
        # all arguments. Try both forms with no installed library.
        for target in (["-m", "examples.untyped_lambda"], ["examples/untyped_lambda.py"]):
            with self.subTest(target=target):
                for option, status in (("--help", 0), ("--shel", 2), ("--shell", 0)):
                    result = self.launch(
                        "-OO", *target, option, status=status, commands='print("Same ID", support(result) == {y})\nexit()\n',
                    )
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
        with tempfile.TemporaryDirectory() as folder:
            library = Path(folder).resolve() / "nominal_sets" / "__init__.py"
            shutil.copytree(ROOT / "src/nominal_sets", library.parent, ignore=shutil.ignore_patterns("__pycache__"))
            other = Path(folder) / "examples"
            other.mkdir()
            (other / "__init__.py").write_text('raise RuntimeError("wrong runner")', encoding="utf-8")
            # Supply matching metadata even for source-only development tests.
            self.write_metadata(folder)
            result = self.launch(
                EXAMPLES / "route.py", "--shell", cwd=folder,
                pythonpath=folder,
                commands='import os\nprint("Library", os.path.realpath(nominal_sets.__file__))\nexit()\n',
            )
            self.assertIn("Library " + str(library), result.stdout)

    def test_matching_metadata_does_not_bless_an_unrelated_copy_on_pythonpath(self):
        with tempfile.TemporaryDirectory() as folder:
            earlier = Path(folder) / "old"
            shadow = earlier / "nominal_sets"
            shadow.mkdir(parents=True)
            (shadow / "__init__.py").write_text('raise RuntimeError("wrong source")', encoding="ascii")
            self.write_metadata(folder)
            installed = Path(folder) / "nominal_sets"
            installed.mkdir()
            (installed / "__init__.py").touch()
            for entry in ((EXAMPLES / "route.py",), ("-m", "examples.route")):
                with self.subTest(entry=entry):
                    result = self.launch(*entry, pythonpath=os.pathsep.join((str(earlier), folder)))
                    self.assertIn("Using the local src/", result.stderr)
                    self.assertIn("['home', 'park', 'home']", result.stdout)

    def test_old_install_cannot_break_help_or_a_new_lesson(self):
        with tempfile.TemporaryDirectory() as folder:
            old = Path(folder) / "nominal_sets"
            old.mkdir()
            (old / "__init__.py").write_text('raise RuntimeError("old installation")', encoding="ascii")
            self.write_metadata(folder, "0")
            for target in (["-m", "examples.route"], ["examples/route.py"], ["-m", "examples", "route"]):
                with self.subTest(target=target):
                    run = self.launch(*target, pythonpath=folder)
                    self.assertIn("['home', 'park', 'home']", run.stdout)
                    if target[-1] != "route":
                        self.assertIn("Using the local src/", run.stderr)
                        help_text = self.launch(*target, "--help", pythonpath=folder)
                        self.assertIn("--shell", help_text.stdout)

    def test_lambda_lesson_shows_why_the_second_input_matters(self):
        run = self.run_source("untyped-lambda")
        # Check the order of the worked steps, leaving the explanations free to change.
        self.assert_contains(run.stdout, "Running examples/untyped_lambda.py", "examples/README.md")
        lines = iter(run.stdout.splitlines())
        for step in ('pick("y")("z") → \'y\'', "keep_first = lam(x, lam(y, Var(x)))",
                     "result = whnf(App(keep_first, Var(y)))", "(λx.λy.x) y → λz.y",
                     "alpha_eq(result, lam(z, Var(y))) → True", "(λz.y) z → y", "(λy.y) z → z",
                     "Is the argument y still free? True"):
            self.assertTrue(any(step in line for line in lines), f"Missing or out of order: {step}")

    def test_typos_and_paths_do_not_run_scripts(self):
        for item in ("systemf", "no", "../anything", "", "__main__", "0", "-1", "21", "99999"):
            result = self.run_source(item, status=2)
            self.assertIn("--list", result.stderr)
            if item in ("systemf", "no"):
                self.assertIn("system_f" if item == "systemf" else "no_lf", result.stderr)
            self.assertNotIn("--- ", result.stdout)
