# Output

This directory holds expanded analysis runs, regression results, figures, and
exploratory parent-identifier reports. Preserve generated files and record label
or ownership decisions separately. Unlike `data/raw/` and `data/derived/`, this
directory is not excluded by `.gitignore`; generated files are not automatically
committed. The completed `groups_13_14_20261102_173631/` run's CSVs, JSON
records, and figures are committed. The two incomplete attempts listed below
are ignored local history and are not part of the final results.

The final paper is committed at
[groups_13_14_final/paper/paper.pdf](groups_13_14_final/paper/paper.pdf).
The root-level [Final Paper.pdf](../Final%20Paper.pdf) is the submission copy;
refresh it after rendering a revised manuscript. The separate
[AI disclosure](../AI_DISCLOSURE.txt) is also at the repository root.
Only the PDF is committed from that directory; regenerate its analysis inputs,
figures, and manuscript exports with
`make paper OUTPUT=output/submission_rebuild` after the documented setup.
This writes a complete run and paper into a new directory rather than replacing
the submitted PDF. See [paper/README.md](../paper/README.md) for details.

The completed run's CSVs and JSON records are also preserved as reference files
in the [exact-input replication release](../replication/groups_13_14_20261102_173631/README.md),
alongside its raw inputs, labels, and source snapshot. A verified offline rebuild
matched all 13 saved CSVs byte for byte, including the regression coefficients.
The replication guide explains how to download, fingerprint, and rebuild them.

## Expanded run files

`code/run_analysis.py --output-dir NEW_DIRECTORY` refuses an existing directory.
A successful run writes the following files; a partial run may contain only the
files produced before it stopped.

| File | Contents |
|---|---|
| `sample.csv` | Byte-for-byte snapshot of the requested sample input. |
| `model_labels.csv` | Model-label snapshot, only in `--model-labels` mode. |
| `human_decisions.csv` | Review snapshot, only when `--reviews` is supplied. |
| `reviewed_exposure.csv` | Snapshot of supplied binary labels, or newly prepared exposure retaining model/final labels and justifications. The filename alone does not establish human review of every row. |
| `recipient_psc_fy.csv` | Full-sample positive obligations by recipient UEI, PSC, and FY. |
| `sample_coverage.csv` | Every requested PSC, its `included` indicator, and semicolon-separated `missing_baseline_years`. |
| `analysis_sample.csv` | Sample rows for PSCs with positive procurement in every FY2017–2021 baseline year. |
| `analysis_exposure.csv` | Exposure rows for the eligible PSCs. |
| `analysis_recipient_psc_fy.csv` | Cleaned recipient amounts for eligible PSCs. |
| `psc_fy_concentration.csv` | Eligible-sample HHI, supplier count, and total positive obligations by PSC/FY. |
| `baseline_leader_share.csv` | Eligible-sample fixed FY2017–2021 leader UEI and annual share. |
| `outcome_panel.csv` | Concentration and leader outcomes joined on PSC/FY. |
| `run_manifest.json` | Status, completed/current steps, timestamps, sample/eligible/excluded PSCs when available, years, agency, raw path, input hashes, eligibility rule, Python version, and `plot_requested` in new runs. |
| `regressions/coefficients.csv` | Each outcome's non-reference-year interaction estimates, standard errors, 95% intervals, and p-values. |
| `regressions/summary.json` | Sample/group counts, model settings, pre-period joint tests, input hashes, and package versions. |

New run manifests also include `raw_inputs`: one record per fiscal-year ZIP
with its path, actual SHA-256, byte count, request-record path/hash, and recorded
retrieval time (or `null` when historically unknown). Existing recorded ZIP
fingerprints must match. New regression summaries include
`outputs.coefficients.sha256` and the coefficient CSV's size, binding the saved
estimates to the summary used for plotting.

Eligibility preserves full-sample inputs and cleaned amounts while selecting
separate analysis inputs. The runner requires both exposure groups before and
after selection. Outcomes and regressions use recipient UEIs without
corporate-parent consolidation. See [data/derived/README.md](../data/derived/README.md)
for outcome definitions and [code/README.md](../code/README.md) for the model.

