"""Test the external link checker with simulated web responses."""

if __name__ == "__main__":
    from pathlib import Path
    from runpy import run_path
    helper = Path(__file__).resolve().with_name("_direct.py")
    if not helper.is_file():
        raise SystemExit(f"No tests ran. Incomplete source tree. Restore {helper}.")
    run = run_path(str(helper))["run"]
    raise SystemExit(run(__file__, __doc__))

from contextlib import redirect_stderr, redirect_stdout
import io
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import MagicMock, patch
from urllib.error import HTTPError
from urllib.request import Request

ROOT = Path(__file__).resolve().parents[1]
with patch.object(sys, "path", [str(ROOT / "tools"), *sys.path]):
    import check_references as refs

URL = "https://example.org/paper"


class ReferenceChecks(unittest.TestCase):
    def test_original_inventory_and_offline_default(self):
        rows = refs.entries()
        self.assertEqual(len(rows), len(set(url for url, _ in rows)))
        self.assertEqual(len(rows), 100)
        pending = [url for url, status in rows if status == "Unconfirmed"]
        self.assertEqual(len(pending), 48)
        for source, expected in (("github.com/bellissimogiorno/", 23),
                                 ("github.com/ekmett/", 15), ("doi.org/", 9),
                                 ("~bojan/papers/notes-July3.pdf", 1)):
            self.assertEqual(sum(source in url for url in pending), expected)
        with patch.object(refs, "probe") as probe, redirect_stdout(io.StringIO()) as out:
            self.assertEqual(refs.main([]), 0)
            self.assertIn("No requests made", out.getvalue())
            probe.assert_not_called()

    def test_changed_destinations_and_selections_fail_before_any_request(self):
        body = refs.INVENTORY.read_text(encoding="utf-8")
        url = next(url for url, label in refs.entries() if label == "Unconfirmed")
        with tempfile.TemporaryDirectory() as tmp, patch.object(refs, "probe") as probe:
            path = Path(tmp) / "links.md"
            for target, label in ((URL, "Unconfirmed"), (url, "Opened")):
                path.write_text(body.replace(f"({url}) | Unconfirmed", f"({target}) | {label}"),
                                encoding="utf-8")
                with patch.object(refs, "INVENTORY", path), redirect_stderr(io.StringIO()), \
                        self.assertRaises(SystemExit) as error:
                    refs.main(["--retry"])
                self.assertEqual(error.exception.code, 2)
            probe.assert_not_called()

    def test_prior_reports_survive_a_retry_without_a_request(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(refs, "probe") as probe:
            file = Path(tmp) / "results.json"
            file.write_bytes(b"original")
            with self.assertRaises(SystemExit) as failure, redirect_stderr(io.StringIO()) as output:
                refs.main(["--all", "--output", tmp])
            self.assertEqual(failure.exception.code, 2)
            self.assertIn("Choose a new directory", output.getvalue())
            probe.assert_not_called()
            self.assertEqual(file.read_bytes(), b"original")
            self.assertFalse((Path(tmp) / "report.md").exists())

    def test_both_scopes_preserve_reports_on_success_and_failure(self):
        rows = refs.entries()
        for mode, scope, problems in (("--retry", "outstanding", 1), ("--all", "all", 0)):
            expected = [url for url, label in rows if mode == "--all" or label == "Unconfirmed"]
            results = [refs.Result(url, "Responded", "OK", 200) for url in expected]
            if problems:
                results[-1] = refs.Result(expected[-1], "Missing", "Gone", 410)
            with tempfile.TemporaryDirectory() as tmp, patch.object(refs.time, "sleep"), \
                    patch.dict(os.environ, GITHUB_SHA="abc"), redirect_stdout(io.StringIO()), \
                    patch.object(refs, "probe", side_effect=results) as probe:
                output = Path(tmp) / "saved results"
                self.assertEqual(refs.main([mode, "--output", str(output)]), problems)
                self.assertEqual([call.args[0] for call in probe.call_args_list], expected)
                data = json.loads((output / "results.json").read_text(encoding="utf-8"))
                self.assertEqual((data["scope"], data["commit"]), (scope, "abc"))
                self.assertEqual((data["total"], data["needs_review"]), (len(expected), problems))
                self.assertEqual((data["warnings"], data["failures"]), (0, problems))
                self.assertEqual([row["url"] for row in data["links"]], expected)
                report = (output / "report.md").read_text(encoding="utf-8")
                for url in expected:
                    self.assertIn(f"<{url}>", report)
                if problems:
                    self.assertLess(report.index("| Missing |"), report.index("| Responded |"))

    def test_blocked_dois_warn_even_in_actions_but_a_missing_address_still_fails(self):
        # Reproduce the first 48-address run without contacting any publisher.
        refused = {"10.1145/1970398.1970403", "10.1145/2700819", "10.1145/3009837.3009876"}
        restricted = {"10.1007/978-94-017-0253-9_10", "10.1109/LICS.2004.1319609"}

        def respond(request, timeout):
            url = request.full_url
            doi = url.removeprefix("https://doi.org/")
            if doi in refused:
                raise HTTPError(url, 403, "Forbidden", {}, None)
            if doi in restricted:
                return refs.PublicRedirects().redirect_request(
                    request, None, 302, "", {}, "http://example.org/?secret=untrusted")
            if missing and url.endswith(".pdf"):
                raise HTTPError(url, missing, "Missing", {}, None)
            reply = io.BytesIO(b"%PDF-1.7" if url.endswith(".pdf") else b"OK")
            reply.status = 200
            reply.geturl = lambda: url
            return reply

        for missing in (None, 404, 410):
            with (
                self.subTest(missing=missing),
                tempfile.TemporaryDirectory() as tmp,
                patch.object(refs, "build_opener") as opener,
                patch.object(refs.socket, "getaddrinfo", side_effect=AssertionError("Unexpected lookup")),
                patch.object(refs.time, "sleep"),
                patch.dict(os.environ, GITHUB_ACTIONS="true"),
                redirect_stdout(io.StringIO()) as log,
            ):
                opener.return_value.open.side_effect = respond
                failures = int(missing is not None)
                self.assertEqual(refs.main(["--retry", "--output", tmp]), failures)
                report = (Path(tmp) / "report.md").read_text(encoding="utf-8")
                payload = (Path(tmp) / "results.json").read_text(encoding="utf-8")
                self.assertIn("::warning::", log.getvalue())
                self.assertIn("warning", report.lower())
                self.assertNotIn("secret=untrusted", report + payload + log.getvalue())
                data = json.loads(payload)
                self.assertEqual((data["total"], data["needs_review"]), (48, 5 + failures))
                self.assertEqual((data["warnings"], data["failures"]), (5, failures))
                warnings = {r["url"] for r in data["links"] if r["severity"] == "warning"}
                self.assertEqual(warnings, {"https://doi.org/" + doi for doi in refused | restricted})
                levels = [row["severity"] for row in data["links"]]
                self.assertEqual((levels.count("error"), levels.count("ok")), (failures, 43 - failures))

    def test_only_access_restrictions_warn_on_an_http_200_page(self):
        challenges = ("Just a moment", "Client challenge", "Access denied", "Sign in", "403 Forbidden")
        errors = ("404 Not Found", "Page not found", "DOI Not Found", "Error 503")
        for title in challenges + errors:
            with self.subTest(title=title):
                reply = MagicMock(status=200)
                reply.geturl.return_value = URL
                reply.read.return_value = f"<title>{title}</title>".encode()
                row = refs.classify(URL, reply, 1)
                expected = "warning" if title in challenges else "error"
                self.assertEqual(refs.severity(row.result, row.status, row.detail), expected)

    def test_unusable_responses_are_not_blanket_warnings(self):
        for status in (401, 403, 407, 429, 451):
            self.assertEqual(refs.severity("Review", status, "Request refused or unavailable"), "warning")
        with patch.object(refs, "build_opener") as opener:
            opener.return_value.open.side_effect = ValueError("malformed address")
            invalid = refs.probe(URL)
            self.assertEqual(refs.severity(invalid.result, invalid.status, invalid.detail), "error")
        for status, detail in ((500, "Request refused or unavailable"), (None, "TimeoutError"),
                               (200, "Source file destination changed"), (200, "Expected a PDF"),
                               (200, "No usable response")):
            self.assertEqual(refs.severity("Review", status, detail), "error")

    def test_challenges_and_login_pages_are_not_papers(self):
        login = "https://pypi.org/account/login/?next=private"
        for source, target, body, result in (
            (URL, URL, b"", "Review"), (URL, URL, b"<title>Just a moment...</title>", "Review"),
            (URL, URL, b"<title>Client Challenge</title>", "Review"),
            (URL, URL, b"<title>404 Not Found</title>", "Review"),
            (URL, URL, b"<TITLE lang='en'>Error 503</TITLE>", "Review"),
            (URL, URL, b"<title>4040 examples</title>", "Responded"),
            (refs.ACCOUNT, login, b"<title>Client Challenge</title>", "Review"),
            ("https://github.com/example/project/blob/main/code", "https://github.com/example/project",
             b"<title>Repository</title>", "Review"),
            (URL, login, b"text", "Review"), (refs.ACCOUNT, login, b"text", "Expected sign-in"),
            (URL + ".pdf", URL, b"<html>", "Review"), (URL + ".pdf", URL, b"%PDF-1.5", "Responded"),
        ):
            reply = MagicMock(status=200)
            reply.geturl.return_value = target
            reply.read.return_value = body
            row = refs.classify(source, reply, 1)
            self.assertEqual(row.result, result)
            self.assertNotIn("private", str(row))
            reply.read.assert_called_once_with(8192)

    def test_permanent_errors_and_long_retry_after_stop_immediately(self):
        for code, result in ((404, "Missing"), (410, "Missing"), (403, "Review"), (429, "Review")):
            error = HTTPError(URL, code, "Error", {"Retry-After": "60"}, None)
            with patch.object(refs, "build_opener") as factory, patch.object(refs.time, "sleep") as wait:
                factory.return_value.open.side_effect = error
                row = refs.probe(URL)
                self.assertEqual((row.status, row.result, row.attempts), (code, result, 1))
                wait.assert_not_called()

    def test_one_retry_for_temporary_errors(self):
        response = MagicMock()
        reply = response.__enter__.return_value
        reply.geturl.return_value = URL
        reply.status = 200
        reply.read.return_value = b"OK"
        for failures, result in (([HTTPError(URL, 503, "Busy", {}, None), response], "Responded"),
                                 ([TimeoutError(), TimeoutError()], "Review")):
            with patch.object(refs, "build_opener") as factory, patch.object(refs.time, "sleep") as wait:
                factory.return_value.open.side_effect = failures
                row = refs.probe(URL)
                self.assertEqual((row.result, row.attempts), (result, 2))
                wait.assert_called_once_with(2)

    def test_unsafe_redirects_are_rejected_before_following(self):
        with patch.object(refs.socket, "getaddrinfo", return_value=[(0, 0, 0, "", ("127.0.0.1", 443))]):
            for target in ("http://example.org", "https://example.org:8080", "https://localhost/"):
                with self.assertRaises(ValueError):
                    refs.PublicRedirects().redirect_request(Request(URL), None, 302, "", {}, target)

    def test_workflow_is_read_only_and_preserves_failed_run_reports(self):
        workflow = (ROOT / ".github/workflows/references.yml").read_text(encoding="utf-8")
        for expected in ("contents: read", "branches: [main]", "workflow_dispatch:",
                         "options: [outstanding, all]", "persist-credentials: false",
                         "outstanding) mode=--retry", "all) mode=--all", "tools/check_references.py",
                         "GITHUB_STEP_SUMMARY", "report.md", "results.json", "github.run_attempt"):
            self.assertIn(expected, workflow)
        self.assertIn('$RUNNER_TEMP/reference-report', workflow)
        self.assertEqual(workflow.count("if: always()"), 2)
        for forbidden in ("pull_request", "secrets.", "continue-on-error", ": write"):
            self.assertNotIn(forbidden, workflow)
