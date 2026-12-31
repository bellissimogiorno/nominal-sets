"""Check release workflows, package contents and file hashes using local fixtures."""

if __name__ == "__main__":
    from pathlib import Path
    from runpy import run_path
    helper = Path(__file__).resolve().with_name("_direct.py")
    if not helper.is_file():
        raise SystemExit(f"No tests ran. Incomplete source tree. Restore {helper}.")
    run = run_path(str(helper))["run"]
    raise SystemExit(run(__file__, __doc__))

import base64
from contextlib import redirect_stdout
import hashlib
import io
import json
import re
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile


TOOLS = Path(__file__).resolve().parents[1] / "tools"
with patch.object(sys, "path", [str(TOOLS), *sys.path]):
    import check_release
    from artifacts import check_generated, check_metadata, project_list, source_files, verified_members


class ReleaseTargets(unittest.TestCase):
    def assert_rejected(self, message, script, *args):
        result = subprocess.run(
            [sys.executable, "-I", "-X", "utf8", TOOLS / script, *args],
            capture_output=True, encoding="utf-8",
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn(message, result.stderr)
        self.assertNotIn("Traceback", result.stderr)

    def test_discovery_without_an_installation_gives_one_actionable_error(self):
        # Strip all site packages and isolate the test package from the checkout.
        with tempfile.TemporaryDirectory() as tmp:
            tests = Path(tmp) / "tests"
            tests.mkdir()
            shutil.copyfile(TOOLS.parent / "tests/__init__.py", tests / "__init__.py")
            for name in ("test_one", "test_two"):
                (tests / f"{name}.py").write_text("import nominal_sets\n", encoding="ascii")
            result = subprocess.run(
                [sys.executable, "-I", "-S", "-m", "unittest", "discover"],
                cwd=tmp, capture_output=True, encoding="utf-8", errors="replace",
            )
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(result.stderr.count("ERROR:"), 1, result.stderr)
        self.assertIn('python -m pip install -e ".[test]"', result.stderr)

    def test_wrong_host_fails_before_installing(self):
        self.assert_rejected("Expected WrongOS, got", "check_release.py", "--expect-os", "WrongOS")

    def test_missing_build_explains_how_to_create_or_select_it(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assert_rejected("python -m build", "check_release.py", "--dist", Path(tmp) / "absent")

    def test_wrong_python_fails_before_installing(self):
        self.assert_rejected("Expected Python 3.0, got", "check_release.py", "--expect-python", "3.0")

    def test_interpreter_path_cannot_bypass_version_check(self):
        self.assert_rejected("Expected Python", "run_suite.py", "0.0.0", "base", sys.executable)

    def test_build_and_consumer_modes_cannot_be_combined(self):
        self.assert_rejected("Choose either", "check_release.py", "--write-sums", "--check-sums")

    def test_public_guides_are_in_the_source_manifest(self):
        root = TOOLS.parent
        manifest = (root / "MANIFEST.in").read_text(encoding="utf-8")
        included = {name for line in manifest.splitlines() if line.startswith("include ")
                    for name in line.split()[1:] if name.endswith(".md")}
        guides = {file.name for file in root.glob("*.md")}
        self.assertEqual(included, guides, "Check the root guides listed in MANIFEST.in")
        self.assertIn("recursive-include docs *.md", manifest.splitlines())
        documents = {p.relative_to(root).as_posix() for p in (root / "docs").rglob("*.md")}
        self.assertIn("docs/README.md", documents)
        self.assertEqual(documents, {p for p in source_files() if p.startswith("docs/")})
        self.assertFalse(guides.intersection({Path(p).name for p in documents}) - {"README.md"})

    def test_sql_lesson_and_checker_travel_with_the_source(self):
        required = {"docs/ALIASES.md", "examples/aliases.py", "tests/test_aliases.py",
                    "optional/__init__.py"}
        required.update("optional/bindingcheck/" + name for name in (
            "__init__.py", "core.py", "sql.py", "SQL-LIMITS.md"))
        self.assertFalse(required - source_files())
        for path in required:
            with self.subTest(path=path):
                self.assertTrue((TOOLS.parent / path).is_file())

    def test_loop_and_its_optional_extension_travel_with_the_source(self):
        sources = source_files()
        extension = "optional/onnx_loop/"
        required = {"docs/LOOP.md", "examples/loop.py", "tests/test_loop.py", "optional/__init__.py"}
        required.update(extension + name for name in (
            "README.md", "loop_check.py", "nominal_onnx.py", "with_onnx.py", "test_onnx_loop.py"))
        self.assertFalse(required - sources)
        for path in required:
            with self.subTest(path=path):
                self.assertTrue((TOOLS.parent / path).is_file())

    def test_workflow_uses_the_same_attempt_for_all_targets(self):
        # Both workflows ship with the source. Only the build workflow can
        # supply the distribution pair that the release checks validate.
        sources = source_files()
        for name in (".github/workflows/tests.yml", ".github/workflows/references.yml",
                     "docs/EXTERNAL_LINKS.md", "tools/check_references.py", "tests/test_references.py"):
            with self.subTest(name=name):
                self.assertIn(name, sources)
                self.assertTrue((TOOLS.parent / name).is_file())
        workflow = TOOLS.parent / ".github/workflows/tests.yml"
        lines = [line.strip() for line in workflow.read_text("utf-8").splitlines()]
        self.assertEqual(lines.count("name: distributions-${{ github.run_attempt }}"), 2)
        self.assertIn("name: build", lines)
        self.assertIn("name: test (${{ matrix.os }}, ${{ matrix.python }})", lines)
        oses, = [line[5:-1].split(", ") for line in lines if line.startswith("os: [")]
        versions, = [json.loads(line.removeprefix("python: ")) for line in lines if line.startswith("python: [")]
        self.assertCountEqual(oses, ["ubuntu-latest", "windows-latest", "macos-latest"])
        self.assertCountEqual(versions, check_release.VERSIONS)
        self.assertIn("run: python tools/check_release.py --write-sums", lines)
        self.assertIn("digest-mismatch: error", lines)
        for step in ("Build both distributions", "Check both distributions with Twine",
                     "Verify and record distribution hashes", "Upload the verified build",
                     "Download the verified build", "Check the wheel and source on the requested runtime"):
            self.assertEqual(lines.count("- name: " + step), 1)
        self.assertIn("python tools/check_release.py --check-sums --skip-twine", lines)
        self.assertTrue(any("twine check --strict" in line for line in lines))

    def test_workflows_use_pinned_read_only_actions(self):
        revisions = {}
        for name in ("tests.yml", "references.yml"):
            workflow = (TOOLS.parent / ".github/workflows" / name).read_text("utf-8")
            self.assertIn("contents: read", workflow)
            for forbidden in ("pull_request_target", "secrets.", "continue-on-error", ": write"):
                self.assertNotIn(forbidden, workflow)
            actions = re.findall(r"uses: (\S+)", workflow)
            self.assertTrue(actions)
            self.assertEqual(workflow.count("persist-credentials: false"), workflow.count("actions/checkout@"))
            for action in actions:
                self.assertRegex(action, r"^actions/[a-z-]+@[a-f0-9]{40}$")
                tool, revision = action.split("@")
                self.assertEqual(revisions.setdefault(tool, revision), revision)


class DistributionChecks(unittest.TestCase):
    def test_record_must_cover_each_payload_once(self):
        data = b"example"
        digest = base64.urlsafe_b64encode(hashlib.sha256(data).digest()).rstrip(b"=")
        entry = b"example.py,sha256=" + digest + b",7\n"
        record = b"RECORD,,\n"

        def read(rows):
            with ZipFile(io.BytesIO(), "w") as wheel:
                wheel.writestr("RECORD", rows)
                wheel.writestr("example.py", data)
                return list(verified_members(wheel, "RECORD"))

        self.assertEqual(read(record + entry), [("example.py", data)])
        for rows in (entry, record, entry + record + entry, record + b"bad,row\n",
                     record + entry.replace(digest, b"wrong"), record + entry.replace(b",7", b",1"),
                     b"RECORD,,0\n" + entry):
            with self.subTest(rows=rows), self.assertRaises(SystemExit):
                read(rows)

    def test_multipart_description_is_rejected_cleanly(self):
        metadata = b"Content-Type: multipart/mixed; boundary=x\n\n--x\n\npart\n--x--\n"
        with self.assertRaisesRegex(SystemExit, "Malformed distribution metadata"):
            check_metadata(metadata, "1")

    def test_generated_settings_cannot_introduce_build_or_dependency_changes(self):
        for filename, data in (("setup.cfg", b"[options]\npackages = other"),
                               ("src/nominal_sets.egg-info/requires.txt", b"extra"),
                               ("src/nominal_sets.egg-info/dependency_links.txt", b"other"),
                               ("src/nominal_sets.egg-info/SOURCES.txt", b"VERSION\nunknown.txt"),
                               ("src/nominal_sets.egg-info/PKG-INFO", b"Different author")):
            with self.subTest(filename=filename), self.assertRaises(SystemExit):
                check_generated({"PKG-INFO": b"Original", filename: data}, {"VERSION"})

    def test_metadata_must_match_release_even_if_both_archives_agree(self):
        classifiers = "\n".join("Classifier: " + value for value in project_list("classifiers"))
        source = f"""Metadata-Version: 2.4
Keywords: {",".join(project_list("keywords"))}
{classifiers}
Name: nominal-sets
Summary: Fresh names, alpha-equivalence and capture-avoiding substitution for Python data
Project-URL: Repository, https://github.com/bellissimogiorno/nominal-sets
Project-URL: Documentation, https://github.com/bellissimogiorno/nominal-sets/blob/main/README.md
Project-URL: Issues, https://github.com/bellissimogiorno/nominal-sets/issues
Project-URL: Changelog, https://github.com/bellissimogiorno/nominal-sets/blob/main/CHANGELOG.md
Version: 1
Requires-Python: >=3.10
Author: Murdoch J. Gabbay
License-Expression: BSD-3-Clause
License-File: LICENSE
License-File: NOTICE
Provides-Extra: test
Requires-Dist: hypothesis<7,>=6.100; extra == "test"
Description-Content-Type: text/markdown

""" + (TOOLS.parent / "PYPI.md").read_text("utf-8")
        check_metadata(source.encode(), "1")
        for before, after, expected in (
            ("Metadata-Version: 2.4", "Metadata-Version: 0.0", "Metadata-Version"),
            ("Metadata-Version: 2.4\n", "", "Metadata-Version"),
            ("Metadata-Version:", "Metadata-Version: 2.4\nMetadata-Version:", "Metadata-Version"),
            ("Metadata-Version: 2.4", "Metadata-Version: 2.99", "Metadata-Version"),
            ("Keywords:", "Keywords: wrong,", "Keywords"),
            ("Classifier:", "Classifier: Development Status :: 7 - Inactive\nClassifier:", "Classifier"),
            ("Typing :: Typed", "Programming Language :: Python :: 3.8", "Classifier"),
            ("Author:", "Maintainer: Incorrect\nAuthor:", "Unexpected distribution"),
            ("Author:", "Home-page: https://example.org/\nAuthor:", "Unexpected distribution"),
            ("Author:", "Requires-External: anything\nAuthor:", "Unexpected distribution"),
            ("Author:", "License: Unrelated\nAuthor:", "Unexpected distribution"),
            ("Author:", "Dynamic: Name\nAuthor:", "Unexpected Dynamic"),
            ("Summary: Fresh", "Summary: Unrelated", "Summary"),
            ("Summary:", "Summary: Duplicate\nSummary:", "Summary"),
            ("Summary:", "Earlier-Summary:", "Summary"),
            ("Gabbay", "Unknown", "Author"),
            ("Provides-Extra:", "Requires-Dist: other\nProvides-Extra:", "Hypothesis"),
            ('; extra == "test"', "", "Hypothesis"),
            ("Name:", "Project-URL: Home, example\nName:", "project links"),
        ):
            with self.subTest(field=expected), self.assertRaisesRegex(SystemExit, expected):
                check_metadata(source.replace(before, after, 1).encode(), "1")


class BuildChecksums(unittest.TestCase):
    """Use tiny stand-ins for the already validated pair. No installer runs."""

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.dist = Path(temp.name)
        self.wheel = self.dist / "nominal_sets-1-py3-none-any.whl"
        self.source = self.dist / "nominal_sets-1.tar.gz"
        self.wheel.write_bytes(b"wheel")
        self.source.write_bytes(b"source")
        self.record = self.dist / "SHA256SUMS"

    def invoke(self, *args):
        pair = self.wheel, self.source, "1"
        with patch.object(check_release, "check_files", return_value=pair), redirect_stdout(io.StringIO()):
            check_release.main(["--dist", str(self.dist), *args])

    def test_missing_tools_explain_installation_and_offline_options(self):
        with patch.object(check_release, "find_spec", return_value=None), \
                self.assertRaises(SystemExit) as failure:
            self.invoke()
        for message in ("packaging", "uv", "twine", "python -m pip install", "--offline"):
            self.assertIn(message, str(failure.exception))

    def test_canonical_bytes_and_no_overwrite(self):
        self.invoke("--write-sums")
        expected = (hashlib.sha256(b"wheel").hexdigest() + "  " + self.wheel.name + "\n"
                    + hashlib.sha256(b"source").hexdigest() + "  " + self.source.name + "\n")
        self.assertEqual(self.record.read_bytes(), expected.encode("ascii"))
        self.invoke("--files-only", "--check-sums")
        with self.assertRaises(SystemExit):
            self.invoke("--write-sums")

    def test_incomplete_or_changed_manifest_stops_before_installing(self):
        self.invoke("--write-sums")
        data = self.record.read_bytes()
        self.record.unlink()
        with patch.object(check_release, "full_suite") as install:
            with self.assertRaises(SystemExit):
                self.invoke("--check-sums")
            for changed in (data[::-1], data.replace(b"\n", b"\r\n"), data + data, data[:-1]):
                self.record.write_bytes(changed)
                with self.assertRaisesRegex(SystemExit, "SHA256SUMS"):
                    self.invoke("--check-sums")
            install.assert_not_called()

    def test_the_ci_directory_must_have_exactly_three_files(self):
        self.invoke("--write-sums")
        for name in ("Linux.txt", ".DS_Store", "other.whl"):
            extra = self.dist / name
            extra.touch()
            with self.assertRaises(SystemExit):
                self.invoke("--check-sums", "--files-only")
            extra.unlink()

    def test_local_build_is_rechecked_even_without_a_manifest(self):
        with patch.object(check_release, "full_suite", side_effect=lambda *_: self.source.write_bytes(b"changed")):
            with self.assertRaisesRegex(SystemExit, "changed during testing"):
                self.invoke()

    def test_manifest_is_rechecked_after_testing(self):
        self.invoke("--write-sums")
        with patch.object(check_release, "full_suite", side_effect=lambda *_: self.record.unlink()):
            with self.assertRaisesRegex(SystemExit, "SHA256SUMS"):
                self.invoke("--check-sums")

    def test_replacing_both_distribution_and_manifest_is_detected(self):
        self.invoke("--write-sums")

        def replace_pair(*_):
            self.source.write_bytes(b"changed")
            self.record.write_bytes(check_release.checksums(self.wheel, self.source))

        with patch.object(check_release, "full_suite", side_effect=replace_pair):
            with self.assertRaisesRegex(SystemExit, "changed during testing"):
                self.invoke("--check-sums")
