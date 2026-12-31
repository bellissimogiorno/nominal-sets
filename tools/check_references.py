"""Check the public links from the Nominal Sets reference audit.

Run from the source directory with Python 3.10 or newer.
    python tools/check_references.py                  Show the saved totals offline.
    python tools/check_references.py --retry          Visit the original 48 unresolved links.
    python tools/check_references.py --all            Visit all 100 reviewed links.
    python tools/check_references.py --retry --output link-results

In a handover ZIP, use --output ../../link-results from repository/
to keep both reports outside the extracted handover.

The online modes make public GET requests without signing in. Blocked requests
and restricted redirects produce warnings. Exit 0 means no failed checks,
1 means at least one failure and 2 means a usage, inventory or report error.
Check the warning count even on success. The saved audit is never rewritten.

See ../docs/EXTERNAL_LINKS.md for the sources and GitHub Actions instructions.
https://github.com/bellissimogiorno/nominal-sets/blob/main/docs/EXTERNAL_LINKS.md
"""
import argparse
from collections import Counter
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from hashlib import sha256
from http.client import HTTPException
from ipaddress import ip_address
import json
import os
from pathlib import Path
import re
import socket
import time
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener


INVENTORY = Path(__file__).resolve().parents[1] / "docs/EXTERNAL_LINKS.md"
# Review changes to both the URLs and the outstanding subset before enabling
# automatic requests. Headings, source notes and row order can change freely.
AUDIT_DIGEST = "dbc9a4324f85eee52b5e9028a0e94e5e0e517b9ffd3bd0a666a0888b2e172921"
ACCOUNT = "https://pypi.org/manage/account/"
SUCCESS = {"Responded", "Expected sign-in"}


def entries():
    """Use only the primary link in each row, excluding reading copies in the notes."""
    rows = re.findall(r"^\| \[[^\]]+\]\((https://\S+)\) \| (Opened|Publisher|Unconfirmed) \|",
                      INVENTORY.read_text(encoding="utf-8"), re.M)
    data = "\n".join(sorted(url + " " + label for url, label in rows))
    if sha256(data.encode()).hexdigest() != AUDIT_DIGEST:
        raise ValueError("The reviewed addresses or their labels changed. Compare docs/EXTERNAL_LINKS.md "
                         "with the original audit before making requests.")
    return rows


class RestrictedRedirect(ValueError):
    """A destination the checker deliberately refuses to visit."""


class PublicRedirects(HTTPRedirectHandler):
    """Reject non-public redirects before urllib opens the next connection."""

    max_redirections = 6

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        dest = urlsplit(newurl)
        if not dest.hostname:
            raise ValueError("Missing redirect host")
        if (dest.scheme != "https" or dest.username is not None
                or dest.port not in (None, 443) or "\\" in dest.netloc):
            raise RestrictedRedirect("Unsafe redirect")
        addresses = socket.getaddrinfo(dest.hostname, 443, type=socket.SOCK_STREAM)
        for *_, addr in addresses:
            ip = ip_address(addr[0])
            if not ip.is_global or ip.is_multicast:
                raise RestrictedRedirect("Non-public redirect")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def severity(result, status, detail):
    """Keep evidence separate from the decision to fail a check.

    The saved-report reader uses this same rule. Older reports used one
    description for redirect refusals and malformed destinations.
    """
    if result in SUCCESS:
        return "ok"
    if result == "Review":
        if status in (401, 403, 407, 429, 451):
            return "warning"
        if status is None and detail in ("Restricted redirect", "Invalid or restricted redirect"):
            return "warning"
        if status is not None and 200 <= status < 300 and detail in ("Access challenge", "Sign-in required"):
            return "warning"
    return "error"


@dataclass(frozen=True)
class Result:
    url: str
    result: str
    detail: str
    status: int | None = None
    attempts: int = 1

    @property
    def severity(self):
        return severity(self.result, self.status, self.detail)


def classify(url, reply, attempt):
    """Inspect a small prefix. Do not copy page text or redirect tokens into CI logs."""
    target = urlsplit(reply.geturl())
    status = reply.status
    host = target.hostname or ""
    if target.scheme != "https" or not re.fullmatch(r"[a-z0-9.-]+", host):
        return Result(url, "Review", "Unexpected destination", status, attempt)
    data = reply.read(8192)
    if not (200 <= status < 300 and data.strip()):
        return Result(url, "Review", "No usable response", status, attempt)
    # A challenge and a missing page can both arrive as HTTP 200.
    title = rb"<title[^>]*>\s*"
    if re.search(title + rb"(?:doi not found|page not found|not found\b|"
                 rb"(?:error\s+)?(?:404|410|50[0234])\b)", data, re.I):
        return Result(url, "Review", "Error page", status, attempt)
    if re.search(title + rb"(?:just a moment|access denied|captcha|client challenge|"
                 rb"too many requests|robot check|attention required|"
                 rb"(?:error\s+)?(?:401|403|407|429|451)\b)", data, re.I):
        return Result(url, "Review", "Access challenge", status, attempt)
    if url == ACCOUNT and host == "pypi.org" and target.path.rstrip("/") == "/account/login":
        return Result(url, "Expected sign-in", "PyPI account login", status, attempt)
    if (re.search(r"/(?:login|sign[-_]?in)(?:/|$)", target.path, re.I)
            or re.search(rb"<title[^>]*>\s*(?:sign in|log in)", data, re.I)):
        return Result(url, "Review", "Sign-in required", status, attempt)
    original = urlsplit(url)
    if original.hostname == "github.com" and "/blob/" in original.path:
        # A redirect to a repository home page cannot confirm a source file.
        if host != "github.com" or target.path.rstrip("/") != original.path.rstrip("/"):
            return Result(url, "Review", "Source file destination changed", status, attempt)
    if url.endswith((".pdf", "/pdf")) and b"%PDF-" not in data[:1024]:
        return Result(url, "Review", "Expected a PDF", status, attempt)
    return Result(url, "Responded", host, status, attempt)


