# Code

The original pilot covers FY2017–2025, PSCs 1305/1310/1315, and awarding-agency
DoD. Scripts also accept separate paths for expanded samples. Procurement
processing uses the standard library; EDSL, NumPy, pandas, and statsmodels
versions are recorded in `requirements.txt`. Use Python 3.12 in `.venv`.

Commands below require separate execution approval. The expanded analysis
workflow remains execution-unverified. The revised two-question classifier
has completed the 38-PSC Group 13/14 classification run.

## Scripts

| Script | Purpose |
|---|---|
| `download_usaspending.py` | Download unchanged transaction ZIPs for explicit fiscal years, PSCs, and agency definition; reuse completed downloads. |
| `audit_parents.py` | Audit parent identifiers; use `--recipient` to audit recipient UEIs, names, and CAGE codes instead. Neither mode merges suppliers. |
| `clean_usaspending.py` | Sum positive prime-contract obligations by recipient UEI, PSC, and fiscal year. |
| `validate_cleaning.py` | Check unique aggregate keys, positive amounts, and exact agreement with raw positive-obligation totals by PSC/fiscal year. |
| `calculate_concentration.py` | Calculate recipient-level HHI, supplier counts, and total positive obligations. |
| `test_concentration.py` | Test the HHI function against known answers, scaling invariance, and an empty group. |
| `calculate_baseline_leader.py` | Select each PSC's leader from pooled FY2017–2021 positive obligations and track its fixed annual procurement share. |
| `test_baseline_leader.py` | Test baseline selection, fixed leaders, annual shares, undefined shares, and exact ties. |
| `build_outcome_panel.py` | Join concentration and baseline-leader outcomes using unique, matching PSC/fiscal-year keys. |
| `run_pilot.py` | Run the tests and rebuild all four derived CSVs from saved pilot downloads, stopping on failure. |
| `build_psc_inputs.py` | Extract active catalog entries by `--psc`, `--groups`, or `--all`; supports `--source` and `--output`. |
| `classify_exposure.py` | Preview or explicitly run the three-category EDSL suitability survey; supports `--input`, `--prompt`, and `--runs-dir`. |
| `prepare_exposure.py` | Apply separately recorded human decisions and export binary exposure while preserving model labels. |
| `run_regressions.py` | Estimate both annual outcome models with PSC/FY effects, FY2021 reference, PSC-clustered inference, and a joint pre-period test. |
| `run_analysis.py` | Prepare exposure from recorded decisions, or read existing binary labels; run tests, cleaning, validation, outcomes, and regressions from saved downloads. |
| `build_parent_candidates.py` | Generate exploratory OR-link candidates from full saved downloads; does not merge suppliers. |
| `group_parent_review.py` | Group the existing parent-review rows into candidate groups; does not establish historical ownership or change outcomes. |

## Execution order

Obtain the raw pilot downloads first, if they are not already saved:

```bash
.venv/bin/python code/download_usaspending.py --fy 2017 2018 2019 2020 2021 2022 2023 2024 2025 --psc 1305 1310 1315 --agency awarding
```

The identifier audit is separate from the runner. To reproduce the recipient
audit used for this pilot:

```bash
.venv/bin/python code/audit_parents.py --fy 2017 2018 2019 2020 2021 2022 2023 2024 2025 --psc 1305 1310 1315 --agency awarding --recipient
```

Then rebuild the outcome panel:

```bash
.venv/bin/python code/run_pilot.py
```

The runner executes:

1. HHI tests.
2. Baseline-leader tests.
3. Cleaning.
4. Cleaning validation.
5. Concentration calculation.
6. Baseline-leader calculation.
7. Outcome-panel merge.

It replaces `recipient_psc_fy.csv`, `psc_fy_concentration.csv`,
`baseline_leader_share.csv`, and `outcome_panel.csv` in `data/derived/`.
Raw downloads are unchanged. Individual script docstrings provide their
standalone commands. Without `--recipient`, the identifier audit regenerates
`output/parent_review_candidates.csv`; that parent review is not used to merge
suppliers in the current pilot.

## Expanded workflow

Preparation is separate from analysis because downloads, paid calls, and human
decisions require explicit action. Examples below illustrate Groups 13/14;
the scripts do not hardcode those groups as the analysis sample.

### 1. Prepare the sample

```bash
.venv/bin/python code/build_psc_inputs.py --groups 13 14 --output data/derived/groups_13_14.csv
```

Alternatively select `--psc 1305 1310` or `--all`. The source reader expects
the saved October 2020 workbook layout and selects entries active on October
30, 2020. It requires titles and full descriptions, rejects duplicate active
codes and missing requested codes/groups, and never overwrites an existing CSV.

### 2. Classify and review

```bash
.venv/bin/python code/classify_exposure.py --input data/derived/groups_13_14.csv
```

This is a local preview only. Adding `--run` makes potentially paid calls through
Expected Parrot using `.env`; `--estimate` requests pricing without model calls.
Each PSC receives multiple-choice suitability and free-text justification using
the shared prompt. Settings and inputs determine a hashed run directory under
`data/derived/exposure_runs/`, or a supplied `--runs-dir`.

`labels.csv` has `psc,suitability,justification`, with High suitability, Low
suitability, or Needs review. Completed identical batches are reused; expanding
a batch does not automatically reuse individual answers from a different batch.
Incomplete runs stop for inspection rather than automatically resubmitting.
Prompts, inputs, settings, raw results, cache, and timestamps remain saved.

