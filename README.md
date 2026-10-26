# U.S. defense procurement concentration after the invasion of Ukraine

This project asks whether DoD procurement concentration changed differently after
February 2022 in product categories with greater pre-invasion suitability for
Ukraine's military needs, relative to credible lower-suitability comparisons.

## Current pilot

The implemented pilot covers FY2017–2025 and PSCs 1305, 1310, and 1315. It uses
USAspending prime-contract transactions with awarding-agency Department of Defense
filters. Fiscal years run from October 1 through September 30, based on
`action_date`.

Suppliers are identified by **recipient UEI**, keeping different UEIs separate
even when names or CAGE codes match. Corporate-parent consolidation is deferred,
so the outcomes measure recipient-entity concentration, not corporate-group
concentration.

The outcome panel contains:

- HHI: the sum of squared recipient shares of positive transaction obligations,
  on the fractional 0–1 scale.
- Supplier count: recipients with positive obligations in each PSC/fiscal year.
- Total positive transaction obligations.
- Baseline-leader procurement share: the annual share of the fixed recipient
  with the largest pooled positive obligations in FY2017–2021, separately by PSC.

Zero and negative obligations are excluded from these measures but remain in
the unchanged raw downloads. HHI and baseline-leader procurement share are
undefined when a PSC/fiscal year has no positive obligations. Exact baseline
ties stop the leader calculation.

The pilot workflow has successfully rebuilt a 27-row PSC-by-fiscal-year outcome
panel. Cleaning totals reconcile to positive raw obligations, and the HHI and
baseline-leader tests pass. Exposure classification, comparison categories,
regression estimation, and sample expansion remain unfinished. The three-PSC
pilot tests the workflow; it does not support substantive clustered inference.

## Reproducing the project

The scripts use Python's standard library only and have been run using Python
3.12 in the project's `.venv`. Run the following commands from the repository
root with that environment available.

First, obtain the raw pilot downloads (requires internet access):

```bash
.venv/bin/python code/download_usaspending.py --fy 2017 2018 2019 2020 2021 2022 2023 2024 2025 --psc 1305 1310 1315 --agency awarding
```

Then rebuild the outcomes from the saved downloads:

```bash
.venv/bin/python code/run_pilot.py
```

The runner executes the HHI and baseline-leader tests, cleaning, cleaning
validation, outcome calculations, and panel merge. It stops on failure and
replaces four CSVs in `data/derived/`, ending with `outcome_panel.csv`. It does
not download data or run regressions. Raw and derived data are ignored by Git.
The downloader reuses completed ZIPs; a new download reflects the source data
available at retrieval and may differ from an earlier download.

## Repository structure

| Directory | Purpose |
|---|---|
| `code/` | Scripts used to acquire, clean, analyze, and visualize data |
| `data/raw/` | Original source data; ignored by Git unless explicitly allowed |
| `data/derived/` | Data created by the project's code; ignored by Git unless explicitly allowed |
| `output/` | Generated figures, tables, and other results |
| `paper/` | Paper source files and rendered drafts |

## Working practices

- Keep the `main` branch in a usable state.
- Use GitHub issues to record consequential tasks, questions, and decisions.
- Use short-lived branches to test important alternatives, then record the conclusion in the related issue.
- Commit small, coherent changes with descriptive messages.
- Never commit passwords, API keys, restricted data, or personally identifiable information.
- Update this README whenever the reproduction steps or directory structure change.

## Paper outline
- https://docs.google.com/document/d/1nwOk9izx_HROC2wguDIaehclQkI1D8yZ4E9OECGE9R4/edit?usp=sharing
