"""Run the guide examples and check local links, citations and release versions.

See ../CONTRIBUTING.md#write-a-lesson
https://github.com/bellissimogiorno/nominal-sets/blob/main/CONTRIBUTING.md#write-a-lesson
"""

if __name__ == "__main__":
    from pathlib import Path
    from runpy import run_path
    helper = Path(__file__).resolve().with_name("_direct.py")
    if not helper.is_file():
        raise SystemExit(f"No tests ran. Incomplete source tree. Restore {helper}.")
    run = run_path(str(helper))["run"]
    raise SystemExit(run(__file__, __doc__))

import ast
import codeop
import doctest
from importlib import import_module
import os
from pathlib import Path
from pkgutil import iter_modules
import re
import unittest

import nominal_sets
from nominal_sets.__main__ import _version
from tests._checks import ROOT, lesson_section


ONNX_GUIDE = ROOT / "optional/onnx_loop/README.md"
DOCS = ROOT / "docs"
GUIDES = (sorted(ROOT.glob("*.md")) + sorted(DOCS.rglob("*.md"))
          + [ROOT / "examples/README.md", ONNX_GUIDE, ROOT / "optional/bindingcheck/SQL-LIMITS.md"])


def guide_sessions(guide):
    """Give each independent tutorial its own globals and preserve file line numbers."""
    text = guide.read_text(encoding="utf-8")
    sections = [text]
    # Readers can jump straight to these guides' major sections from a
    # link. Don't let an earlier import or a reused name mask missing setup.
    if guide == ROOT / "README.md" or guide.name in {
        "CORE.md", "FUNCTIONS.md", "NO_LF.md", "PROGRAMS.md", "SYSTEM_F.md", "SLIGHTLY_INFINITE.md",
    }:
        sections = re.split(r"(?m)(?=^## )", text)
    line = 0
    for section in sections:
        if "```pycon" in section:
            title = section.splitlines()[0].lstrip("# ")
            test = doctest.DocTestParser().get_doctest(section, {}, title, str(guide), line)
            yield doctest.DocTestCase(test)
        line += section.count("\n")


def load_tests(loader, tests, pattern):
    # Both optional suites exercise their own transcripts. Check links everywhere.
    for guide in GUIDES:
        if guide not in (ROOT / "docs/PROPERTIES.md", ONNX_GUIDE):
            tests.addTests(guide_sessions(guide))
    for _, module, package in iter_modules(nominal_sets.__path__):
        if not package:
            tests.addTests(doctest.DocTestSuite(import_module("nominal_sets." + module)))
    return tests


class ReleaseVersion(unittest.TestCase):
    def test_version_matches_install_and_guides(self):
        expected = (ROOT / "VERSION").read_text(encoding="ascii").strip()
        # A source run reads the checkout's VERSION. Release discovery loads
        # the installed distribution, so _version reads its package metadata.
        self.assertEqual(_version(), expected,
                         "Installed version differs from VERSION. In a fresh virtual environment "
                         'in this source directory run python -m pip install ".[test]" and retest.')
        self.assertIn(f"## {expected}\n", (ROOT / "CHANGELOG.md").read_text(encoding="utf-8"))
        for guide in ("README.md", "docs/PROPERTIES.md"):
            prose = (ROOT / guide).read_text(encoding="utf-8")
            wheels = re.findall(r"nominal_sets-([^-]+)-py3-none-any[.]whl", prose)
            self.assertEqual(set(wheels), {expected}, guide)
        for page in ("README.md", "PYPI.md"):
            prose = (ROOT / page).read_text(encoding="utf-8")
            self.assertEqual(re.findall(r"nominal-sets==([0-9.]+)", prose), [expected], page)


