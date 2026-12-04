# U.S. defense procurement concentration after the invasion of Ukraine

This project studies whether Department of Defense (DoD) procurement concentration
changed differently after February 2022 across product categories with different
pre-invasion suitability for Ukraine's military needs. The code downloads
USAspending contract transactions, builds recipient-level concentration measures,
prepares suitability labels, estimates annual exposure-by-year regressions, and
plots the saved results.

## Final submission files

- [Final paper PDF](Final%20Paper.pdf)
- [AI disclosure statement](AI_DISCLOSURE.txt)
- [Manuscript source and build instructions](paper/README.md)

The PDF and disclosure are at the repository root for submission. The paper
build writes its PDF under the selected output directory; the current
`Final Paper.pdf` is a copy of
[`output/groups_13_14_final/paper/paper.pdf`](output/groups_13_14_final/paper/paper.pdf).
After future manuscript edits, rerender and refresh the submission copy.

After setting up Python, Quarto, and TeX and obtaining the archived inputs as
described below, run the entire cleaning, analysis, and paper build with:

```bash
make paper OUTPUT=output/submission_rebuild
```

Choose an output directory that does not already exist. The resulting paper is
`output/submission_rebuild/paper/paper.pdf`. The build verifies the archived
inputs, cleans the data, estimates the models, compares the outputs with the
saved references, regenerates figures, exports manuscript tables and statistics,
and renders the PDF. The paper's generated tables, figures, and statistical
inserts come from analysis outputs. See [paper/README.md](paper/README.md) for
the setup requirements and the outputs behind each paper result.

## What the code measures

The unit of analysis is a four-character Product and Service Code (PSC) by fiscal
year. The original pilot uses PSCs 1305, 1310, and 1315 over FY2017–2025. The
expanded workflow reads its PSC sample from a CSV and defaults to the same years
and awarding-agency DoD filter. A funding-agency DoD filter is also available.
Fiscal years use `action_date`, with October 1 starting the next fiscal year.

The cleaner reads prime-contract transaction CSVs from the downloaded ZIPs and
sums only positive `federal_action_obligation` values. Zero and negative
transactions remain in the unchanged raw files but do not enter the measures.
These are positive transaction obligations, not net obligations or expenditures.
Suppliers are identified by recipient UEI; different UEIs remain separate even
when names or CAGE codes match.

| Outcome | Calculation |
|---|---|
| Recipient HHI | Sum of squared recipient shares of positive obligations within a PSC/year, on the 0–1 scale. |
| Supplier count | Number of recipient UEIs with positive obligations within a PSC/year. |
| Positive obligations | Total positive transaction obligations within a PSC/year. |
| Baseline-leader procurement share | Annual share of the fixed recipient with the largest pooled positive obligations in FY2017–2021 within that PSC. |

A PSC/year with no positive obligations has zero supplier count and total, and
blank HHI and leader share. Missing baseline spending or an exact tie for the
baseline leader stops leader calculation. The expanded runner first restricts
analysis to PSCs with positive procurement in **every** FY2017–2021 baseline
year, preserving full-sample inputs and recording exclusions. Regressions stop
on undefined outcomes rather than dropping observations or filling values.

## Suitability and regression

`build_psc_inputs.py` extracts titles and definitions from the saved October 2020
PSC workbook. `classify_exposure.py` uses those descriptions and the
[classification rubric](code/prompts/classify_exposure.md) to ask an EDSL survey
for a suitability label and justification. The rubric asks for a pre-February
2022 assessment and prohibits using subsequent transfers or procurement outcomes;
the code validates the response format but does not independently verify
compliance with that historical reasoning rule.

`prepare_exposure.py` applies separately recorded human decisions, requires all
`Needs review` cases to be resolved, and maps High suitability to `exposed=1`
and Low suitability to `exposed=0`. It preserves model and review justifications.
Model High/Low labels can pass through without human review.

`run_regressions.py` fits separate, unweighted OLS models for HHI and
baseline-leader share. Each includes PSC and fiscal-year fixed effects and
exposure-by-year interactions relative to FY2021. FY2022 is retained as a
transition-year coefficient. Inference uses PSC-clustered standard errors with
finite-sample correction, 95% t intervals, and a joint test of the non-reference
pre-2022 interactions. Supplier counts and obligations are saved descriptives,
not dependent variables in these regressions.