Failures in the execution loop write `status: incomplete` and retain partial
files; successful runs write `status: complete`. `current_step` is also present
on success and identifies the last step, so it should be read with `status` and
`completed_steps`. Preflight failures can occur before any run directory or
manifest exists. The runner does not resume or overwrite an existing analysis
run; choose a new destination after inspecting failures.

## Saved local run status

These descriptions come from the saved manifests and CSVs. The completed run
is included in a Git clone; the two incomplete attempts are local only.

| Directory | Recorded status and available results |
|---|---|
| `groups_13_14/` | Incomplete at `download_usaspending.py`; label preparation and both calculation test suites completed. Input snapshots and prepared exposure are saved. |
| `groups_13_14_20261102_170845/` | Incomplete at `calculate_baseline_leader.py`; the manifest records completion through full-sample concentration. Contains 7,751 recipient/PSC/FY rows and 342 concentration rows for 38 PSCs. It predates the successful run's eligibility step. |
| `groups_13_14_20261102_173631/` | Complete through regressions, with input snapshots, full/eligible cleaned files, coverage report, outcomes, coefficients/summary, and two figures. |

In the completed run, 38 requested PSCs become 31 baseline-eligible PSCs
(25 high suitability and 6 low), covering FY2017–2025 and 279 observations per
model. The full cleaned file has 7,751 rows; its eligible counterpart has 7,700.
The coverage report excludes PSCs 1345, 1346, 1352, 1353, 1360, 1361, and 1365
because each lacks positive procurement in at least one baseline year.
The saved coefficient file has 16 rows: eight non-reference years for each of
two outcomes. Model-format and coverage checks do not establish causal validity.

## Figures

Add `--plot` to `code/run_analysis.py` to generate both figures after regression
in the same run directory. The manifest records plotting as the last completed
step; a plotting failure leaves `status: incomplete` and preserves the regression
files. Without the flag, the runner stops after regression.

Figures can also be regenerated with a separate command:

```bash
.venv/bin/python code/plot_results.py --run-dir output/new_analysis_run
```

| Default path within a run | Plot |
|---|---|
| `figures/event_study_coefficients.png` | Annual HHI and leader-share interaction estimates, saved 95% PSC-clustered intervals, a zero reference marker for FY2021, and FY2022 shading. Leader-share effects are displayed in percentage points. |
| `figures/pre_invasion_trends.png` | Equal-weight PSC averages by exposure group through FY2021 for HHI and leader share; no regression adjustment or confidence bands. |

The plotter reads the saved regression summary/coefficients, eligible labels,
and outcome panel; it does not re-estimate models. Before plotting, it verifies
the panel, label, and coefficient CSV SHA-256 values against the regression summary, rejecting
changed files or missing fingerprints before creating or overwriting PNGs.
Recorded absolute paths need not match, so a saved run can be relocated.
Historical summaries without coefficient fingerprints require the verified
release-bundle workflow and its archived plotter, or a fresh regression run;
the current plotter refuses missing fingerprints.
It saves two-panel PNGs at 240 dpi and vector PDFs used by the manuscript,
overwriting matching files. `--output-dir` selects another destination.
The plotter does not generate the paper or tables; `make paper` combines it with
the manuscript exporter and Quarto. No ownership crosswalk is generated.

## Exploratory parent reports

| File | Producing script and meaning |
|---|---|
| `parent_review_candidates.csv` | `audit_parents.py`: observed parent-name/identifier/recipient/CAGE/year combinations for names associated with multiple parent UEIs. Regenerated on each parent-mode audit; recipient mode writes no report. |
| `parent_link_candidates.csv` | `build_parent_candidates.py`: direct profile pairs linked by any exact valid identifier or normalized name, with candidate component IDs and conflict flags. Refuses an existing output. |
| `parent_review_grouped.csv` | `group_parent_review.py`: all parent-review rows/columns plus `parent_group` and `review_different_names`. Refuses an existing output. |

These are matching-based review reports, not verified historical ownership or
supplier assignments. Matching uses exact identifiers and normalized names,
without fuzzy scores or CAGE-based links. Connected components can contain
transitive links. Observed transaction-date ranges are not ownership dates.
None of these reports enters the concentration, leader-share, or regression
workflow.
