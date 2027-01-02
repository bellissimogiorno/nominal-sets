"""Offline checks for this project's pure-Python wheel and source archive.

Run python tools/check_release.py --files-only to check dist/ offline.
Read only expected members. No archive member is extracted or executed here.

See ../CONTRIBUTING.md#build-and-check-the-distributions
https://github.com/bellissimogiorno/nominal-sets/blob/main/CONTRIBUTING.md#build-and-check-the-distributions
"""
import ast
import base64
import csv
import hashlib
import io
from email import policy
from email.parser import BytesParser
from pathlib import Path
import re
import stat
import tarfile
import zipfile

ROOT = Path(__file__).resolve().parents[1]
# This project ships text and type markers, with no bundled data or binaries.
# Bound reads before decompression, including metadata with no checkout copy.
MAX_FILE = 4 * 1024 * 1024
MAX_ARCHIVE = 16 * 1024 * 1024
SUMMARY = "Fresh names, alpha-equivalence and capture-avoiding substitution for Python data"
TEST_EXTRA = {"hypothesis<7,>=6.100", "hypothesis>=6.100,<7"}


def require(condition, message):
    if not condition:
        raise SystemExit(message)


def checksums(wheel, source):
    """Canonical SHA256SUMS bytes, wheel first and LF even on Windows."""
    return "".join(
        f"{hashlib.sha256(path.read_bytes()).hexdigest()}  {path.name}\n"
        for path in (wheel, source)
    ).encode("ascii")


def check_sums(wheel, source, *, write=False):
    """The build seals a fresh pair. Consumers require exactly the same three files."""
    record = wheel.parent / "SHA256SUMS"
    expected = {wheel.name, source.name}
    if not write:
        expected.add(record.name)
    entries = list(wheel.parent.iterdir())
    require({p.name for p in entries} == expected and
            all(p.is_file() and not p.is_symlink() for p in entries),
            f"Expected only these regular files: {', '.join(sorted(expected))}")
    data = checksums(wheel, source)
    if write:
        with record.open("xb") as output:
            output.write(data)
    else:
        require(record.read_bytes() == data, "SHA256SUMS does not match both distributions")
    return data


def source_files():
    files = {"VERSION", "LICENSE", "NOTICE", "pyproject.toml", "MANIFEST.in",
             ".github/workflows/tests.yml", ".github/workflows/references.yml",
             "src/nominal_sets/py.typed", "examples/README.md"}
    for pattern in ("*.md", "docs/**/*.md", "src/nominal_sets/**/*.py", "examples/*.py",
                    "optional/**/*.py", "optional/**/*.md",
                    "tests/**/*.py", "tools/*.py", "benchmarks/*.py"):
        files.update(p.relative_to(ROOT).as_posix() for p in ROOT.glob(pattern))
    return files


def check_source(archive, stem, files):
    expected = {f"{stem}/{name}": name for name in files}
    generated = {f"{stem}/PKG-INFO", f"{stem}/setup.cfg"}
    for name in ("PKG-INFO", "SOURCES.txt", "dependency_links.txt", "requires.txt", "top_level.txt"):
        generated.add(f"{stem}/src/nominal_sets.egg-info/{name}")
    directories = {parent.as_posix() for name in expected.keys() | generated
                   for parent in Path(name).parents if parent != Path(".")}
    seen = set()
    metadata = {}
    for member in archive:
        key = member.name
        require(key not in seen, f"Duplicate source member: {key}")
        seen.add(key)
        if member.isdir():
            require(key in directories, f"Unexpected directory: {key}")
            continue
        require(member.isfile() and (key in expected or key in generated),
                f"Unexpected source member: {key}")
        require(0 <= member.size <= MAX_FILE and not member.issparse(), f"Unexpected source size or layout: {key}")
        if key in expected:
            original = ROOT / expected[key]
            require(not original.is_symlink() and archive.extractfile(member).read() == original.read_bytes(),
                    f"Source differs from checkout: {key}")
        else:
            metadata[key.removeprefix(stem + "/")] = archive.extractfile(member).read()
    missing = (expected.keys() | {f"{stem}/PKG-INFO"}) - seen
    require(not missing, f"Source archive missing: {sorted(missing)}")
    check_generated(metadata, files)
    return metadata["PKG-INFO"]