class ReaderExercises(unittest.TestCase):
    def test_literal_inputs_finish_at_the_interactive_prompt(self):
        # doctest compiles complete blocks, so it accepts a loop or function
        # missing the blank line that an interactive session needs.
        for guide in GUIDES:
            lines = guide.read_text(encoding="utf-8").splitlines()
            for i, line in enumerate(lines):
                if not line.startswith(">>> "):
                    continue
                end = i + 1
                while end < len(lines) and (lines[end] == "..." or lines[end].startswith("... ")):
                    end += 1
                source = "\n".join(text[4:] for text in lines[i:end])
                self.assertIsNotNone(codeop.compile_command(source),
                                     f"{guide.name} line {i + 1} needs a closing ... prompt")

    @staticmethod
    def run_program(source, filename):
        import subprocess
        import sys
        import tempfile

        with tempfile.TemporaryDirectory() as tmp:
            script = Path(tmp) / filename
            script.write_text(source, encoding="utf-8")
            # Use the package under test, even in a checkout with no installed wheel.
            py = [sys.executable, "-I", "-c",
                  "import runpy,sys; sys.path.insert(0, sys.argv[1]); runpy.run_path(sys.argv[2])",
                  str(Path(nominal_sets.__file__).resolve().parents[1]), str(script)]
            return subprocess.run(py, cwd=tmp, capture_output=True, text=True, timeout=30)

    def test_landing_page_programs_copy_into_fresh_files(self):
        # A preceding example must never supply a missing import or name.
        for page, filenames in (("README.md", ("trip.py", "delivery.py")),
                                ("PYPI.md", ("trip.py", "keep.py"))):
            guide = (ROOT / page).read_text(encoding="utf-8")
            programs = guide.split("```python\n")[1:]
            self.assertEqual(len(programs), len(filenames), page)
            for block, filename in zip(programs, filenames):
                with self.subTest(page=page, filename=filename):
                    source, prose = block.split("```", 1)
                    expected = prose.split("```text\n", 1)[1].split("```", 1)[0]
                    result = self.run_program(source, filename)
                    self.assertEqual(result.returncode, 0, result.stderr)
                    self.assertEqual(result.stdout, expected)
                    self.assertTrue(expected.strip())

    def test_delivery_program_can_be_copied_verbatim(self):
        import json

        guide = (ROOT / "README.md").read_text(encoding="utf-8")
        source = guide.split("### Prepare a delivery for export", 1)[1].split("```python\n", 1)[1].split("```", 1)[0]
        result = self.run_program(source, "delivery.py")
        self.assertEqual(result.returncode, 0, result.stderr)
        check, payload = result.stdout.splitlines()
        self.assertEqual(check, "True")
        self.assertEqual(json.loads(payload), {"from": "York", "to": "Leeds", "returns": "York"})
        failed = self.run_program(source.replace('{customer: "Leeds"}', '{}'), "delivery.py")
        self.assertNotEqual(failed.returncode, 0)
        self.assertIn("A delivery address is missing", failed.stderr)
        self.assertNotIn("{", failed.stdout)


SOURCE_URL = "https://github.com/bellissimogiorno/nominal-sets/blob/main/"


def module_help(path):
    """Read introductory text without running a CLI or requiring Hypothesis."""
    return ast.get_docstring(ast.parse(path.read_bytes())) or ""


