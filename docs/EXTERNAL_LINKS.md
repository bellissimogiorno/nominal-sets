# External links and their sources

Find a [paper](#papers-by-doi), a [reading copy](#reading-copies-and-page-numbers), the [Haskell sources](#haskell-files), a [Rust file](#no-source-snapshot) or [help with a tool](#tool-and-release-help). To see what the references explain, start with [the nineteen experiments](../examples/README.md).

The tables record the audit of **29 December 2026**. GitHub Actions checks the same addresses again and puts current results in the workflow run. The saved list stays unchanged so that you can compare runs.

The [loop study](LOOP.md#where-the-example-came-from) links to the ONNX discussion and a specific source revision. Those links were added after the audit and are outside the fixed set of 100.

## Check links on GitHub

1. A push to `main` starts [Check external links](../.github/workflows/references.yml) automatically. It retries the 48 addresses marked **Unconfirmed** in the original audit. This is a fixed selection, even if some have since started working.
2. If you have write access, you can start another check. Open **Actions → Check external links → Run workflow**. Select `main`. Leave the scope at `outstanding` for those 48 addresses or choose `all` for all 100. Click **Run workflow**.
3. Open the run for your commit and read the job summary. Under **Artifacts**, look for `external-links-<run ID>-<attempt>`. The workflow requests 30 days of storage. Download and extract the ZIP, then open `report.md` to read the results or `results.json` to process them with a program.

A run with only access warnings passes. Check the warning count in the summary. A missing page or another failed check still turns this workflow red. Both reports are saved even if a link fails. [Build and test Nominal Sets](../.github/workflows/tests.yml) runs independently, so a publisher outage leaves the release checks unaffected.

## Check links locally

Open a terminal beside `pyproject.toml` and choose one command. Use `python3` on macOS or Linux and `py -3` on Windows if needed. The [link checker](../tools/check_references.py) requires Python 3.10 or newer and uses only the standard library.

| Command | What happens |
|---|---|
| `python tools/check_references.py` | Read the saved totals offline. |
| `python tools/check_references.py --retry` | Request the original 48 unconfirmed addresses. |
| `python tools/check_references.py --all` | Request all 100 addresses. This can take several minutes. |

To save `report.md` and `results.json`, choose the command for your folder. Both commands below contact the 48 addresses marked **Unconfirmed**. Replace `--retry` with `--all` to check all 100 addresses.

| Where you are, beside `pyproject.toml` | Command |
|---|---|
| A separate checkout or unpacked source archive | `python tools/check_references.py --retry --output ../link-results` |
| The `repository/` folder inside a handover ZIP extraction | `python tools/check_references.py --retry --output ../../link-results` |

The second command goes up two levels so that the reports stay outside the handover. If you saved reports inside it, move the whole `link-results` folder outside, then run `python try_it.py --check` beside `START-HERE.txt`.

Use a new folder for the next check. The checker keeps existing reports and stops before sending requests if either filename is taken. The [offline tests](../tests/test_references.py) exercise the checker without contacting the sites.

## How to interpret a result

Read **Severity** first. An address marked **Review** can be either a warning or an error.

| Severity | What the checker observed | Effect |
|---|---|---|
| `ok` | A usable response or the expected PyPI sign-in page | Counts as a successful request. |
| `warning` | HTTP 401, 403, 407, 429 or 451, an access challenge or sign-in page, or a redirect the checker refuses for safety | Review in a browser. The checker leaves the restriction in place. Warnings alone give exit 0. |
| `error` | HTTP 404 or 410, a missing-page title even with HTTP 200, an invalid redirect, a changed source path, wrong content or a persistent connection or server error | Exit 1, even if other addresses only have warnings. Check the reported reason before changing the citation. |

The JSON report includes `severity` for each address and separate `warnings` and `failures` counts. Their sum is `needs_review`. A clean run or a run with only warnings returns 0. Invalid options, inventory changes or report-writing problems return 2. The GitHub job also fails if a required workflow step fails.

If an address fails, try it in your browser. Some sites send HTTP 200 even for a missing page. The checker flags common error titles and checks for a PDF header when the URL promises a PDF. A redirect from a GitHub source file to a different path needs a manual check, even when the new page loads. The PyPI account settings page requires authentication, so **Expected sign-in** counts as a successful route to its login page. A sign-in page, rate limit or timeout may affect automated requests. If the address has moved, compare the new destination with the passage or code cited in the guide. A successful request tells you that the server responded. It cannot tell you whether a particular equation or line of code supports a claim.

The original audit counted each address once, ignoring page numbers and line ranges. It excluded links within this project, generated run URLs, service endpoints and test fixtures.

| Original result | Count | What the audit found |
|---|---:|---|
| Opened | 47 | The browser opened the page or file directly. |
| Publisher | 5 | Following the DOI from the publisher’s page reached the intended record. |
| Unconfirmed | 48 | The browser could not reach nine DOI addresses, 23 Haskell GitHub links, 15 No GitHub links and one book draft. |

All 15 DOI identifiers matched publication records. Each row below also links to a reading copy or abstract. PDF pages count from the beginning of the linked file. The [FM guide](PI_FM.md#sources) distinguishes the author’s results from additional Python tests. The [ledger guide](EUTXO.md#from-the-paper-to-the-program) explains differences between the model and the implementation.

The Haskell checks used source listings and [released versions](COMPARISON.md#reading-the-haskell-sources) for 29 modules and the ledger test runner. The [property inventory](PROPERTIES.md#what-is-covered) distinguishes definitions from the tests selected by Hspec. The [No source map](NO_LF.md#where-the-syntax-occurs) covers 35 ranges in 13 files at the revision recorded in [NOTICE](../NOTICE). These checks compared the cited texts and source code.

## Papers by DOI

| Link | Retrieval | Evidence or location |
|---|---|---|
| [Orbit-Finite Sets and Their Algorithms](https://doi.org/10.4230/LIPIcs.ICALP.2017.1) | Publisher | [Example 1, equation (2)](https://drops.dagstuhl.de/storage/00lipics/lipics-vol080-icalp2017/LIPIcs.ICALP.2017.1/LIPIcs.ICALP.2017.1.pdf#page=3) gives the rotation language. Figure 3 and Theorem 13 motivate the search. |
| [Two-Variable Logic on Data Words](https://doi.org/10.1145/1970398.1970403) | Unconfirmed | [Example 8](https://www.labri.fr/perso/anca/Publications/bdmss11.pdf#page=6) compares two permutations and guesses a reversed pair. |
| [The π-Calculus in FM](https://doi.org/10.1007/978-94-017-0253-9_10) | Unconfirmed | In §3.1, equation (11) gives the syntax and (12) the recursion scheme. §3.2 gives residuals, transitions and the two orders of quantifiers. Theorem 33 concerns early bisimilarity. [Reading copy](https://gabbay.org.uk/papers/picfm.html#:~:text=Definition%2026) |
| [A Calculus of Mobile Processes, I](https://doi.org/10.1016/0890-5401(92)90008-4) | Unconfirmed | The abstract explains how sending names changes connectivity. [Reading copy](https://www.pure.ed.ac.uk/ws/portalfiles/portal/16426053/A_Calculus_of_Mobile_Processes_I.pdf#page=2) |
| [De Bruijn, nameless dummies](https://doi.org/10.1016/1385-7258(72)90034-0) | Unconfirmed | §4 includes the destination binder when counting. The nearest has depth 1. [Reading copy](https://automath.win.tue.nl/archive/pdf/aut029.pdf#page=3) |
| [Nominal rewriting](https://doi.org/10.1016/j.ic.2006.12.002) | Unconfirmed | Distinguishes unknowns from atoms. A candidate for a future example. [Reading copy](https://gabbay.org.uk/papers/nomr-jv.pdf#page=9) |
| [Algebras of UTxO blockchains](https://doi.org/10.1017/S0960129521000438) | Unconfirmed | §3 uses sets of endpoints and excludes an empty transaction. See Definitions 3.1.2(4), 3.2.6, 3.4.1 and 3.4.10. [Reading copy](https://gabbay.org.uk/papers/algub.pdf#page=12) |
| [Nominal games and full abstraction](https://doi.org/10.1109/LICS.2004.1319609) | Unconfirmed | Remark 4.5 concerns comparing plays. A candidate for a future example. [Reading copy](https://homepages.inf.ed.ac.uk/stark/nominalgames.pdf#page=6) |
| [Semantics out of context](https://doi.org/10.1145/2700819) | Unconfirmed | Definition 8.2.1 gives the semantic substitution operation across two pages. [Reading copy](https://gabbay.org.uk/papers/semooc.pdf#page=45) |
| [LOIS, Syntax and Semantics](https://doi.org/10.1145/3009837.3009876) | Unconfirmed | The infinite-set programming model motivates the example. Python specialises to unary equality queries. [Programme abstract](https://popl17.sigplan.org/details/POPL-2017-papers/3/LOIS-syntax-and-semantics) |
| [Automata theory in nominal sets](https://doi.org/10.2168/LMCS-10(3:4)2014) | Publisher | Example 3.2 gives the three-letter language. Session IDs are the Python illustration. [Reading copy](https://www.cs.ox.ac.uk/people/bartek.klin/papers/lmcs14.pdf#page=8) |
| [A distribution law for CCS](https://doi.org/10.2168/LMCS-4(2:4)2008) | Publisher | Corollary 5.9 applies to the fragment defined in §5.1. [Reading copy](https://lmcs.episciences.org/823/pdf#page=18) |
| [Formalising the π-calculus using nominal logic](https://doi.org/10.2168/LMCS-5(2:16)2009) | Publisher | Figure 1 gives communication rules. Figure 2 gives scope laws with a freshness condition. [Reading copy](https://lmcs.episciences.org/832/pdf#page=7) |
| [Foundations of nominal techniques](https://doi.org/10.2178/bsl/1305810911) | Opened | Support, abstraction, conjugation and freshness. Theorem 2.33 gives the action on functions. [Reading copy](https://gabbay.org.uk/papers/fountl.pdf#page=15) |
| [Imperative Programming in Sets with Atoms](https://doi.org/10.4230/LIPIcs.FSTTCS.2012.4) | Publisher | Examples 5 and 6 motivate reachability and emptiness. Python adds witness searches. [Reading copy](https://drops.dagstuhl.de/storage/00lipics/lipics-vol018-fsttcs2012/LIPIcs.FSTTCS.2012.4/LIPIcs.FSTTCS.2012.4.pdf#page=10) |

## Reading copies and page numbers

| Link | Retrieval | Evidence or location |
|---|---|---|
| [Slightly Infinite Sets, 15 April 2017](https://www.mimuw.edu.pl/~bojan/upload/main-2.pdf) | Opened | Historical source for the three-shift rule only. See Example 1, item 5 on p. 4 and Exercise 1 on p. 7. Access was intermittent. |
| [Slightly Infinite Sets, 3 July 2025](https://www.mimuw.edu.pl/~bojan/papers/notes-July3.pdf) | Unconfirmed | The URL needs a live check. The supplied 210-page PDF was checked directly. The [reading guide](SLIGHTLY_INFINITE.md#sources) maps printed pages to PDF pages. |
| [LIPIcs.ICALP.2017.1.pdf](https://drops.dagstuhl.de/storage/00lipics/lipics-vol080-icalp2017/LIPIcs.ICALP.2017.1/LIPIcs.ICALP.2017.1.pdf) | Opened | PDF pages 3, 8 and 12. |
| [bdmss11.pdf](https://www.labri.fr/perso/anca/Publications/bdmss11.pdf) | Opened | Manuscript page 6, Example 8. |
| [aut029.pdf](https://automath.win.tue.nl/archive/pdf/aut029.pdf) | Opened | PDF page 3. |
| [LIPIcs.FSTTCS.2012.4.pdf](https://drops.dagstuhl.de/storage/00lipics/lipics-vol018-fsttcs2012/LIPIcs.FSTTCS.2012.4/LIPIcs.FSTTCS.2012.4.pdf) | Opened | PDF page 10. |
| [algub.pdf](https://gabbay.org.uk/papers/algub.pdf) | Opened | PDF pages 8, 11, 12, 13, 15, 17. |
| [fountl.pdf](https://gabbay.org.uk/papers/fountl.pdf) | Opened | PDF pages 10, 15, 17, 25, 26. |
| [nomr-jv.pdf](https://gabbay.org.uk/papers/nomr-jv.pdf) | Opened | PDF page 9. |
| [picfm.html](https://gabbay.org.uk/papers/picfm.html) | Opened | Reading edition, §§3.1–3.3. Six text targets checked. |
| [semooc.pdf](https://gabbay.org.uk/papers/semooc.pdf) | Opened | PDF pages 44, 45. |
| [theida.pdf](https://gabbay.org.uk/papers/theida.pdf) | Opened | PDF page 41. |
| [nominalgames.pdf](https://homepages.inf.ed.ac.uk/stark/nominalgames.pdf) | Opened | PDF page 6. |
| [LMCS 823](https://lmcs.episciences.org/823/pdf) | Opened | PDF pages 14, 18. |
| [LMCS 832](https://lmcs.episciences.org/832/pdf) | Opened | PDF pages 7, 21. |
| [LOIS-syntax-and-semantics](https://popl17.sigplan.org/details/POPL-2017-papers/3/LOIS-syntax-and-semantics) | Opened | POPL programme and abstract. |
| [lmcs14.pdf](https://www.cs.ox.ac.uk/people/bartek.klin/papers/lmcs14.pdf) | Opened | PDF page 8. |
| [prot.pdf](https://www.paultaylor.eu/stable/prot.pdf) | Opened | PDF pages 89, 90, 96. |
| [A_Calculus_of_Mobile_Processes_I.pdf](https://www.pure.ed.ac.uk/ws/portalfiles/portal/16426053/A_Calculus_of_Mobile_Processes_I.pdf) | Opened | PDF page 2. |

## Haskell release evidence

| Link | Retrieval | Evidence or location |
|---|---|---|
| [Language-Nominal-Name.html](https://hackage-content-origin.haskell.org/package/nom-0.1.0.2/docs/Language-Nominal-Name.html) | Opened | Versioned Hackage documentation. |
| [Language-Nominal-Nom.html](https://hackage-content-origin.haskell.org/package/nom-0.1.0.2/docs/Language-Nominal-Nom.html) | Opened | Versioned Hackage documentation. |
| [Language-Nominal-Properties-Examples-SystemFSpec.html](https://hackage-content-origin.haskell.org/package/nom-0.1.0.2/docs/Language-Nominal-Properties-Examples-SystemFSpec.html) | Opened | Versioned Hackage documentation. |
| [nom-0.1.0.2](https://hackage-content.haskell.org/package/nom-0.1.0.2) | Opened | Versioned Hackage documentation. |
| [0.1.0.1](https://hdiff.luite.com/diff/nom/0.1.0.0/0.1.0.1) | Opened | Source comparison from 0.1.0.0. |
| [0.1.0.2](https://hdiff.luite.com/diff/nom/0.1.0.1/0.1.0.2) | Opened | Source comparison from 0.1.0.1. |
| [0.1.0.0](https://hdiff.luite.com/diff/nom/new/0.1.0.0) | Opened | Complete source of the first release. |

## Haskell files

When a GitHub address is unconfirmed, use the filename in the [released sources](#haskell-release-evidence). Follow the [guide to the three releases](COMPARISON.md#reading-the-haskell-sources) to see which version of a definition was checked.

| Link | Retrieval | Evidence or location |
|---|---|---|
| [Nominal Haskell](https://github.com/bellissimogiorno/nominal) | Opened | Repository on the master branch. |
| [LICENSE](https://github.com/bellissimogiorno/nominal/blob/master/LICENSE) | Opened | Reviewed directly. |
| [nom.cabal](https://github.com/bellissimogiorno/nominal/blob/master/nom.cabal) | Opened | Reviewed directly. |
| [Abs.hs](https://github.com/bellissimogiorno/nominal/blob/master/src/Language/Nominal/Abs.hs) | Unconfirmed | Checked against released code. |
| [Binder.hs](https://github.com/bellissimogiorno/nominal/blob/master/src/Language/Nominal/Binder.hs) | Unconfirmed | Checked against released code. |
| [Equivar.hs](https://github.com/bellissimogiorno/nominal/blob/master/src/Language/Nominal/Equivar.hs) | Unconfirmed | Checked against released code. |
| [Examples/Assembly1.hs](https://github.com/bellissimogiorno/nominal/blob/master/src/Language/Nominal/Examples/Assembly1.hs) | Opened | Reviewed directly. |
| [Examples/Assembly2.hs](https://github.com/bellissimogiorno/nominal/blob/master/src/Language/Nominal/Examples/Assembly2.hs) | Opened | Reviewed directly. |
| [Examples/Graph.hs](https://github.com/bellissimogiorno/nominal/blob/master/src/Language/Nominal/Examples/Graph.hs) | Unconfirmed | Checked against released code. |
| [Examples/IdealisedEUTxO.hs](https://github.com/bellissimogiorno/nominal/blob/master/src/Language/Nominal/Examples/IdealisedEUTxO.hs) | Opened | Reviewed directly. |
| [Examples/Style.hs](https://github.com/bellissimogiorno/nominal/blob/master/src/Language/Nominal/Examples/Style.hs) | Opened | Reviewed directly. |
| [Examples/SystemF.hs](https://github.com/bellissimogiorno/nominal/blob/master/src/Language/Nominal/Examples/SystemF.hs) | Opened | Reviewed directly. |
| [Examples/Tutorial.hs](https://github.com/bellissimogiorno/nominal/blob/master/src/Language/Nominal/Examples/Tutorial.hs) | Opened | Reviewed directly. |
| [Examples/UntypedLambda.hs](https://github.com/bellissimogiorno/nominal/blob/master/src/Language/Nominal/Examples/UntypedLambda.hs) | Opened | Reviewed directly. |
| [Name.hs](https://github.com/bellissimogiorno/nominal/blob/master/src/Language/Nominal/Name.hs) | Unconfirmed | Checked against released code. |
| [NameSet.hs](https://github.com/bellissimogiorno/nominal/blob/master/src/Language/Nominal/NameSet.hs) | Unconfirmed | Checked against released code. |
| [Nom.hs](https://github.com/bellissimogiorno/nominal/blob/master/src/Language/Nominal/Nom.hs) | Unconfirmed | Checked against released code. |
| [Properties/AbsSpec.hs](https://github.com/bellissimogiorno/nominal/blob/master/src/Language/Nominal/Properties/AbsSpec.hs) | Unconfirmed | Checked against released code. |
| [Properties/EquivarSpec.hs](https://github.com/bellissimogiorno/nominal/blob/master/src/Language/Nominal/Properties/EquivarSpec.hs) | Unconfirmed | Checked against released code. |
| [Properties/Examples/IdealisedEUTxOSpec.hs](https://github.com/bellissimogiorno/nominal/blob/master/src/Language/Nominal/Properties/Examples/IdealisedEUTxOSpec.hs) | Unconfirmed | Checked against released code. |
| [Properties/Examples/SystemFSpec.hs](https://github.com/bellissimogiorno/nominal/blob/master/src/Language/Nominal/Properties/Examples/SystemFSpec.hs) | Unconfirmed | Checked against released code. |
| [Properties/NameSetSpec.hs](https://github.com/bellissimogiorno/nominal/blob/master/src/Language/Nominal/Properties/NameSetSpec.hs) | Unconfirmed | Checked against released code. |
| [Properties/NameSpec.hs](https://github.com/bellissimogiorno/nominal/blob/master/src/Language/Nominal/Properties/NameSpec.hs) | Unconfirmed | Checked against released code. |
| [Properties/NomSpec.hs](https://github.com/bellissimogiorno/nominal/blob/master/src/Language/Nominal/Properties/NomSpec.hs) | Unconfirmed | Checked against released code. |
| [Properties/SubSpec.hs](https://github.com/bellissimogiorno/nominal/blob/master/src/Language/Nominal/Properties/SubSpec.hs) | Unconfirmed | Checked against released code. |
| [Properties/UnifySpec.hs](https://github.com/bellissimogiorno/nominal/blob/master/src/Language/Nominal/Properties/UnifySpec.hs) | Unconfirmed | Checked against released code. |
| [Properties/UtilitiesSpec.hs](https://github.com/bellissimogiorno/nominal/blob/master/src/Language/Nominal/Properties/UtilitiesSpec.hs) | Unconfirmed | Checked against released code. |
| [SMonad.hs](https://github.com/bellissimogiorno/nominal/blob/master/src/Language/Nominal/SMonad.hs) | Unconfirmed | Checked against released code. |
| [Sub.hs](https://github.com/bellissimogiorno/nominal/blob/master/src/Language/Nominal/Sub.hs) | Unconfirmed | Checked against released code. |
| [Unify.hs](https://github.com/bellissimogiorno/nominal/blob/master/src/Language/Nominal/Unify.hs) | Unconfirmed | Checked against released code. |
| [Unique.hs](https://github.com/bellissimogiorno/nominal/blob/master/src/Language/Nominal/Unique.hs) | Unconfirmed | Checked against released code. |
| [Utilities.hs](https://github.com/bellissimogiorno/nominal/blob/master/src/Language/Nominal/Utilities.hs) | Unconfirmed | Checked against released code. |
| [test/Language/Nominal/Examples/IdealisedEUTxOSpec.hs](https://github.com/bellissimogiorno/nominal/blob/master/test/Language/Nominal/Examples/IdealisedEUTxOSpec.hs) | Unconfirmed | Checked against released code. |

## No source snapshot

The file names below also work as relative paths inside the cited No revision. For the individual lines and how they map to Python see [the No guide](NO_LF.md).

| Link | Retrieval | Evidence or location |
|---|---|---|
| [No repository](https://github.com/ekmett/no) | Unconfirmed | Upstream repository for the No case study. |
| [examples/linear-stlc.no](https://github.com/ekmett/no/blob/2a85f5034f6df69f534b0028106ecd1628b6190a/examples/linear-stlc.no) | Unconfirmed | L12-L26, L12-L45, L28-L45, L52-L55, L57-L67 |
| [examples/ticket.lno](https://github.com/ekmett/no/blob/2a85f5034f6df69f534b0028106ecd1628b6190a/examples/ticket.lno) | Unconfirmed | L12-L32 |
| [src/core/checking.rs](https://github.com/ekmett/no/blob/2a85f5034f6df69f534b0028106ecd1628b6190a/src/core/checking.rs) | Unconfirmed | L157-L163, L340-L382 |
| [src/core/elab.rs](https://github.com/ekmett/no/blob/2a85f5034f6df69f534b0028106ecd1628b6190a/src/core/elab.rs) | Unconfirmed | L1089-L1118, L1329-L1379 |
| [src/core/equations.rs](https://github.com/ekmett/no/blob/2a85f5034f6df69f534b0028106ecd1628b6190a/src/core/equations.rs) | Unconfirmed | L157-L168 |
| [src/core/events.rs](https://github.com/ekmett/no/blob/2a85f5034f6df69f534b0028106ecd1628b6190a/src/core/events.rs) | Unconfirmed | L95-L126 |
| [src/core/expression.rs](https://github.com/ekmett/no/blob/2a85f5034f6df69f534b0028106ecd1628b6190a/src/core/expression.rs) | Unconfirmed | L285-L331, L467-L484 |
| [src/core/lf.rs](https://github.com/ekmett/no/blob/2a85f5034f6df69f534b0028106ecd1628b6190a/src/core/lf.rs) | Unconfirmed | L65-L80, L113-L121, L135-L178, L161-L178, L714-L751, L1336-L1357, L1555-L1643, L2624-L2635, L2624-L2725, L3212-L3235, L3256-L3281, L4187-L4219 |
| [src/core/lf_parse.rs](https://github.com/ekmett/no/blob/2a85f5034f6df69f534b0028106ecd1628b6190a/src/core/lf_parse.rs) | Unconfirmed | L1098-L1126, L3643-L3669 |
| [src/core/nbe.rs](https://github.com/ekmett/no/blob/2a85f5034f6df69f534b0028106ecd1628b6190a/src/core/nbe.rs) | Unconfirmed | L138-L162, L222-L249, L554-L568, L640-L663 |
| [src/core/relocate.rs](https://github.com/ekmett/no/blob/2a85f5034f6df69f534b0028106ecd1628b6190a/src/core/relocate.rs) | Unconfirmed | L73-L117 |
| [src/core/usage.rs](https://github.com/ekmett/no/blob/2a85f5034f6df69f534b0028106ecd1628b6190a/src/core/usage.rs) | Unconfirmed | L69-L139 |
| [src/core/widening.rs](https://github.com/ekmett/no/blob/2a85f5034f6df69f534b0028106ecd1628b6190a/src/core/widening.rs) | Unconfirmed | L31-L47 |
| [Revision](https://github.com/ekmett/no/tree/2a85f5034f6df69f534b0028106ecd1628b6190a) | Unconfirmed | Matches the revision recorded in [NOTICE](../NOTICE). |

## Tool and release help

| Link | Retrieval | Evidence or location |
|---|---|---|
| [GitHub CLI](https://cli.github.com/) | Opened | Optional command-line client for GitHub. |
| [GitHub CLI sign-in](https://cli.github.com/manual/gh_auth_login) | Opened | Authentication options for command-line users. |
| [Download workflow results](https://cli.github.com/manual/gh_run_download) | Opened | Download the build artifact for a named run. |
| [PyPI troubleshooting](https://docs.pypi.org/publishing/troubleshooting/) | Opened | Public documentation of distribution upload errors. |
| [Git downloads](https://git-scm.com/downloads) | Opened | Get Git to clone the source and contribute. |
| [Python packaging tutorial](https://packaging.python.org/en/latest/tutorials/packaging-projects/) | Opened | Build wheels and source distributions. |
| [PyPI home](https://pypi.org/) | Opened | Search the Python Package Index. |
| [PyPI account settings](https://pypi.org/manage/account/) | Opened | The account page redirects signed-out visitors to the login page. |
| [Twine documentation](https://twine.readthedocs.io/en/stable/) | Opened | Check distributions and understand upload options. |
| [Python home](https://www.python.org/) | Opened | Start here if Python is missing. |
| [Python downloads](https://www.python.org/downloads/) | Opened | Install a supported interpreter. |

---

[Guide index](README.md) · [All short exercises](../examples/README.md#choose-a-script) · [Project home](../README.md)
