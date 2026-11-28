# U.S. defense procurement concentration after the invasion of Ukraine

This project studies whether Department of Defense (DoD) procurement concentration
changed differently after February 2022 across product categories with different
pre-invasion suitability for Ukraine's military needs. The code downloads
USAspending contract transactions, builds recipient-level concentration measures,
prepares suitability labels, estimates annual exposure-by-year regressions, and
plots the saved results.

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
[output/README.md](output/README.md). These run directories were untracked when
this documentation was updated. Raw data, derived data, and classification runs
are ignored by Git except for their READMEs. The completed expanded run's exact
inputs and reference CSVs/JSON records are distributed separately as a release
asset; a clone alone does not include them.

## Reproduce the saved Group 13/14 results

Download the named input ZIP from the
[replication release](https://github.com/alexandershen20/fa26-1433-alexshen/releases/tag/replication-groups-13-14-20261102),
then follow the [download, verification, and rebuild commands](replication/groups_13_14_20261102_173631/README.md).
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

## Running the workflows

Run commands from the repository root. The project documents Python 3.12 and
pins direct dependencies in [requirements.txt](requirements.txt). Procurement
processing uses the standard library; classification additionally uses EDSL,
regressions use NumPy/pandas/statsmodels, and plotting uses pandas/Matplotlib.
The examples assume a prepared `.venv` with the needed dependencies.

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

For an expanded sample, prepare a sample CSV and labels first. Then use a **new**
output directory:

```bash
.venv/bin/python code/run_analysis.py --sample data/derived/groups_13_14.csv --model-labels PATH_TO_CLASSIFICATION_RUN/labels.csv --reviews data/derived/groups_13_14_human_decisions.csv --output-dir output/new_analysis_run
```

Replace the classification path with the selected saved run. Alternatively,
supply `--labels BINARY_EXPOSURE.csv` instead of `--model-labels`/`--reviews`.
Add `--download` to fetch/reuse the exact sample's procurement downloads; without
it, matching downloads and request records must already exist. The runner never
starts classification or makes human label decisions, and refuses an existing
output directory. Figures are a separate step:

```bash
.venv/bin/python code/plot_results.py --run-dir output/new_analysis_run
```

See [code/README.md](code/README.md) for every script, input requirements,
execution order, regression details, and failure behavior.

## Repository structure

| Location | Contents |
|---|---|
| [code/](code/README.md) | Acquisition, classification, cleaning, analysis, plotting, identifier audits, and two calculation test suites. |
| [data/raw/](data/raw/README.md) | Saved USAspending ZIPs/request records, PSC catalog, and background material; data ignored by Git. |
| [data/derived/](data/derived/README.md) | Pilot outputs, sample definitions, human decisions, and saved classification runs; data ignored by Git. |
| [output/](output/README.md) | Expanded analysis runs, regression results, figures, and exploratory parent reports. |
| [replication/](replication/groups_13_14_20261102_173631/README.md) | Release download/rebuild instructions, trusted input fingerprints, and the saved-result verification record. |
| [paper/](paper/README.md) | Directory reserved for paper sources and drafts. |
| `.github/ISSUE_TEMPLATE/` | Meeting-preparation and project-decision templates. |
| `git-practice.md` | Git practice notes, separate from the analysis. |

## Working practices

Keep `main` usable, make small coherent commits, and record consequential tasks
and decisions in GitHub issues. Preserve original downloads and model outputs;
record human decisions in separate input files. Never commit passwords, API
keys, restricted data, or personally identifiable information. Update the
READMEs when code behavior or reproduction steps change.

## Paper outline

[Google Docs outline](https://docs.google.com/document/d/1nwOk9izx_HROC2wguDIaehclQkI1D8yZ4E9OECGE9R4/edit?usp=sharing)
