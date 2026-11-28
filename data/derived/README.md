# Derived data

This directory contains pilot outcome CSVs, selected PSC descriptions,
recorded human suitability decisions, and saved classification runs. Its contents
are ignored by Git except this README. Generated outputs should be rebuilt from
inputs; record human decisions in separate input files rather than editing model
results. Expanded analysis outcomes are written to the runner's selected
`--output-dir`, usually under `output/`.

The completed Group 13/14 run's sample, original model labels, two recorded
human decisions, and prepared exposure are preserved with the raw extracts in
the [replication release](../../replication/groups_13_14_20261102_173631/README.md).
Use that bundle to reproduce the saved results without new classifications or
review decisions. Its sample/model/review snapshots match the hashes in the
original run manifest.

## Pilot outcome files

The fixed pilot covers FY2017–2025, PSCs 1305/1310/1315, and awarding-agency DoD.

| File | Unit | Columns |
|---|---|---|
| `recipient_psc_fy.csv` | Recipient UEI × PSC × fiscal year | `recipient_uei`, `psc`, `fiscal_year`, `positive_obligations` |
| `psc_fy_concentration.csv` | PSC × fiscal year | `psc`, `fiscal_year`, `recipient_hhi`, `supplier_count`, `positive_obligations` |
| `baseline_leader_share.csv` | PSC × fiscal year | `psc`, `fiscal_year`, `baseline_leader_uei`, `baseline_leader_procurement_share` |
| `outcome_panel.csv` | PSC × fiscal year | Concentration columns plus `baseline_leader_uei` and `baseline_leader_procurement_share`, joined on PSC/FY. |

`positive_obligations` sums strictly positive prime-contract transaction
`federal_action_obligation` values in nominal dollars. Zero/negative values
remain in raw ZIPs but do not enter the sums. Fiscal year comes from
`action_date`, with October 1 beginning the next FY. Different recipient UEIs
remain separate; no parent consolidation is applied.

HHI is the sum of squared recipient shares on the fractional 0–1 scale.
Supplier count includes only recipients with positive obligations in that
PSC/year. Each PSC's baseline leader has the largest pooled positive obligations
in FY2017–2021 and stays fixed in later years. Its annual share is zero when it
receives no positive obligations but the PSC total is positive.

The recipient file includes only positive aggregate groups. Outcome files
include all requested PSC/year combinations. With no positive procurement,
total/count are zero and HHI/leader share are blank. Leader selection stops on
no positive baseline obligations or an exact tie; it never breaks ties arbitrarily.

With the exact pilot downloads saved, rebuild from the repository root:

```bash
.venv/bin/python code/run_pilot.py
```

The runner tests the two calculation functions, cleans, reconciles PSC/year
totals to raw positive obligations, calculates outcomes, and merges the panel.
It replaces all four CSVs, stops at the first failed step, and leaves raw inputs
unchanged. The inspected local pilot has 615 recipient/PSC/year rows and 27
PSC/year outcome rows. These counts describe saved files, not a new run.

## Sample and classification inputs

| Local file | Role |
|---|---|
| `psc_classification_inputs.csv` | Three-PSC pilot descriptions; default output of `build_psc_inputs.py` and default input of `classify_exposure.py`. |
| `groups_13_14.csv` | Expanded sample descriptions: 38 four-character PSCs selected from groups 13 and 14. |
| `groups_13_14_human_decisions.csv` | Two recorded High/Low decisions and justifications for the expanded sample's Needs-review cases. |

Description files use `psc,title,definition`. `build_psc_inputs.py` extracts
them from the saved catalog with `--psc`, `--groups`, or `--all`; it refuses an
existing output. Human decision files require `psc,suitability,justification`.
The code accepts recorded decisions but cannot verify the review process.

## Saved classification runs

`classify_exposure.py` stores versioned runs under `exposure_runs/<hash>/` unless
`--runs-dir` selects another root. A run preserves input/prompt snapshots,
settings and timestamps in `manifest.json`, and `cache.json`; successful runs
also have `results.json` and `labels.csv`. The current label format is
`psc,suitability,justification`, with High suitability, Low suitability, or
Needs review. Completed matching runs are reused; incomplete runs stop rather
than automatically issuing another paid attempt.

Local history includes an earlier incomplete three-PSC run, an older completed
binary-label pilot run, and a completed current-format 38-PSC run. The latter
has 27 High, 9 Low, and 2 Needs-review model labels. Older binary model labels
are not valid input to the current three-category preparation mode.

`prepare_exposure.py` applies separately recorded decisions, requires all
Needs-review cases to be resolved, and writes a new binary CSV with columns:

```text
psc,exposed,model_suitability,final_suitability,model_justification,review_justification
```

High maps to 1, Low to 0. Model High/Low rows need not have human decisions;
no random review sample or agreement statistic is generated. For the saved
expanded sample, the two decisions produce 29 high and 9 low labels before
procurement-coverage filtering.

## Expanded analysis outputs

`run_analysis.py` takes an explicit sample plus either binary `--labels` or
`--model-labels` with optional `--reviews`. It snapshots these inputs in a new
output directory, cleans the full sample, then retains PSCs with positive
procurement in every FY2017–2021 baseline year. It writes `sample_coverage.csv`
and separate `analysis_*` inputs, preserving the full sample and labels.
Concentration, leader shares, the panel, and regressions use only that eligible
sample. Both exposure groups must remain; undefined regression outcomes stop
the run. The fixed pilot runner does not apply this eligibility filter.

A local completed expanded run contains 31 eligible PSCs and 279 PSC/year
observations per model. See [output/README.md](../../output/README.md) for its
files and saved status, and [code/README.md](../../code/README.md) for commands.
