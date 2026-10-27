# Code

These Python scripts implement the FY2017–2025 pilot for PSCs 1305, 1310,
and 1315 using awarding-agency DoD transactions. They use only the standard
library. Run commands from the repository root using the project's `.venv`.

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

Exposure classification and regression estimation are not implemented.
