# Contributing to Nominal Sets

Open a terminal in the directory containing `pyproject.toml`. To try [the route example](examples/route.py), run `python -m examples`. This command reads your working files directly and needs no installation. Look for the trip from home to the park and back. To run the [lambda example](examples/untyped_lambda.py) use `python -m examples untyped_lambda`.

**Working from a handover ZIP?** Copy `repository/` outside the extracted handover before editing files, building packages or saving reports. Open a terminal in that copy beside `pyproject.toml`. This keeps the original files ready for verification.

## Report a problem

If you have a real example where a rename, substitution or merge connects the wrong things, we would like to see it. A short Python example is enough. You can use the names from your own field.

1. Search [existing issues](https://github.com/bellissimogiorno/nominal-sets/issues). If you find the same problem, add any new information there. Otherwise select **New issue**.
2. Give the smallest input you can share, the operation you tried and the expected and actual results. Which two occurrences should still refer to the same thing? Which should stay separate? A similar case that works is especially useful.
3. Include the Python version, operating system and version from `python -m nominal_sets --version` or the checkout's [VERSION](VERSION). If you used another tool, give its version too.
4. Check for personal data, credentials and proprietary code before posting. Issues are public.

## Propose a change

For a documentation improvement, open the file on GitHub and select the pencil icon. Make the change and check the preview. Use a new branch or accept GitHub's offer to fork the project. Select **Propose changes** or **Commit changes**, then open a pull request against `main`.

For a code change, work on a branch of your fork. Add a small test showing the intended behaviour. Run `python tools/run_suite.py` from the project root. Push your branch to your fork, then use **Compare & pull request** on GitHub. Check the base repository and the **Files changed** tab before submitting. Describe what changed, why and which tests you ran. [GitHub Actions](.github/workflows/tests.yml) checks the proposed change on Linux, macOS and Windows.

## Run a test file directly

Open a terminal beside `pyproject.toml`. Use Python 3.10 or newer. These commands read the code in this checkout. They do not need a package installation or contact GitHub or PyPI. On Windows replace `python3` with `py -3`.

| Task | Command |
|---|---|
| Run a small test file | `python3 tests/test_core.py` |
| See the purpose and available options without running any tests | `python3 tests/test_core.py --help` |
| Find the names of individual tests | `python3 tests/test_core.py --list` |
| Watch each test of partial permutations | `python3 tests/test_core.py -k partial -v` |
| Check the examples from the guides | `python3 tests/test_documentation.py` |
| Run all available source tests | `python3 tools/run_suite.py` |
| Generate inputs to check a law about names | `python3 src/nominal_sets/properties/names.py` |

Every `tests/test_*.py` file explains its purpose and runs its own tests. Keep `tests/_direct.py` from the same checkout alongside those files. If you see `Incomplete source tree`, restore the named file from that version. Try any filename in place of `test_core.py`. `-k` selects names containing the given text. `-v` shows individual results. Read the final lines after the count. The direct runner returns a nonzero status for a failure, an empty selection or an unexpected skip, even if `unittest` printed `OK (skipped=1)`. The base suite expects one skip for the optional properties when Hypothesis is absent. One reference-counting test also requires CPython. If a check fails, rerun the file with `-v` and use the reported test name to narrow the run.

[Generated tests](docs/PROPERTIES.md) require Hypothesis. Files that need it explain how to install it if it is missing. The [source runner](tools/run_suite.py) still runs the base tests and explains what it omits. Nothing installs automatically. To test a particular *installation*, use `python -m unittest discover` in that environment as described below.

**Does Python say it already loaded another copy?** A startup hook may have imported an older installation, or another package called `tests`, `examples` or `optional`, before the runner could select your checkout. The direct runner stops in this case. From the folder containing `pyproject.toml`, try `python3 -I -S tools/run_suite.py` for the base tests. This starts an isolated interpreter and omits site packages, including Hypothesis. For the full suite use a clean environment without the startup import.

## Test a change

Use Python 3.10 or newer. If you already have a project environment, use its interpreter. Otherwise, choose your system below. You can run these commands without activating the environment.

| System | Create the environment once | Use this in place of `python` below |
|---|---|---|
| macOS or Linux | `python3 -m venv .venv` | `.venv/bin/python` |
| Windows PowerShell | `py -3 -m venv .venv` | `.\.venv\Scripts\python.exe` |

Install in editable mode once, then run a small test suite. The `-e` option makes imports use your edits in `src/`. The `test` extra installs Hypothesis, which generates inputs for the property tests.

```sh
python -m pip install -e ".[test]"
python -m unittest tests.test_core -v
```

Each line names a test of the core operations. Look for `OK` at the end. While editing, choose the smallest relevant check. The first command below runs the demonstrations in fresh interpreters. The second tests deeply nested bindings. Run the last command before submitting a change.

```sh
python -m unittest tests.test_examples
python -m nominal_sets.properties operations.DeepBindings -v
python -m unittest discover
```

Discovery includes the examples, documentation and [generated properties](docs/PROPERTIES.md). With the test extra installed, expect `OK` with no skips. If the properties are skipped, rerun the editable install with the same Python executable you used for discovery.

## Reproduce a result

To see which version and files the tests will use, run this in the same environment. Compare the first line with [VERSION](VERSION). For an editable install the path should point inside this checkout’s `src/`.

```sh
python -c "import nominal_sets, importlib.metadata as m; print(m.version('nominal-sets')); print(nominal_sets.__file__)"
```

* To run the [documentation tests](tests/test_documentation.py), use `python -m unittest tests.test_documentation -v`. One test can exercise an entire interactive session. The [property guide](docs/PROPERTIES.md) runs alongside the generated tests in `python -m unittest tests.test_properties -v`.
* To check a specific rule, run `python -m nominal_sets.properties prop_doubleswap -v`. This generates inputs and checks that swapping two names twice restores the original value. Use `python -m nominal_sets.properties --list` to see all the rules.
* To test a wheel against the matching source, use a fresh virtual environment. In the directory with `pyproject.toml`, put just that wheel in a folder called `dist`. Run `python -m pip install --no-index --find-links=dist nominal-sets` and then `python -m unittest discover`. Expect one skip for the optional properties. For the full run, install Hypothesis with `python -m pip install "hypothesis>=6.100,<7"` in the same environment and repeat discovery.

Run `python benchmarks/audit.py` with the installed package to [compare work on fixed inputs](benchmarks/audit.py). To compare two versions, run the same script with both installations on the same interpreter and machine. Repeat the measurement. Timings vary with machine load.

The first six measurements report median milliseconds per call over nine batches of five calls and peak bytes during one call. Input construction is excluded.

| Operation | Inputs | What to look for |
|---|---|---|
| `alpha_key` | Two dictionaries of 20,000 fields, one repeating a single name and one with distinct names | Fixed names need no separate entries. Reversing dictionary insertion order must preserve the key. |
| `hash` on shared trees | 5,000 layers of arrow types or pairs where both children refer to the same object | Work should grow with the number of layers, even though each layer doubles the number of paths. |
| `hash` on wide tuples | 20,000 strings or 2,500 pairs of a name and an integer | Compare the cost of scanning individual fields with the cost of visiting many small tuples. |

The remaining probes measure several different kinds of work.

* The System F printer sees `x1` followed by 1,000 different variables all named `x`. The first two arguments should print as `x` and `x2`. A separate search for a reduction visits 10,000 nested applications without type checking them.
* The No normaliser visits 10,000 projections and 10,000 applications. A free variable at the head forces it to retain the sequence until it knows which parts it can reuse.
* Matching covers two groups of 15,000 names. Other probes repeat one pair 25,000 times, then reuse a branch and add a new name at each of 750 levels. The key for a shared pair with 1,200 layers has 1,200 entries even though its name occurs on 2 to the power of 1,200 paths.
* For 100 spends, expect 0 focused contexts for `ValTriv`, 1 for an exception-free `ValFin` and 100 for the Python predicate in `Val`. Compare the transaction visits for 20 separate appends and one batch.

## Add a case study

Put reusable definitions under `src/nominal_sets/`. Add a regression test for a bug and, when possible, a law relating the result to an independent calculation. The [property guide](docs/PROPERTIES.md) explains how the inventory is checked.

### Write a lesson

Use [route.py](examples/route.py) as a small working model. Write for someone who knows Python and is learning the subject for the first time.

1. Start with a question. Show the code that creates the example. Introduce each new object or symbol before the reader needs it. Ask for a prediction and explain the result.
2. Put the demonstration in `main()`. Use `print` for explanations. The examples use `sep="\n"` to display one line per string. Keep reusable functions independent of the launcher so a reader can import a copied lesson alongside the installed library. Keep calculations in ordinary Python and print the actual results as you go. Return a dictionary containing the actual objects you showed, keyed by their Python names. A second call to a builder might create different names. The runner also provides the module's imports and helper functions. Keep the opening `if __name__ == "__main__"` block from `route.py`. It starts the runner beside the script, even if Python has already imported another package called `examples`. The runner chooses the library, imports the lesson once under its usual module name and calls `main()`. This way later imports in `--shell` share the lesson’s original objects.
3. Define `TRY` as a tuple of three strings. Give a short Python expression, its expected displayed result and a tip about what to change next. The runner displays the expression for the reader to type.
4. Register a short description in [the example runner](examples/__main__.py). Link the script from [the guide index](docs/README.md) and [the example catalogue](examples/README.md#choose-a-script). In [the experiments](examples/README.md#try-the-experiments), start the Python block with the same expression and expected answer as `TRY`. Include a variation. Use one statement per line, with two spaces and `# ` before each expected answer.
5. Link both ways. In the guide, link to the script, implementation, tests and original sources. Give a paper’s DOI and the section, theorem or figure you used. For borrowed code, link directly to the upstream file and pin the revision for line numbers. In each module docstring, give the local path to the guide and a GitHub URL for readers using `help()`. See [the FM guide](docs/PI_FM.md) and its [implementation](src/nominal_sets/pi_fm.py).
6. Put the guide in `docs/` and link it from the [guide index](docs/README.md). Set `WALKTHROUGH` in the script to the guide path from the project root, for example `"docs/CORE.md"`. If the link points to a section, also set `SECTION` to the exact heading text, as in `SECTION = "Names in Python data"` for the [route lesson](docs/CORE.md#names-in-python-data). If the link opens the whole guide, leave out `SECTION`. The [source manifest](MANIFEST.in) includes the guides automatically. Check the [build](#build-and-check-the-distributions) before submitting.
7. Run `python tests/test_examples.py` and `python tests/test_documentation.py`. These tests open a fresh Python prompt for each lesson, enter the guide's lines and compare the replies. Also read the output yourself. Can you tell why the result changed?

The [loop lesson](docs/LOOP.md) illustrates how to keep a specialised dependency optional. Its offline demonstration uses just the library. The [ONNX extension](optional/onnx_loop/README.md) has its own tests, including a replay of the repair. If you edit it, run those tests separately with ONNX and NumPy available. The base suite checks links, packaging and the offline lesson without importing either dependency.

## Build and check the distributions

Set the release number in [VERSION](VERSION) as one line, without a leading `v`. Both the source archive and the wheel take their version from this file. Update [the change log](CHANGELOG.md) and wheel filenames in the guides for a new release.

The [release checker](tools/check_release.py) uses the [archive checks](tools/artifacts.py). It supplies the expected release, installation mode and interpreter to [the runner](tools/run_suite.py) so that the release tests use the installed distribution in isolation.

To inspect an existing pair of distributions in `dist/` and run the base suite offline, use `python tools/check_release.py --offline`. This needs only the standard library.

Use a clean checkout with no existing `dist/` directory. In a fresh virtual environment, run the following commands. The build frontend creates a source archive and builds the wheel from it.

```sh
python -m pip install --upgrade pip build twine==7.0.0 uv "packaging>=24.2"
python -m build
python tools/check_release.py
```

The last command compares both archives with the checkout and runs Twine's strict metadata checks. It tests the wheel in an empty environment, then installs the source archive with the test extra in a second environment. Expect one skip for the wheel, none for the source install and a final `PASS` for your system and Python version. To try all six CPython versions locally, use `python tools/check_release.py --all`. This can download missing interpreters and test dependencies. A failed or missing interpreter produces a nonzero exit status.

To inspect a downloaded Actions build, extract its three files into a clean folder. Run `python tools/check_release.py --dist PATH --check-sums --files-only` from the matching checkout, replacing `PATH` with the folder name. This checks both archives against the source and `SHA256SUMS` without installing them. It also checks the generated build settings, dependency declarations, project links and package metadata. For this pure-Python package the limits are 4 MiB per member and 16 MiB per archive. Review these checks in [artifacts.py](tools/artifacts.py) if you change the packaging or add large files.

The [build workflow](.github/workflows/tests.yml) builds once, runs the strict Twine check and tests that pair on all 18 combinations of CPython 3.10 through 3.15 and Linux, Windows and macOS. Each job checks its expected operating system and Python version, logs both file hashes and verifies the interpreter in each isolated environment. Each test job checks the SHA-256 manifest before and after testing. GitHub Actions keeps the wheel, source archive and `SHA256SUMS` together under `distributions-N`, where N is the workflow attempt number. A complete run supplies the evidence for all three operating systems. You only need your own computer.

Pushes and pull requests trigger the workflow. With write access you can rerun the checks on the tip of `main`. Open **Actions → Build and test Nominal Sets → Run workflow** and select `main`. For a release, use one successful build and all 18 jobs from the same attempt. If a job fails, fix its cause and run the whole workflow again. The workflow has read-only repository permissions. It never publishes to PyPI or creates a GitHub release.

Both workflows identify GitHub actions by the full commit from each action’s official release. When updating one, check the release tag and commit in the action’s own repository. Update the commit and version comment everywhere it appears.

## Check the external sources

[Check external links](.github/workflows/references.yml) runs on pushes to `main`. The initial audit marked 48 addresses as unconfirmed. Each push checks that same set. Anyone with write access can also [run all 100 checks](docs/EXTERNAL_LINKS.md#check-links-on-github). This workflow has no publication step. Blocked requests and restricted redirects produce warnings. Other failed checks, including missing pages, fail this job. The build and test workflow remains independent.

To test the [checker](tools/check_references.py) offline, run `python tests/test_references.py` from the project root. To contact the sites, use the [local check instructions](docs/EXTERNAL_LINKS.md#check-links-locally). Choose the report location for your checkout or handover before running the command. In `report.md` look at **Severity**. Inspect errors first, then warnings. The [results guide](docs/EXTERNAL_LINKS.md#how-to-interpret-a-result) explains the exit codes and JSON totals. Open the cited page and locate the claim before replacing a reference.

The checker reads the first link in each results row of [docs/EXTERNAL_LINKS.md](docs/EXTERNAL_LINKS.md). It verifies a digest of the URL and original status pairs before sending requests. This protects the reviewed list from accidental edits. If you revise the audit, review the destinations and labels first, then update `AUDIT_DIGEST` in the checker and the expected inventories in [the tests](tests/test_references.py). A rerun never rewrites a historical result.