Suitability labels and successful estimation do not establish a credible causal
comparison. Small or imbalanced exposure groups can make inference unreliable;
a pre-period test does not prove parallel trends. Selecting a baseline leader
can also introduce mean reversion. Parent-matching scripts generate review
reports only; no corporate-parent consolidation enters the outcomes.

## Saved local results

The local files inspected for this documentation contain a 27-row pilot outcome
panel and a completed expanded run at
`output/groups_13_14_20261102_173631/`. That run's manifest records completion of
cleaning validation, outcome construction, and regressions. Its saved sample
contains 38 Group 13/14 PSCs, of which 31 meet baseline coverage: 25 high and
6 low suitability PSCs, producing 279 PSC/year observations per model. Two
recorded human decisions resolve the model's Needs-review cases.

The expanded run also has coefficient and pre-invasion trend figures. Two other
local expanded run directories have incomplete manifests; see
[output/README.md](output/README.md). The completed run's CSVs, JSON records,
and figures are committed under `output/`; the two incomplete attempts are
ignored local history. Raw data, derived data, and classification runs
are ignored by Git except for their READMEs. The completed expanded run's exact
inputs and reference CSVs/JSON records are distributed separately as a release
asset. A clone alone does not include them.

## Reproduce the saved Group 13/14 results

