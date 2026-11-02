# Derived data

This directory contains generated data for the FY2017–2025 pilot covering
PSCs 1305, 1310, and 1315 with awarding-agency DoD filters. CSV files are ignored
by Git and should be regenerated rather than edited by hand.

## Files

| File | Unit | Columns |
|---|---|---|
| `recipient_psc_fy.csv` | Recipient UEI × PSC × fiscal year | `recipient_uei`, `psc`, `fiscal_year`, `positive_obligations` |
| `psc_fy_concentration.csv` | PSC × fiscal year | `psc`, `fiscal_year`, `recipient_hhi`, `supplier_count`, `positive_obligations` |
| `baseline_leader_share.csv` | PSC × fiscal year | `psc`, `fiscal_year`, `baseline_leader_uei`, `baseline_leader_procurement_share` |
| `outcome_panel.csv` | PSC × fiscal year | All columns from the concentration and baseline-leader files, joined on `psc` and `fiscal_year` |

## Measurement

- `positive_obligations` sums positive `federal_action_obligation` values from
  prime-contract transactions, in nominal U.S. dollars. Zero and negative
  transactions remain in the raw downloads but do not enter these sums.
- Fiscal year derives from `action_date`; October 1 begins the next fiscal year.
- Different recipient UEIs remain separate suppliers. No corporate-parent
  consolidation is applied.
- `recipient_hhi` is the sum of squared recipient shares of positive obligations,
  on the fractional 0–1 scale.
- `supplier_count` counts recipients with positive obligations in each PSC/year.
- `baseline_leader_uei` identifies the recipient with the largest pooled positive
  obligations in FY2017–2021 within its PSC. It stays fixed across years;
  exact baseline ties stop the calculation.
- `baseline_leader_procurement_share` is that fixed recipient's annual share of
  the PSC's positive obligations, on the 0–1 scale. It is zero when the leader
  receives no positive obligations but the PSC total is positive.

The recipient file includes only groups with positive obligations. The outcome
files include every requested PSC/year combination: where total positive
obligations are zero, supplier count is zero and HHI and baseline-leader share
are blank (undefined). A PSC with no positive baseline obligations cannot have
a baseline leader; the leader script stops rather than assigning one.

## Regeneration

With the raw pilot downloads saved, run from the repository root:

```bash
.venv/bin/python code/run_pilot.py
```

This runs the calculation tests, cleaning, total validation, outcome calculations,
and merge. It replaces all four CSVs and stops on failure. Raw files are unchanged.
The successfully rebuilt pilot contains 615 recipient/PSC/year rows and 27
PSC/year outcome rows.

## Classification and expansion

`build_psc_inputs.py` writes selected PSCs as `psc,title,definition`; use a new
`--output` to preserve the pilot inputs. `classify_exposure.py --input ...` reads
that file and saves versioned runs under `exposure_runs/` unless `--runs-dir`
is supplied. Its three-category labels require separate human decisions for
Needs-review cases before `prepare_exposure.py` can export binary exposure.

`run_analysis.py` takes the selected sample and binary labels explicitly and
writes its four outcome files to a new `--output-dir`, not these pilot defaults.
Regression outputs are in that directory's `regressions/` subdirectory.
See `code/README.md` for the full preparation and analysis sequence.

The expanded runner, revised classifier, and regression estimator remain
execution-unverified. No expanded outcome panel or regression results exist yet.