Record human decisions in a separate CSV with the same three columns. Include
only reviewed codes, a High/Low suitability decision, and a nonempty justification.
Never edit model outputs. All Needs-review cases require resolution; decisions
may also override high/low model labels. Random-sample human validation and
agreement measurement remain a separate exercise, not implemented by this step.

The analysis runner can apply these recorded decisions automatically with
`--model-labels` and `--reviews`; no separate preparation command is required.
`prepare_exposure.py` remains available for standalone export with `--labels`,
optional `--reviews`, and `--output`. Omit reviews only if no cases need resolution.
High maps to 1, low to 0. Output keeps model/final suitability and both
justifications. Unreviewed model high/low labels are not independently validated.
The script refuses unresolved cases and existing outputs; it never drops PSCs.

### 3. Obtain the saved procurement downloads

Either add `--download` to the master command below, or use
`download_usaspending.py` separately with `--psc` containing exactly the full code list
from the sample CSV, all selected `--fy` years, and the chosen `--agency`.
Do not replace the list with group headings or combine overlapping pilot and
expanded ZIPs. `--raw-dir` optionally selects a separate raw-data root.
The downloader and analysis runner use the same per-year folder naming scheme.
Retain both `download.zip` and `request.json` for every year.

### 4. Generate results

```bash
.venv/bin/python code/run_analysis.py --sample data/derived/groups_13_14.csv --model-labels PATH_TO_RUN/labels.csv --reviews data/derived/groups_13_14_human_decisions.csv --output-dir output/groups_13_14
```

Add `--download` to fetch missing USAspending data as part of the same run.
It uses the sample CSV's exact PSC list, selected years, agency, and raw-data root,
reuses completed downloads after ZIP checks, and validates saved requests before
cleaning. Tests run before downloading. Without the flag, saved downloads must
already exist and the master workflow makes no network requests.

Replace `PATH_TO_RUN` with the selected saved classification run directory.
Alternatively, use `--labels` with an already-prepared binary CSV instead of
`--model-labels`/`--reviews`. The runner checks unique PSCs, recorded decisions,
exact label coverage, and both exposure groups before generating files. Saved
download requests are checked before cleaning (after downloading when requested).
In model-label mode its first stage creates binary exposure
from snapshots of the model labels and human decisions, preserving both sources.
Unresolved Needs-review cases stop the run. It passes consistent PSCs,
years, agency, and paths to each stage. Defaults are FY2017–2025 and awarding
DoD; `--fy`, `--agency`, and `--raw-dir` are configurable. Years must be consecutive
and include FY2017–2022 to support the fixed baseline and regression specification.

After full-sample cleaning validates, the approved analysis rule retains only
PSCs with positive procurement in every baseline year, FY2017–2021. This rule
was agreed after inspecting initial coverage. It does not use post-invasion
spending or concentration to decide inclusion. `sample_coverage.csv` lists all
requested PSCs, an inclusion indicator, and missing baseline years.

The full sample, labels, and `recipient_psc_fy.csv` remain unchanged. Separate
`analysis_sample.csv`, `analysis_exposure.csv`, and `analysis_recipient_psc_fy.csv`
contain only eligible PSCs. Concentration, leader shares, the outcome panel, and
regressions use that subset. Both exposure groups must still be present. No
further categories are silently dropped or undefined outcomes filled.

The new output directory contains the outcome CSVs, sample/label snapshots,
the human-decision snapshot when supplied, `reviewed_exposure.csv`,
`run_manifest.json`, and `regressions/coefficients.csv` plus `summary.json`.
The manifest records completion or the failed step. Partial runs remain saved;
inspect them and select a new output directory before rerunning.

No eligible categories or loss of either exposure group stops the workflow.
Exact baseline ties still stop leader calculation. Missing outcomes,
unidentified models, or singular pre-period inference stop regression.
Do not change labels, drop categories, or fill undefined values merely to make
a regression run. Comparison credibility and small-cluster inference remain
research considerations even when computation succeeds.

## Standalone path options

| Script | Path options |
|---|---|
| Downloader | `--raw-dir` |
| Cleaner | `--raw-dir`, `--output` |
| Cleaning validation | `--raw-dir`, `--input` |
| HHI and baseline-leader calculations | `--input`, `--output` |
| Outcome-panel merge | `--concentration`, `--leaders`, `--output` |
| Regression | `--panel`, `--labels`, `--output-dir` |

Standalone outcome scripts retain their pilot defaults and can replace generated
output CSVs. The expanded runner supplies separate paths and requires a new run
directory. Neither runner starts classification or parent matching.
Only `run_analysis.py --download` starts downloads; the default remains offline.

## Rebuild the paper figures

Use a completed expanded analysis run directory:

```bash
.venv/bin/python code/plot_results.py --run-dir output/groups_13_14_20261102_173631
```

The script connects the annual point estimates in `event_study_coefficients.png`
and shows the saved 95% confidence intervals with lighter bars.
It joins the saved outcome panel to the analysis
exposure labels and plots equal-weight PSC group averages through FY2021 in
`pre_invasion_trends.png`. Both figures cover recipient HHI and baseline leader
share. The PNGs are written to the run's `figures/` subdirectory by default and
can be regenerated there. Use `--output-dir` to write them elsewhere.
