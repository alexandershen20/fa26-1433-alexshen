# Code

Run commands from the repository root using the project's Python environment.
Follow [environment setup in the main README](../README.md#environment-setup)
to create `.venv` with Python 3.12.15 and install the fully pinned
[requirements-lock.txt](../requirements-lock.txt). The short
[requirements.txt](../requirements.txt) lists direct dependencies. Acquisition, catalog extraction,
cleaning, outcome construction, exposure preparation, audits, and tests use the
standard library. Classification uses EDSL (and its `python-dotenv` dependency),
regression uses NumPy/pandas/statsmodels, and plotting uses pandas/Matplotlib.
No script installs dependencies.

## Current workflow and historical work

For the final saved Group 13/14 results, follow the
[replication guide](../replication/groups_13_14_20261102_173631/README.md) and run
`make reproduce OUTPUT=output/analysis_rebuild` with a fresh output directory.
For the complete cleaning-to-paper workflow, follow [paper/README.md](../paper/README.md)
and run `make paper OUTPUT=output/submission_rebuild` after setup.
For a new expanded analysis, follow steps 1–3 and 5 below;
skip the historical pilot in step 4.

`run_pilot.py`, `audit_parents.py`, `build_parent_candidates.py`, and
`group_parent_review.py` are retained to document the project's pilot and
exploratory work. They can be ignored when reproducing the final results or
running a new expanded analysis; neither workflow requires their outputs.
The parent reports do not enter the recipient-level concentration measures.

The cleaning, validation, concentration, baseline-leader, and outcome-panel
scripts are shared with the current expanded workflow and remain in use.
Their calculation tests also remain part of the current checks.

## Script inventory

| Script | What it does |
|---|---|
| `download_usaspending.py` | Request DoD prime-contract transaction downloads for explicit years, PSCs, and awarding/funding agency; save and check ZIPs and reuse completed files. |
| `raw_paths.py` | Share raw-download folder naming across downloading and readers; use a PSC-list SHA-256 when the historical name would exceed 255 bytes. |
| `analysis_settings.py` | Define baseline years once for sample eligibility, fixed-leader selection, required-year checks, and run metadata. |
| `build_psc_inputs.py` | Extract selected active PSC entries from the saved October 2020 catalog into `psc,title,definition`. |
| `classify_exposure.py` | Preview, price, or explicitly run a two-question EDSL suitability survey, preserving versioned inputs and results. |
| `classification_provenance.py` | Verify label-output fingerprints for classifier reuse and analysis preparation. |
| `prepare_exposure.py` | Apply recorded human decisions to model labels and write binary exposure with both sources' justifications. |
| `clean_usaspending.py` | Validate prime transactions and sum positive obligations by recipient UEI, PSC, and fiscal year. |
| `validate_cleaning.py` | Check aggregate keys/amounts and independently reconcile recipient/PSC/year and PSC/year positive-obligation totals to the raw transactions. |
| `calculate_concentration.py` | Calculate recipient HHI, supplier count, and total positive obligations. |
| `calculate_baseline_leader.py` | Select each PSC's fixed FY2017–2021 recipient leader and calculate its annual share. |
| `build_outcome_panel.py` | Join the two outcome files on unique, matching PSC/year keys, preserving their values. |
| `run_regressions.py` | Fit separate annual exposure-by-year OLS models for HHI and leader share; save coefficients, inference, and model metadata. |
| `plot_results.py` | Plot saved coefficients/intervals and pre-invasion exposure-group means from an expanded run. |
| `run_pilot.py` | Historical, optional: rebuild the fixed three-PSC pilot from saved downloads, running tests first. Not needed for final-result reproduction or expanded runs. |
| `run_analysis.py` | Orchestrate label preparation, tests, optional downloads, cleaning, validation, baseline eligibility, outcomes, and regressions; add `--plot` to generate both figures in the same run. |
| `verify_replication_inputs.py` | Check an extracted release bundle's listed file sizes and SHA-256 fingerprints against a separately supplied manifest; no network requests or analysis execution. |
| `compare_replication_outputs.py` | Compare exactly 13 manifest-listed CSVs byte for byte and require the summary's pre-period test years and joint-test results to match; ignore unrelated metadata and files. Called by `make reproduce` and before manuscript export in `make paper-files` / `make paper-render`. |
| `audit_parents.py` | Historical exploration, optional: inspect parent identifiers and export review candidates, or print a recipient-identifier audit with `--recipient`. |
| `build_parent_candidates.py` | Historical exploration, optional: propose exact identifier/normalized-name links from raw recipient/parent profiles for review. |
| `group_parent_review.py` | Historical exploration, optional: add candidate groups to the existing parent-review CSV while preserving its rows and columns. |
| `test_concentration.py` | Test known HHI values, scaling invariance, and an empty group. |
| `test_baseline_leader.py` | Test pooled leader selection, separate PSCs, fixed leaders, zero/undefined annual shares, and exact ties. |
| `test_plot_results.py` | Test relocated runs, changed outcomes, swapped labels with unchanged group counts, substituted coefficients with the same keys, and missing fingerprints using synthetic files. |
| `test_raw_provenance.py` | Test retrieval timestamps, historical unknown dates, reused downloads, ZIP replacement detection, and per-run fingerprints using synthetic ZIPs and mocked network responses. |

## 1. Prepare a PSC sample

To reproduce the existing completed Group 13/14 results, use the
[preserved input bundle and archived source](../replication/groups_13_14_20261102_173631/README.md)
instead of extracting or classifying a new sample. The following preparation
steps describe creating new inputs, which need not match the saved results.

Save the October 2020 workbook at `data/raw/psc_october_2020.xlsx`, or supply
`--source`. The extractor expects sheet `PSC as of 10-30-2020` and its specific
A:H headers; it is not a general spreadsheet importer. For example:

```bash
.venv/bin/python code/build_psc_inputs.py --groups 13 14 --output data/derived/new_groups_13_14.csv
```

Choose exactly one selection mode: `--groups 13 14`, `--psc 1305 1310`, or
`--all`. Entries must be active on October 30, 2020. Two-character group headings
are excluded, duplicate active codes and missing requested codes/groups are
rejected, and titles/full descriptions must be present. `definition` combines
the full description with nonempty Includes, Excludes, and Notes fields.
The script prints the source SHA-256 and refuses an existing output. Its default
output is `data/derived/psc_classification_inputs.csv`.

## 2. Classify suitability and record reviews

Preview the workload without network access, credential reads, or file writes:

```bash
.venv/bin/python code/classify_exposure.py --input data/derived/new_groups_13_14.csv
```

The classifier requires the exact CSV headers `psc,title,definition`, unique
four-character uppercase PSCs, and nonempty fields. Even preview requires EDSL
package metadata to be installed, although it does not import EDSL itself.
`--prompt` selects another rubric; the default is
[prompts/classify_exposure.md](prompts/classify_exposure.md).

Add `--estimate` to contact Expected Parrot for a price estimate without running
classification, or `--run` to make potentially paid hosted model calls. Both
API modes read `EXPECTED_PARROT_API_KEY` from the repository-root `.env`;
completed-run reuse does not read credentials. The configured model is
`gpt-5.6-sol` through service `openai`, with low reasoning effort, `max_tokens=2048`,
and temperature 1. Each PSC gets one multiple-choice suitability question and
one free-text justification question, with one iteration and concurrency 1.

The rubric asks for prospective military suitability before February 2022,
using the PSC description rather than subsequent transfers or procurement
outcomes. Labels are `High suitability`, `Low suitability`, or `Needs review`.
The code checks permitted labels, nonempty justifications, and exact PSC coverage;
it does not fact-check the justification or verify the model's historical reasoning.

Saved runs default to `data/derived/exposure_runs/<hash>/`; use `--runs-dir` for
another root. The hash includes input/prompt bytes, model/question settings,
and EDSL version. The script hash and source paths are recorded separately.
Completed matching runs are validated and reused without API calls. Incomplete
runs stop for inspection; responses from a different batch are not automatically
reused. A run saves `inputs.csv`, `prompt.md`, `manifest.json`, `cache.json`, and,
when produced successfully, `results.json` and `labels.csv`.
New completed manifests record `outputs.labels.sha256` and `outputs.labels.bytes`.
Reusing classifications checks the saved label bytes against that fingerprint
before accepting them, without network access. Changed labels or a missing output
fingerprint stop reuse; the script does not add a hash to previously unverified
labels. Restore the original fingerprinted run, or explicitly classify into a new
`--runs-dir` (which may incur model costs). Keep human changes in separate reviews.
In the commands below, replace `PATH_TO_NEW_CLASSIFICATION_RUN` with the
saved-run directory printed for this `new_groups_13_14.csv` input after a
successful `--run`. Preview alone does not produce labels.

Record human decisions in a separate CSV with required columns
`psc,suitability,justification`. Review rows may cover any subset of the model
PSCs, including overrides of High/Low labels. They must use High or Low
suitability and a nonempty justification. Every Needs-review case must have a
decision. The preparation code does not select reviewers, conduct a random
validation sample, measure agreement, or verify that a human authored a row.
For this new sample, save those decisions separately as
`data/derived/new_groups_13_14_human_decisions.csv`, using PSCs from the new
sample and its corresponding model labels.

For standalone binary preparation:

```bash
.venv/bin/python code/prepare_exposure.py --labels PATH_TO_NEW_CLASSIFICATION_RUN/labels.csv --reviews data/derived/new_groups_13_14_human_decisions.csv --output data/derived/new_reviewed_exposure.csv
```

Omit `--reviews` only when no Needs-review cases require resolution. High maps
to 1 and Low to 0. Output columns are `psc,exposed,model_suitability,final_suitability,
model_justification,review_justification`. Unreviewed High/Low model labels are
retained. Original files stay unchanged; an existing output is refused.
The expanded runner can perform this export within its own directory instead.
Older saved binary classifier runs are not interchangeable with the current
three-category model-label format.

## 3. Download procurement transactions

For the original pilot:

```bash
.venv/bin/python code/download_usaspending.py --fy 2017 2018 2019 2020 2021 2022 2023 2024 2025 --psc 1305 1310 1315 --agency awarding
```

For an expanded sample, pass **all exact four-character codes** in the sample
CSV after `--psc`, rather than the two-character group prefixes. `--agency`
chooses awarding or funding DoD; `--raw-dir` changes the storage root.

The downloader requests award types A/B/C/D with fiscal-year `action_date`
bounds and no obligation-sign filter. It processes years sequentially and saves
`download.zip` plus `request.json` in folders named
`fyYEAR_AGENCY_SORTED-PSC-LIST`. If that name would exceed 255 bytes, the
shared path function uses `fyYEAR_AGENCY_psc-sha256-DIGEST`, where `DIGEST` is
the full SHA-256 of the sorted, deduplicated, hyphen-joined PSC list. Shorter
names, including the archived release folders, stay unchanged. The full PSC
list remains in `request.json`. Existing request payloads must match.
ZIP checks require at least one CSV and test archive integrity; they do not
validate transaction coverage. Existing valid ZIPs are reused. Interrupted
transfers restart into `download.zip.part`, rather than resuming from a byte offset.
Failures stop the script, and a saved job record is reused on the next attempt.
An existing ZIP without `request.json` stops execution before any network call
or new job record is created. Restore that ZIP's original matching request record,
or fetch a new extract with `--raw-dir` pointing to a separate directory.

Newly saved ZIPs get an `archive` entry in `request.json` with `sha256`, `bytes`,
`retrieved_at_utc`, and `fingerprinted_at_utc`. Reuse preserves a recorded
retrieval time and rejects bytes that differ from a recorded fingerprint.
Historical files get a current fingerprint but keep retrieval time `null` when
it was never recorded. Fingerprint time is not substituted for retrieval time.

### Recover a failed download job

If USAspending reports `Download job: failed`, an ordinary retry polls the same
saved job. To request a fresh extract for that year:

1. Locate the exact `request.json` path printed in the error. Confirm that
   `download.zip` is absent in that folder. If a completed ZIP exists, keep its
   request record with it and investigate the inconsistency instead.
2. Move only that failed year's `request.json` to an unused backup name in the
   same folder, such as `request.failed-1.json`. Keep the backup for provenance;
   choose a different name if that backup already exists. Leave every completed
   year's ZIP and `request.json` together and unchanged.
3. Rerun the same `download_usaspending.py` command, including its original
   years, exact PSC list, agency, and `--raw-dir` when used. The missing active
   record starts a new job for the failed year; completed years are reused.
   Any `download.zip.part` is replaced when the new transfer begins.

This procedure also applies to the short hashed folder names used for large
samples; use the error's path rather than reconstructing it. If the failure came
from `run_analysis.py --download`, rerun that analysis command with a new
`--output-dir` after moving the failed record aside. The partial analysis output
remains available for inspection, and completed raw downloads are still reused.

The cleaner reads only CSV members whose names contain `PrimeTransactions`;
it ignores subaward CSVs. Keep combined-PSC downloads separate from overlapping
single-PSC or alternate-agency extracts. Source data can change between live
downloads, so preserve the original ZIPs for exact replication.

## 4. Historical pilot (optional)

This section preserves the original three-PSC workflow for reference. Skip it
for final-result reproduction or a new expanded analysis; proceed directly to
step 5 for a new expanded run. Running the pilot is not a setup or validation
requirement for the current workflow.

With the pilot's exact saved downloads present:

```bash
.venv/bin/python code/run_pilot.py
```

This runner hardcodes FY2017–2025, PSCs 1305/1310/1315, and awarding DoD. It runs,
in order: HHI tests, baseline-leader tests, cleaning, cleaning validation,
concentration, leader shares, and outcome-panel merge. It uses the same Python
interpreter for every subprocess and stops at the first failure. It replaces
four CSVs in `data/derived/`; earlier steps may already have replaced files if
a later step fails. It does not download, classify, filter baseline eligibility,
run parent matching, estimate regressions, or plot figures.

## 5. Run an expanded sample

The sample needs only a unique uppercase four-character `psc` column; extra
columns such as title/definition are preserved in its snapshot. Supply either:

- `--labels BINARY.csv`, requiring the exact sample's PSCs and `exposed` values
  of 0/1; or
- `--model-labels MODEL.csv` and optional `--reviews HUMAN.csv`, applying the
  preparation rules above. `--reviews` cannot be used with binary `--labels`.

Both exposure groups must exist before processing. For example, using prepared
local input files and a new destination:

```bash
.venv/bin/python code/run_analysis.py --sample data/derived/new_groups_13_14.csv --model-labels PATH_TO_NEW_CLASSIFICATION_RUN/labels.csv --reviews data/derived/new_groups_13_14_human_decisions.csv --output-dir output/new_analysis_run --plot
```

With `--model-labels`, the runner requires a completed classifier `manifest.json`
beside the labels and compares its `input_sha256` to the exact selected sample
bytes before preparing exposure, downloading, or creating outputs. Changed titles,
definitions, formatting, or row order require the original matching sample or a
matching classification run, even if PSC codes are unchanged. If the manifest
is stored separately, supply `--classification-manifest PATH_TO_MANIFEST`.
The manifest is copied to `classification_manifest.json` in the analysis output
and recorded among the run's input paths/hashes. Separately prepared binary
inputs supplied with `--labels` do not require a classifier manifest.
The runner also requires the selected model-label file to match
`outputs.labels.sha256` before preparing exposure. A valid sample fingerprint
alone does not establish that the supplied labels belong to that run.

For the historical release, which predates classifier output fingerprints,
`make reproduce` additionally supplies `--replication-manifest` with the committed
bundle inventory. The runner verifies the bundle's file hashes and requires the
selected sample, labels, and classifier manifest to be listed there before
accepting the historical labels. It preserves a copy of that inventory as
`replication_manifest.json`. Use the [replication guide](../replication/groups_13_14_20261102_173631/README.md)
for this workflow; archived manifests are not rewritten to add fingerprints.

Use the classification directory and human decisions from step 2 for the sample
created in step 1. If you already ran standalone binary preparation, replace
`--model-labels` and `--reviews` with
`--labels data/derived/new_reviewed_exposure.csv`. Defaults are
FY2017–2025, awarding DoD, and `data/raw/usaspending`. `--fy`, `--agency`, and
`--raw-dir` are configurable; years must be consecutive and include FY2017–2022.
The leader baseline remains FY2017–2021 and the regression reference remains
FY2021 regardless of the selected range.
The baseline is defined once as `BASELINE_YEARS` in `analysis_settings.py`.
Eligibility and leader selection read that setting; the runner requires those
years and records both `baseline_years` and a derived eligibility description
in the run manifest. `REFERENCE_YEAR` and `TRANSITION_YEAR` in the same settings
file separately define the regression reference and transition years. The runner's
required years, regression validation, omitted interaction, joint pre-period test
cutoff, and saved regression summary all use these shared values. Their defaults
remain FY2021 and FY2022. The manuscript exporter requires the archived
FY2017–2025 specification and rejects other reference or transition years.

Without `--download`, exact-sample ZIPs and matching request records must already
exist and are checked before the run directory is created. With `--download`,
the runner downloads/reuses files after the two test suites, then checks request
payloads before cleaning. It never calls the classifier.

After input validation, execution proceeds as follows:

1. Snapshot the sample and label sources; prepare binary exposure first when
   model labels were supplied.
2. Run both calculation test suites and, if requested, the downloader.
3. Clean the full sample and reconcile its positive-obligation totals.
4. Retain PSCs with a cleaned positive-obligation record in every FY2017–2021
   baseline year. Write `sample_coverage.csv` for all requested PSCs.
5. Create separate `analysis_sample.csv`, `analysis_exposure.csv`, and
   `analysis_recipient_psc_fy.csv` for eligible PSCs, requiring both exposure groups.
6. Calculate concentration and leader shares on the eligible sample, merge the
   panel, and estimate the two regressions.
7. With `--plot`, call `plot_results.py --run-dir` using this same output
   directory, after regression succeeds. Both PNGs go to its `figures/` folder.
   Omit the flag to stop after regression without requiring Matplotlib.

Eligibility uses baseline procurement coverage, not post-2021 outcomes. The
full sample, labels, and cleaned recipient file remain available. It is not a
comparison-selection or causal-validity check. No eligible PSCs, loss of an
exposure group, exact leader ties, or undefined regression outcomes stop the run.

The destination must not exist. Failures inside the execution loop preserve
partial results and write `status: incomplete`, `current_step`, and
`completed_steps` in `run_manifest.json`; successful execution writes
`status: complete`. The manifest also records input paths/hashes, Python version,
years, PSCs, agency, eligibility settings, and `plot_requested`. A plotting
failure leaves the run incomplete with `current_step: plot_results.py`, even
when regression already succeeded; without `--plot`, regression remains the
last step. Preflight failures do not produce
a run manifest. There is no automatic analysis-run resume or cleanup; inspect
the partial directory and choose a new destination for another attempt.
See [output/README.md](../output/README.md) for the output inventory.

The manifest's `raw_inputs` list records each actual ZIP's path, SHA-256, byte
count, retrieval time when recorded, and request-record path/hash. Offline runs
hash saved ZIPs without modifying them; `--download` runs record the files after
the downloader completes. Historical retrieval times remain `null`. A ZIP that
differs from an existing recorded SHA-256 stops processing.

## Measurement and validation

The cleaner checks missing/duplicate transaction keys across all selected ZIPs,
12-character uppercase alphanumeric recipient UEIs, selected PSCs, exact
`YYYY-MM-DD` action dates within the requested FY, and finite obligation amounts.
These checks occur even for transactions excluded by the positive-only rule.
It sums positive values with `Decimal` and validates all input before opening
its output. It does not verify UEI registration or independently re-audit agency
membership; the agency restriction comes from the download request.
Before reading transactions or writing output, the cleaner rejects a custom
`--output` that refers to any selected raw ZIP, including symlinks and hard links.
Choose a separate CSV path; existing derived CSVs may still be replaced.

`validate_cleaning.py` independently sums raw positive obligations by recipient
UEI/PSC/year and PSC/year and requires exact Decimal equality with cleaned
totals, unique aggregate keys, and positive amounts. It reports the first
mismatched recipient key, including raw and cleaned amounts, so transfers of
dollars between recipients fail even when PSC/year totals match. It does not
repeat the full cleaner audit.

HHI is `sum(recipient_amount ** 2) / total_amount ** 2`. Supplier count includes
only recipients with positive amounts. The leader is the recipient with the
largest pooled FY2017–2021 positive obligations in its PSC, held fixed across
all output years. A leader with no annual procurement has share zero when the
PSC total is positive; with a zero PSC total the share is blank. A missing or
tied baseline leader stops calculation. Outcome files include all requested
PSC/year combinations; the merged panel preserves blanks rather than imputing.

The two calculation test scripts exercise the calculation functions on synthetic values.
They are not end-to-end tests of downloading, classification, sample selection,
regression, plotting, or ownership matching.

## Regression specification

Standalone estimation accepts `--panel`, required `--labels`, and `--output-dir`:

```bash
.venv/bin/python code/run_regressions.py --panel PATH_TO_RUN/outcome_panel.csv --labels PATH_TO_RUN/analysis_exposure.csv --output-dir output/new_regression_run
```

For each of `recipient_hhi` and `baseline_leader_procurement_share`, the model is:

```text
y[p,t] = PSC_effect[p] + FY_effect[t]
         + sum(beta[k] * exposed[p] * 1[t=k], k != 2021) + error[p,t]
```

OLS weights each PSC/year equally. PSC effects absorb the exposure main effect;
FY2021 is the omitted interaction, and FY2022 is an estimated transition year.
Coefficients measure changes in the high-minus-low exposure gap relative to
FY2021, on the original 0–1 outcome scale. No single pooled post-period treatment
effect, additional covariates, or procurement-dollar weights are estimated.

Standard errors cluster by PSC with finite-sample and degrees-of-freedom
corrections; 95% intervals use t inference with `G-1` degrees of freedom.
The joint F test covers all observed pre-2022 interactions except FY2021
(FY2017–2020 under the defaults). The code requires unique keys, exact label
coverage, both groups, consecutive observed years, a complete PSC/year grid,
finite outcomes in [0,1], an identified design with residual degrees of freedom,
and nonsingular pre-period covariance. It never drops or fills missing outcomes.
Standalone estimation checks the binary label format, not whether substantive
human review actually occurred.

Both models must pass before a new output directory is created. Outputs are
`coefficients.csv` (annual interactions, SEs, intervals, p-values) and
`summary.json` (sample/group counts, years, specification, joint tests, input
hashes, package versions, and the coefficient CSV's SHA-256/byte count under
`outputs.coefficients`). The coefficient CSV omits the reference year,
fixed-effect estimates, and fitted values. Successful computation and pre-period
tests do not establish causal identification; imbalanced clusters and baseline
leader mean reversion remain interpretation limits.

## Plot the saved results

```bash
.venv/bin/python code/plot_results.py --run-dir output/new_analysis_run
```

Required files are `regressions/summary.json`, `regressions/coefficients.csv`,
`analysis_exposure.csv`, and `outcome_panel.csv`. The script checks coefficient
year coverage, exposure-group counts against the summary, a full PSC/year panel,
and outcome bounds. It reads those files rather than rerunning regressions.
PSC codes are preserved as literal text, including leading zeros and `NULL`,
using the same missing-value parsing rule as regression.
Before parsing the panel, labels, and coefficients, it verifies their exact bytes
against SHA-256 fingerprints in `regressions/summary.json`. Changed files or missing
fingerprints stop plotting before creating or overwriting figures. It checks
fingerprints rather than recorded absolute paths, so a saved run can be moved.
It does not check the analysis manifest's status: `run_analysis.py --plot` calls
it before marking the run complete. Fingerprints identify the saved files;
they do not independently establish statistical correctness. Historical summaries
without coefficient hashes require the verified bundle and archived plotter in
the [replication guide](../replication/groups_13_14_20261102_173631/README.md),
or a fresh regression run; the current plotter refuses missing fingerprints.

- `event_study_coefficients.png` connects point estimates, adds saved 95%
  confidence intervals, inserts an open zero marker for the FY2021 reference,
  and shades FY2022. HHI is shown in HHI units; leader-share effects are formatted
  as percentage points.
- `pre_invasion_trends.png` shows equal-weight PSC group means through FY2021
  for both outcomes. Leader share is formatted as a percent. These are raw group
  averages, without regression adjustment or confidence intervals.

Both PNGs use two panels and are saved at 240 dpi in `RUN_DIR/figures/` by
default. `--output-dir` selects another directory. Existing matching PNGs are
overwritten; no paper document or table is generated.

Plot-input regression tests are separate from the runner's two calculation test
suites. Run them with the plotting dependencies installed:

```bash
.venv/bin/python -B code/test_plot_results.py
```

Raw-provenance tests use synthetic ZIPs and mocked network responses, with no
live downloads. Run `.venv/bin/python -B code/test_raw_provenance.py` separately.

## Optional identifier audits and parent reports

These scripts and reports are retained as historical exploratory work. They
can be ignored for final-result reproduction and expanded analyses; their
outputs do not feed into the final outcomes or regressions.

These scripts are separate from both runners and never merge suppliers in the
outcome data. They read saved raw ZIPs, using all transaction obligation signs.

| Script | Inputs and behavior |
|---|---|
| `audit_parents.py` | Requires `--fy`, `--psc`, `--agency`. Prints parent missingness and one-to-many mapping flags; replaces `output/parent_review_candidates.csv` with observations for parent names associated with multiple parent UEIs. `--recipient` instead audits recipient UEI/name/CAGE fields and prints only. |
| `build_parent_candidates.py` | Defaults to the pilot's years/PSCs/agency; accepts `--fy`, `--psc`, `--agency`, `--output`. Links profiles sharing any nonblank valid parent UEI, parent DUNS, normalized parent name, recipient UEI, or normalized recipient name, within the same field. Exports direct pairs, transitive component IDs, and flags for multiple parent identifiers/names. Existing output is refused. |
| `group_parent_review.py` | Reads fixed path `output/parent_review_candidates.csv`; adds `parent_group` and `review_different_names` using equal normalized names or shared valid parent UEIs/DUNS. Preserves all rows/columns and refuses an existing `output/parent_review_grouped.csv`. No CLI path options. |

Name normalization changes case, punctuation, `&` to `AND`, and spacing.
There are no fuzzy scores, legal-suffix removal, or CAGE-based matching links.
The raw-profile candidate builder excludes listed placeholder names and
format-invalid identifiers from linking; the simpler review grouper applies its
own name and identifier checks. Connected groups are review candidates, not
verified historical ownership. First/last observed transaction dates are not
ownership-effective dates. Neither audits nor matching resolve these questions.
Both raw-data audit scripts use the fixed `data/raw/usaspending` root; unlike
the downloader and cleaner, they do not accept `--raw-dir`.

## Standalone paths and overwrite behavior

| Script | Path options |
|---|---|
| Downloader | `--raw-dir` |
| Cleaner | `--raw-dir`, `--output` |
| Cleaning validation | `--raw-dir`, `--input` |
| Concentration and leader calculations | `--input`, `--output` |
| Outcome merge | `--concentration`, `--leaders`, `--output` |
| Catalog extractor | `--source`, `--output` |
| Classifier | `--input`, `--prompt`, `--runs-dir` |
| Exposure preparation | `--labels`, `--reviews`, `--output` |
| Expanded runner | `--sample`, `--labels` or `--model-labels`, `--classification-manifest`, historical `--replication-manifest`, `--reviews`, `--raw-dir`, `--output-dir` |
| Regression | `--panel`, `--labels`, `--output-dir` |
| Plotter | `--run-dir`, `--output-dir` |
| Replication-input verifier | Required `--bundle-dir` and `--manifest`; reads listed files without modifying them. |

Standalone cleaning/outcome scripts default to `data/derived/` and replace their
output CSVs. The cleaner rejects outputs that point to a selected raw ZIP or its
`request.json` record, including symbolic and hard links, before reading inputs
or writing output. Sample extraction, exposure preparation, regression, expanded runs,
and parent-link/group reports preserve existing destinations by refusing them.
The parent audit replaces its report, while the plotter replaces its PNGs.