def probe(url):
    """Try one GET and allow one delayed retry for transient failures."""
    opener = build_opener(PublicRedirects())
    request = Request(url, headers={"User-Agent": "Nominal-Sets-reference-check/1.0"})
    for attempt in (1, 2):
        try:
            with opener.open(request, timeout=10) as reply:
                return classify(url, reply, attempt)
        except HTTPError as exc:
            exc.close()
            if exc.code in (404, 410):
                return Result(url, "Missing", "Not found or gone", exc.code, attempt)
            delay = (exc.headers or {}).get("Retry-After", "2")
            # Respect longer server backoffs by leaving the URL for a later run.
            if (attempt == 1 and exc.code in (429, 500, 502, 503, 504)
                    and re.fullmatch(r"[0-5]", delay)):
                time.sleep(int(delay))
                continue
            return Result(url, "Review", "Request refused or unavailable", exc.code, attempt)
        except RestrictedRedirect:
            return Result(url, "Review", "Restricted redirect", attempts=attempt)
        except ValueError:
            return Result(url, "Review", "Invalid redirect", attempts=attempt)
        except (OSError, HTTPException) as exc:
            if attempt == 2:
                return Result(url, "Review", type(exc).__name__, attempts=attempt)
            time.sleep(2)


def save(directory, scope, results, counts):
    """Preserve the request order in JSON. Put failures first for human readers."""
    checked = datetime.now(timezone.utc).isoformat(timespec="seconds")
    warnings, failures = counts["warning"], counts["error"]
    summary = [
        f"# External links · {scope}", "",
        f"**{warnings + failures} of {len(results)} need review.** "
        f"Failures: {failures}. Warnings: {warnings}. Successful: {counts['ok']}. Checked {checked}.", "",
        "Warnings mean the checker could not access a page and do not fail the job. "
        "Errors fail it. Missing means HTTP 404 or 410. Review the detail for other errors. "
        "Expected sign-in only confirms the route to PyPI login.", "",
        "| Result | HTTP | Attempts | Address | Detail | Severity |", "|---|---|---|---|---|---|",
    ]
    order = {"error": 0, "warning": 1, "ok": 2}
    for item in sorted(results, key=lambda row: order[row.severity]):
        summary.append(f"| {item.result} | {item.status or '—'} | {item.attempts} | "
                       f"<{item.url}> | {item.detail} | {item.severity} |")
    data = {"scope": scope, "checked_at": checked, "commit": os.environ.get("GITHUB_SHA", ""),
            "total": len(results), "needs_review": warnings + failures,
            "warnings": warnings, "failures": failures,
            "links": [dict(asdict(row), severity=row.severity) for row in results]}
    # Exclusive creation also protects a file added while the requests ran.
    with (directory / "report.md").open("x", encoding="utf-8") as report:
        report.write("\n".join(summary) + "\n")
    with (directory / "results.json").open("x", encoding="utf-8") as output:
        output.write(json.dumps(data, indent=2) + "\n")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--all", action="store_true", help="check all addresses in the saved audit")
    mode.add_argument("--retry", action="store_true", help="check the original Unconfirmed entries")
    parser.add_argument("--output", type=Path, help="save report.md and results.json without overwriting existing files")
    args = parser.parse_args(argv)
    try:
        rows = entries()
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    if not (args.retry or args.all):
        if args.output:
            parser.error("Use --output with --retry or --all.")
        for label, count in Counter(status for _, status in rows).items():
            print(f"{label:12} {count}")
        print("Saved audit. No requests made. Use --retry, --all or --help.")
        return 0

    if args.output:
        try:
            args.output.mkdir(parents=True, exist_ok=True)
            for name in ("report.md", "results.json"):
                path = args.output / name
                if path.exists() or path.is_symlink():
                    parser.error(f"Keeping {path}. Choose a new directory with --output.")
        except OSError as exc:
            parser.error(f"Could not create the report directory. {exc}")
    urls = [url for url, label in rows if args.all or label == "Unconfirmed"]
    results = []
    for i, url in enumerate(urls, 1):
        if i > 1:
            time.sleep(0.5)
        item = probe(url)
        results.append(item)
        print(f"{i}/{len(urls)}  {item.severity.upper()}  {item.result}  {url}  "
              f"{item.status or '-'}  {item.detail}", flush=True)
    counts = Counter(row.severity for row in results)
    if args.output:
        try:
            save(args.output, "all" if args.all else "outstanding", results, counts)
        except OSError as exc:
            parser.error(f"Could not save the reports. {exc}")
        print(f"Saved report.md and results.json in {args.output}")
    warnings, failures = counts["warning"], counts["error"]
    print(f"Checked {len(results)} addresses. Successful: {counts['ok']}. "
          f"Warnings: {warnings}. Failures: {failures}.")
    # Only fixed text and counts go into Actions annotations.
    if os.environ.get("GITHUB_ACTIONS") == "true":
        if warnings:
            print(f"::warning::{warnings} link checks blocked or restricted. See the run summary.")
        if failures:
            print(f"::error::{failures} link checks failed. See the run summary.")
    return int(failures > 0)


if __name__ == "__main__":
    raise SystemExit(main())
