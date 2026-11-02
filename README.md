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
even when names or CAGE codes match. Exploratory parent-matching reports are
not applied to the outcomes, which measure recipient-entity concentration,
not corporate-group concentration.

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
baseline-leader tests passed before the expanded-path changes. An earlier binary
classification pilot also completed. The revised three-category EDSL classifier,
label preparation, expanded runner, and regression estimator are written but
not execution-verified. Groups 13 and 14 are a proposed expansion, not an
approved causal comparison design. The three-PSC pilot does not support
substantive clustered inference.

## Reproducing the project

Use Python 3.12 in the project's `.venv`. Procurement processing uses the
standard library; classification requires EDSL and regression requires NumPy,
pandas, and statsmodels. Direct dependency versions are in `requirements.txt`.
Commands below are documentation, not authorization to install, download, or
execute. Obtain separate approval under the project's working preferences.
Run commands from the repository root.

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

## Expanded analysis

Prepare a sample CSV (`psc,title,definition`), saved downloads for that exact
sample, and a reviewed binary exposure CSV. Then one command rebuilds the
outcomes and regression results in a new directory:

```bash
.venv/bin/python code/run_analysis.py --sample data/derived/groups_13_14.csv --labels data/derived/reviewed_exposure.csv --output-dir output/groups_13_14
```

These example input files must be prepared first. The runner defaults to
FY2017–2025 and awarding-agency DoD. It performs no downloads or model calls,
does not apply parent consolidation, and never overwrites an existing run
directory. It requires both exposure groups and stops on missing or undefined
outcomes; it does not select comparisons or resolve research decisions.

See [code/README.md](code/README.md) for preparation steps, manual-review format,
script options, and output files. No expanded analysis results have been produced.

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