def check_generated(metadata, files):
    """Setuptools generates these files. In particular, setup.cfg can alter a rebuild."""
    if "setup.cfg" in metadata:
        lines = [line.strip() for line in metadata["setup.cfg"].splitlines() if line.strip()]
        require(lines == [b"[egg_info]", b"tag_build =", b"tag_date = 0"],
                "Unexpected build settings in generated setup.cfg")
    prefix = "src/nominal_sets.egg-info/"
    for path, data in metadata.items():
        if not path.startswith(prefix):
            continue
        name = path.removeprefix(prefix)
        lines = data.decode("utf-8").strip().splitlines()
        if name == "PKG-INFO":
            require(data.splitlines() == metadata[name].splitlines(), "Conflicting source metadata")
        elif name == "SOURCES.txt":
            listed = {p.replace("\\", "/") for p in lines}
            require(files <= listed <= files | metadata.keys() and len(listed) == len(lines),
                    "Unexpected source list in SOURCES.txt")
        elif name == "requires.txt":
            require(len(lines) == 2 and lines[0] == "[test]" and lines[1] in TEST_EXTRA,
                    "Unexpected source dependencies")
        elif name == "dependency_links.txt":
            require(not lines, "Unexpected dependency links")
        elif name == "top_level.txt":
            require(lines == ["nominal_sets"], "Unexpected top-level import")


def verified_members(wheel, record):
    """Yield each file's checked bytes once. RECORD cannot include its own hash."""
    rows = csv.reader(io.StringIO(wheel.read(record).decode("utf-8")), strict=True)
    expected = set(wheel.namelist())
    for row in rows:
        require(len(row) == 3, f"Expected three fields on RECORD line {rows.line_num}")
        name, digest, size = row
        require(name in expected, f"Unknown or repeated RECORD entry: {name}")
        expected.remove(name)
        if name == record:
            require(not digest and not size, "RECORD must leave its own size and digest blank")
            continue
        data = wheel.read(name)
        encoded = base64.urlsafe_b64encode(hashlib.sha256(data).digest()).rstrip(b"=").decode("ascii")
        require(digest == "sha256=" + encoded and size == str(len(data)), f"Bad RECORD entry: {name}")
        yield name, data
    require(not expected, f"Files absent from RECORD: {sorted(expected)}")


def check_wheel(wheel, stem, files, metadata):
    info = stem + ".dist-info/"
    expected = {p.removeprefix("src/"): p for p in files if p.startswith("src/")}
    for name in ("LICENSE", "NOTICE"):
        expected[info + "licenses/" + name] = name
    required = expected.keys() | {info + name for name in ("RECORD", "WHEEL", "METADATA")}
    present = set(wheel.namelist())
    require(len(present) == len(wheel.infolist()), "Duplicate wheel member")
    require(required <= present <= required | {info + "top_level.txt"},
            "Missing or unexpected wheel files")
    for member in wheel.infolist():
        kind = stat.S_IFMT(member.external_attr >> 16)
        require(kind in (0, stat.S_IFREG) and member.orig_filename == member.filename
                and not member.flag_bits & 1 and member.file_size <= MAX_FILE,
                f"Unexpected wheel entry: {member.filename}")
    # Compare the very bytes we hashed. Keep only the small metadata files.
    generated = {}
    for name, data in verified_members(wheel, info + "RECORD"):
        if name in expected:
            require(data == (ROOT / expected[name]).read_bytes(), f"Stale wheel file: {name}")
        else:
            generated[name.removeprefix(info)] = data
    headers = BytesParser(policy=policy.default).parsebytes(generated["WHEEL"])
    require(headers.get_all("Tag") == ["py3-none-any"] and headers.get_all("Root-Is-Purelib") == ["true"]
            and headers.get_all("Wheel-Version") == ["1.0"],
            "Expected a pure-Python py3-none-any wheel")
    if "top_level.txt" in generated:
        require(generated["top_level.txt"].strip() == b"nominal_sets", "Unexpected wheel import")
    require(generated["METADATA"].splitlines() == metadata.splitlines(),
            "Metadata differs between the source and wheel")


def check_files(dist):
    """Verify both artifacts against VERSION and all distributed project files."""
    version = (ROOT / "VERSION").read_text("ascii").strip()
    require(re.fullmatch(r"[0-9][a-zA-Z0-9.+]*", version), "Check VERSION")
    stem = f"nominal_sets-{version}"
    source, wheel = dist / (stem + ".tar.gz"), dist / (stem + "-py3-none-any.whl")
    # Permit regular desktop metadata and the checksum file. A directory
    # or symlink with the same name is still unexpected.
    allowed = {".gitignore", ".DS_Store", "Thumbs.db", "desktop.ini", "SHA256SUMS"}
    entries = {p.name for p in dist.iterdir()
               if not (p.name in allowed and p.is_file() and not p.is_symlink())}
    require(entries == {source.name, wheel.name}, f"Expected only the two distributions for {version} in {dist}")
    require(all(p.is_file() and not p.is_symlink() for p in (source, wheel)), "Missing file or linked artifact")
    require(all(0 < p.stat().st_size <= MAX_ARCHIVE for p in (wheel, source)),
            "Empty or unusually large distribution")
    files = source_files()
    with tarfile.open(source, "r:gz") as archive, zipfile.ZipFile(wheel) as z:
        metadata = check_source(archive, stem, files)
        check_wheel(z, stem, files, metadata)
    check_metadata(metadata, version)
    print(f"Checked {len(files)} source files, package contents and wheel hashes.", flush=True)
    return wheel, source, version