Download the input ZIP from the
[replication release](https://github.com/alexandershen20/fa26-1433-alexshen/releases/tag/replication-groups-13-14-20261102).
See the [bundle location, verification, and rebuild commands](replication/groups_13_14_20261102_173631/README.md).
The archive preserves all nine USAspending ZIPs and request records, the sample,
model labels, two human decisions, prepared exposure, source code, and reference
results. It uses saved inputs without new downloads or model calls.

The source checkout records SHA-256 fingerprints for every payload file and the
whole archive. An offline rebuild in the working environment reproduced all 13
saved CSVs byte for byte, including regression coefficients; see the
[verification record](replication/groups_13_14_20261102_173631/verification.json).
Retrieval timestamps were not recorded by the original downloader and are
explicitly marked unknown. Raw ZIP hashes were first recorded during archive
preparation; the original manifest alone cannot establish their historical
byte identity. The bundle README explains these provenance limits.

## Environment setup

The saved analysis and verified rebuild use **Python 3.12.15**. Install that
version with your Python installer or version manager before continuing.
`python3.12 --version` should report `Python 3.12.15`; if the command is missing
or reports another version, select the intended interpreter first. The commands
below use macOS/Linux paths. The tested platform is macOS 15.7.4 on Apple Silicon
(`arm64`); other operating systems and architectures have not been tested.

From a fresh clone, open a terminal in the repository root and create a virtual
environment. `.venv` keeps the project's installed packages separate from other
Python projects. It is ignored by Git and must be created locally:

```bash
python3.12 --version
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements-lock.txt
.venv/bin/python -m pip check
.venv/bin/python --version
```

Installation requires internet access to obtain packages. A successful
`pip check` reports `No broken requirements found`; the last command should
report Python 3.12.15. All project commands below explicitly use
`.venv/bin/python`, so activating the environment is optional.

[requirements.txt](requirements.txt) lists the five direct dependencies:
EDSL, NumPy, pandas, statsmodels, and Matplotlib.
[requirements-lock.txt](requirements-lock.txt) records all 62 installed packages,
including their indirect dependencies and pip 26.2.2. Use the fully pinned file
for the tested setup; installing only the direct list lets pip select indirect
dependency versions again. The snapshot preserves the working analysis
environment's 54 package versions and adds Matplotlib 3.10.0 plus its dependencies
in a separate environment. It records a tested rebuild environment, not a
complete historical package inventory from the original November 2 run.

A clean temporary environment installed from this pinned file passed dependency
checks and both calculation test suites, reproduced all 13 saved analysis CSVs
byte for byte, and generated both figures. See the
[environment verification record](replication/groups_13_14_20261102_173631/environment-verification.json).
The existing project `.venv` was not modified during that check.

Check the two calculation functions without data files or network calls:

```bash
.venv/bin/python -B code/test_concentration.py
.venv/bin/python -B code/test_baseline_leader.py
```

Run all existing automated tests and check installed dependency compatibility:

```bash
make check
```

This includes calculation, plotting-input integrity, raw-input provenance, and
research-audit tests. Tests use synthetic inputs and mocked services; they do
not download data, call models, publish issues, or rebuild the saved analysis.
Matplotlib and the other pinned dependencies must be installed first. If Make
is unavailable, run the three commands under `check` in [Makefile](Makefile) directly, using
`.venv/bin/python` in place of `$(PYTHON)`. To verify the actual saved results,
follow the input verification, rebuild, and CSV comparisons in the replication
guide below.

These tests check HHI and baseline-leader calculations; they do not execute the
full analysis. Procurement processing uses the standard library, classification
uses EDSL, regressions use NumPy/pandas/statsmodels, and figures use
pandas/Matplotlib. Installing these packages does not download procurement data
or start model calls. Reproducing saved inputs requires no API key; new
classifier `--run` or `--estimate` operations separately require the Expected
Parrot credentials described in [code/README.md](code/README.md).

For saved results, continue with the
[replication guide](replication/groups_13_14_20261102_173631/README.md).
After downloading and extracting its input bundle, the final reproduction command is:

```bash
make reproduce OUTPUT=output/analysis_rebuild
```

It verifies the preserved inputs, runs the current pipeline through both figures,
and requires all 13 generated CSVs to match the archived reference files byte for
byte. It also requires `pre_period_test_years` and `joint_pre_period_tests` in
`regressions/summary.json` to match the archived values exactly, including F
statistics, p-values, and degrees of freedom. Machine-specific paths and other
summary metadata are excluded from that comparison.
Results from this command go to `output/analysis_rebuild/`, which must not already
exist. For another run, choose another new output directory. The Makefile's
default `OUTPUT` is `output/groups_13_14_final/`; because the repository already
includes the final PDF there, supply a fresh `OUTPUT` for a full rebuild.
This command uses saved inputs and labels without downloads or model calls.
Metadata timestamps and paths vary; figures are regenerated but are not compared
byte for byte. The historical source workflow remains in the replication guide.

To build the manuscript from the verified analysis, follow the
[paper setup and build instructions](paper/README.md) and run
`make paper OUTPUT=output/submission_rebuild`
from the repository root.

For a new analysis, follow the workflows below.

## Running the workflows

Run commands from the repository root after completing
[environment setup](#environment-setup).

To reproduce the final saved Group 13/14 results, follow the
[replication guide](replication/groups_13_14_20261102_173631/README.md) and run
`make reproduce OUTPUT=output/analysis_rebuild` with a fresh output directory.
The three-PSC pilot and exploratory parent-matching scripts
are retained as historical work and can be ignored for final-result reproduction
or a new expanded analysis. They are not prerequisites for those workflows.
Shared cleaning, outcome-calculation, and validation scripts, together with their
tests, remain part of the current expanded workflow.

### Historical pilot (optional)

For the fixed pilot, obtain the exact combined-PSC downloads, then rebuild the
four derived CSVs:

```bash
.venv/bin/python code/download_usaspending.py --fy 2017 2018 2019 2020 2021 2022 2023 2024 2025 --psc 1305 1310 1315 --agency awarding
.venv/bin/python code/run_pilot.py
```

The downloader contacts USAspending and reuses checked saved ZIPs. The pilot
runner runs the two calculation test suites, cleaning, validation, concentration,
leader shares, and panel merge. It replaces its four files in `data/derived/`;
it does not classify PSCs or estimate regressions.

### New expanded analyses

For a new Group 13/14 sample, save the October 2020 PSC workbook as described in
the [sample preparation guide](code/README.md#1-prepare-a-psc-sample), then extract
the sample and preview classification:

```bash
.venv/bin/python code/build_psc_inputs.py --groups 13 14 --output data/derived/new_groups_13_14.csv
.venv/bin/python code/classify_exposure.py --input data/derived/new_groups_13_14.csv
```

Preview does not create labels. Follow the
[classification and review steps](code/README.md#2-classify-suitability-and-record-reviews)
to run classification with `--run` on that same sample and record human decisions
in `data/derived/new_groups_13_14_human_decisions.csv`. Replace
`PATH_TO_NEW_CLASSIFICATION_RUN` below with the saved-run directory printed for
that successful classification. Then use a **new** output directory:

```bash
.venv/bin/python code/run_analysis.py --sample data/derived/new_groups_13_14.csv --model-labels PATH_TO_NEW_CLASSIFICATION_RUN/labels.csv --reviews data/derived/new_groups_13_14_human_decisions.csv --output-dir output/new_analysis_run --plot
```

Keep the classifier's `manifest.json` beside `labels.csv`. The runner checks that
the completed classification used the exact selected sample bytes before analysis.
It also verifies the label file against the classifier's recorded SHA-256;
changed or substituted labels stop the run before exposure preparation.
Use `--classification-manifest PATH_TO_MANIFEST` if it is stored separately.

Omit `--reviews` only when no Needs-review cases require resolution. Alternatively,
if you completed standalone binary preparation in the guide, supply
`--labels data/derived/new_reviewed_exposure.csv` instead of
`--model-labels`/`--reviews`.
Add `--download` to fetch/reuse the exact sample's procurement downloads; without
it, matching downloads and request records must already exist. The runner never
starts classification or makes human label decisions, and refuses an existing
output directory. `--plot` generates both figures in that run's `figures/`
directory after regression; the run is marked complete only after plotting
succeeds. Omit `--plot` for analysis without figures. To regenerate figures
separately:

```bash
.venv/bin/python code/plot_results.py --run-dir output/new_analysis_run
```

New runs record every raw ZIP's SHA-256, size, request-record fingerprint, and
retrieval time when known in `run_manifest.json`. New downloads record retrieval
times in UTC; historical files without recorded times retain `null`.

The plotter requires the panel, exposure-label, and coefficient CSV SHA-256
fingerprints to match those saved during regression. Changed files stop plotting
before figures are written, even when sample dimensions and exposure-group
counts are unchanged.
For historical outputs lacking coefficient fingerprints, follow the verified
archive workflow in the replication guide.

See [code/README.md](code/README.md) for every script, input requirements,
execution order, regression details, and failure behavior.

## Repository structure

| Location | Contents |
|---|---|
| [code/](code/README.md) | Acquisition, classification, cleaning, analysis, plotting, manuscript exports, identifier audits, and automated tests. |
| [data/raw/](data/raw/README.md) | Saved USAspending ZIPs/request records, PSC catalog, and background material; data ignored by Git. |
| [data/derived/](data/derived/README.md) | Pilot outputs, sample definitions, human decisions, and saved classification runs; data ignored by Git. |
| [output/](output/README.md) | Expanded analysis runs, regression results, figures, and exploratory parent reports. |
| [replication/](replication/groups_13_14_20261102_173631/README.md) | Release download/rebuild instructions, trusted input fingerprints, and the saved-result verification record. |
| [paper/](paper/README.md) | Quarto manuscript, bibliography, generated-result inclusion commands, and paper build instructions. |
| [Final Paper.pdf](Final%20Paper.pdf) and [AI_DISCLOSURE.txt](AI_DISCLOSURE.txt) | Final paper and separate AI disclosure for submission. |
| [Makefile](Makefile) | Entry points for dependency/tests checks, analysis reproduction, and the full paper build. |
| [tools/research-audit/](tools/research-audit/README.md) | Optional reproducibility review tool; its tests also run during `make check`. |

## Working practices

Keep `main` usable, make small coherent commits, and record consequential tasks
and decisions in GitHub issues. Preserve original downloads and model outputs;
record human decisions in separate input files. Never commit passwords, API
keys, restricted data, or personally identifiable information. Update the
READMEs when code behavior or reproduction steps change.

## Paper outline

[Google Docs outline](https://docs.google.com/document/d/1nwOk9izx_HROC2wguDIaehclQkI1D8yZ4E9OECGE9R4/edit?usp=sharing)