class GuideLinks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Many files link to the same guide. Index its headings once per suite.
        cls.slugs = {}

    def check_destination(self, target, anchor):
        self.assertTrue(target.is_file(), str(target))
        if not anchor:
            return
        if target not in self.slugs:
            headings = re.findall(r"^#+ (.+)$", target.read_text(encoding="utf-8"), re.M)
            self.slugs[target] = {re.sub(r"[^\w -]", "", h.lower()).replace(" ", "-") for h in headings}
        self.assertIn(anchor, self.slugs[target], str(target))

    def test_local_files_and_sections(self):
        # Check inline links, including links in the PyPI description that
        # need an absolute URL because they appear outside the repository.
        for guide in GUIDES:
            prose = re.sub(r"```.*?```|`[^`]*`", "",
                           guide.read_text(encoding="utf-8"), flags=re.S)
            for url in re.findall(r"\]\(([^)]+)\)", prose):
                if url.startswith(SOURCE_URL):
                    parent, url = ROOT, url.removeprefix(SOURCE_URL)
                elif url.startswith(("http:", "https:")):
                    continue
                else:
                    parent = guide.parent
                with self.subTest(guide=guide.relative_to(ROOT), url=url):
                    path, _, anchor = url.partition("#")
                    self.check_destination(parent / path if path else guide, anchor)

    def test_index_connects_each_lesson_to_its_own_guide(self):
        index = (DOCS / "README.md").read_text(encoding="utf-8")
        rows = re.findall(r"^\| \[.+?\]\(([A-Z_]+\.md(?:#[\w-]+)?)\) \| "
                          r"\[.+?\]\(\.\./examples/README\.md#(\w+)\) \| \[`(\w+)`\]\(\.\./examples/\3\.py\) \|$",
                          index, re.M)
        scripts = [p.stem for p in (ROOT / "examples").glob("[!_]*.py")]
        self.assertCountEqual([lesson for _, _, lesson in rows], scripts)
        for guide, anchor, lesson in rows:
            with self.subTest(lesson=lesson):
                self.assertEqual(anchor, lesson)
                section = lesson_section(lesson)
                self.assertIn(f"](../docs/{guide})", section)
                # A different, valid section in the same guide could pass a link check.
                text = (DOCS / guide.partition("#")[0]).read_text(encoding="utf-8")
                if "#" in guide:
                    slug = guide.partition("#")[2]
                    text, = [part for part in re.split(r"(?m)^## ", text)
                             if part.splitlines()[0].lower().replace(" ", "-") == slug]
                self.assertIn(f"](../examples/{lesson}.py)", text)

    def test_module_help_links_round_trip(self):
        # Check the local path a source reader sees and the URL a wheel
        # user sees in help(). Follow the main guide back to this file.
        for folder in ("src/nominal_sets", "examples", "tools", "benchmarks", "optional"):
            for source in (ROOT / folder).rglob("*.py"):
                with self.subTest(source=source):
                    doc = module_help(source)
                    links = [line.removeprefix(SOURCE_URL) for line in doc.splitlines()
                             if line.startswith(SOURCE_URL)]
                    self.assertTrue(links, "Missing guide URL in module help")
                    for link in links:
                        path, marker, anchor = link.partition("#")
                        target = ROOT / path
                        self.check_destination(target, anchor)
                        relative = Path(os.path.relpath(target, source.parent)).as_posix()
                        self.assertIn(relative + marker + anchor, doc)
                    guide = ROOT / links[0].partition("#")[0]
                    filename = Path(os.path.relpath(source, guide.parent)).as_posix()
                    self.assertTrue(f"]({filename})" in guide.read_text(encoding="utf-8"),
                                    f"{guide} needs a link to {filename}")

    def test_lesson_links_to_its_code_and_sources(self):
        for script in (ROOT / "examples").glob("[!_]*.py"):
            with self.subTest(lesson=script.stem):
                doc = module_help(script)
                self.assertIn(SOURCE_URL + "examples/README.md#" + script.stem, doc.splitlines())
                section = lesson_section(script.stem)
                self.assertIn(f"]({script.name})", section)
                guide = re.search(r"\[Guide\]\(\.\./(docs/[A-Z_]+\.md(?:#[\w-]+)?)\)", section)[1]
                self.assertIn(SOURCE_URL + guide, doc.splitlines())
                text = (ROOT / guide.partition("#")[0]).read_text(encoding="utf-8")
                self.assertIn(f"](../examples/{script.name})", text)
                self.assertIn(f"](../examples/README.md#{script.stem})", text)
                implementation = re.search(r"\]\(\.\./(src/nominal_sets/\w+\.py)\)", section)[1]
                self.assertIn(f"](../{implementation})", text)
                # At least one primary source should follow the reader
                # from the experiment through the script to the guide.
                origins = [line for line in doc.splitlines()
                           if line.startswith("https://") and not line.startswith(SOURCE_URL)]
                self.assertTrue(any(link in section and link in text for link in origins), origins)

    def test_july_book_page_in_each_lesson(self):
        # The PDF starts six pages before printed page 1. Check the link
        # in the lesson itself, since the bibliography lists all six.
        pages = {"shifts": 19, "rotation": 53, "parcels": 9,
                 "checkpoints": 35, "balances": 113, "intervals": 68}
        guide = (ROOT / "docs/SLIGHTLY_INFINITE.md").read_text(encoding="utf-8")
        for name, printed in pages.items():
            with self.subTest(lesson=name):
                url = f"https://www.mimuw.edu.pl/~bojan/papers/notes-July3.pdf#page={printed + 6}"
                doc = module_help(ROOT / "examples" / f"{name}.py")
                self.assertIn("3 July 2025", doc)
                self.assertIn(url, doc.splitlines())
                self.assertIn(f"]({url})", lesson_section(name))
                body = guide.split(f"## {name.title()}\n", 1)[1]
                self.assertIn(f"]({url})", body.split("\n## ", 1)[0])

    def test_primary_references_in_installed_help(self):
        for name, identifier in (("pi_fm", "10.1007/978-94-017-0253-9_10"),
                                 ("eutxo", "10.1017/S0960129521000438")):
            url = "https://doi.org/" + identifier
            self.assertIn(url, import_module("nominal_sets." + name).__doc__)
            self.assertIn(url, (DOCS / (name.upper() + ".md")).read_text(encoding="utf-8"))

    def test_no_source_ranges_share_one_revision(self):
        # The same file can exist on several revisions with unrelated code
        # at the same line numbers. Refuse mixed or unpinned references.
        upstream = "https://github.com/ekmett/no"
        self.assertIn(upstream, import_module("nominal_sets.no_core").__doc__.splitlines())
        notice = (ROOT / "NOTICE").read_text(encoding="utf-8")
        commit = re.search(re.escape(upstream) + r"/tree/([a-f0-9]{40})", notice)[1]
        for name in ("no_core", "no_lf", "no_preservation", "debruijn"):
            self.assertIn(f"{upstream}/blob/{commit}/", import_module("nominal_sets." + name).__doc__)
        prefix = upstream + "/blob/"
        pattern = re.escape(prefix + commit) + r"/([\w./-]+)#L(\d+)-L(\d+)"
        # The web checker requests each file once. Its separate list of
        # line ranges should be exactly the union of the inline citations.
        inventory = ROOT / "docs/EXTERNAL_LINKS.md"
        cited = set()
        paths = [*(guide for guide in GUIDES if guide != inventory),
                 *ROOT.glob("src/nominal_sets/**/*.py"),
                 *ROOT.glob("examples/*.py"), *ROOT.glob("tests/*.py")]
        for path in paths:
            source = path.read_text(encoding="utf-8")
            if prefix in source:
                with self.subTest(path=path):
                    ranges = re.findall(pattern, source)
                    self.assertEqual(len(ranges), source.count(prefix))
                    for filename, start, end in ranges:
                        self.assertTrue(1 <= int(start) <= int(end), (filename, start, end))
                        cited.add((filename, f"L{start}-L{end}"))
        listed = set()
        for row in inventory.read_text(encoding="utf-8").splitlines():
            if prefix in row:
                link = re.search(re.escape(prefix + commit) + r"/([\w./-]+)\)", row)
                self.assertIsNotNone(link, row)
                for span in re.findall(r"L\d+-L\d+", row):
                    listed.add((link[1], span))
        self.assertEqual(listed, cited)