def project_list(field):
    """Read the project's two plain lists of strings, including on Python 3.10.

    Both values in pyproject.toml use simple quoted strings. Decline
    other layouts rather than trying to implement a general TOML parser.
    """
    project = (ROOT / "pyproject.toml").read_text("utf-8").partition("\n[project]\n")[2]
    project = project.partition("\n[")[0]
    match = re.search(rf"^{field} *= *(\[[^\]]*\]) *$", project, re.MULTILINE)
    require(match is not None, f"Check {field} in pyproject.toml")
    try:
        values = ast.literal_eval(match[1])
    except (ValueError, SyntaxError):
        raise SystemExit(f"Check {field} in pyproject.toml") from None
    require(type(values) is list and values and all(type(item) is str for item in values),
            f"Expected a list of strings for {field}")
    return values


def check_metadata(metadata, version):
    """Check publication details even when both archives agree with one another."""
    msg = BytesParser(policy=policy.default).parsebytes(metadata)
    require(not msg.defects and not msg.is_multipart(), "Malformed distribution metadata")
    # The two distributions can agree on the same stale headline or
    # unreadable metadata version. This release uses the 2.4 licence fields.
    versions = msg.get_all("Metadata-Version", [])
    require(len(versions) == 1 and versions[0] in ("2.4", "2.5", "2.6"),
            "Check Metadata-Version in the distribution metadata")
    for key, value in (("Name", "nominal-sets"), ("Summary", SUMMARY),
                       ("Author", "Murdoch J. Gabbay"), ("Version", version), ("Requires-Python", ">=3.10"),
                       ("License-Expression", "BSD-3-Clause"), ("Provides-Extra", "test"),
                       ("Description-Content-Type", "text/markdown")):
        require(msg.get_all(key) == [value], f"Check {key} in the distribution metadata")
    # Check the installation requirements even for --files-only, without
    # requiring the packaging library for an offline check.
    dependencies = msg.get_all("Requires-Dist", [])
    allowed = {spec + '; extra == "test"' for spec in TEST_EXTRA}
    require(len(dependencies) == 1 and dependencies[0] in allowed,
            "Expected Hypothesis only as a test extra")
    repo = "https://github.com/bellissimogiorno/nominal-sets"
    links = [f"Repository, {repo}", f"Issues, {repo}/issues",
             f"Documentation, {repo}/blob/main/README.md", f"Changelog, {repo}/blob/main/CHANGELOG.md"]
    require(sorted(msg.get_all("Project-URL", [])) == sorted(links), "Unexpected project links")
    require(sorted(msg.get_all("License-File", [])) == ["LICENSE", "NOTICE"], "Check licence files")
    # Two archives produced by one build can agree on an incorrect
    # description of who maintains the package, or which Python it needs.
    keywords = msg.get_all("Keywords", [])
    require(len(keywords) == 1 and [word.strip() for word in keywords[0].split(",")] == project_list("keywords"),
            "Check Keywords in the distribution metadata")
    require(sorted(msg.get_all("Classifier", [])) == sorted(project_list("classifiers")),
            "Check Classifier entries in the distribution metadata")
    expected = {"metadata-version", "name", "summary", "version", "requires-python", "author",
                "license-expression", "license-file", "project-url", "provides-extra", "requires-dist",
                "description-content-type", "keywords", "classifier", "dynamic"}
    require(all(key.lower() in expected for key in msg.keys()), "Unexpected distribution metadata field")
    dynamic = [value.lower() for value in msg.get_all("Dynamic", [])]
    require(dynamic in ([], ["license-file"]), "Unexpected Dynamic field in distribution metadata")
    description = (ROOT / "PYPI.md").read_text("utf-8").strip()
    # Email metadata can use CRLF even when the checkout uses LF.
    body = msg.get_payload(decode=True).decode("utf-8").strip()
    require(body.splitlines() == description.splitlines(), "Stale PyPI description")
    require(all(url.startswith("https://") for url in re.findall(r'\]\(([^)]+)\)', description)),
            "PyPI links need absolute HTTPS URLs")


if __name__ == "__main__":
    print(__doc__ or "Run python tools/check_release.py --files-only for an offline check.")
