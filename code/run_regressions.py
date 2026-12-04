"""Estimate the approved annual exposure-by-year regressions from saved inputs.

Requires pandas, numpy, and statsmodels (not installed by this script).
After separate execution approval, run from the repository root:
    .venv/bin/python code/run_regressions.py --labels PATH_TO_REVIEWED_LABELS.csv

Unweighted OLS: PSC and FY fixed effects, plus exposure x FY interactions.
By default, FY2021 is omitted and FY2022 remains a transition-year coefficient;
these years are configured in analysis_settings.py. Estimate HHI
and baseline-leader share separately, with PSC-clustered, finite-sample-corrected
SEs and 95% t intervals using G-1 inference degrees of freedom.
The joint pre-period F test covers all interactions before the transition year.

Requires a complete PSC x observed-year grid and both exposure groups. Missing
outcomes stop execution; no rows are dropped or filled. Labels must be reviewed
and fixed before use. These checks do not establish valid causal comparisons.
Few or imbalanced clusters can make inference unreliable; a pre-period test
does not prove parallel trends. Baseline-leader selection may cause mean reversion.

Writes coefficients.csv and summary.json to a new output directory only after
both models pass checks. No network, model calls, or changes to input files.
"""

import argparse
import hashlib
from importlib.metadata import version
import json
from pathlib import Path
import sys

import analysis_settings

try:
    import numpy as np
    import pandas as pd
    import statsmodels.api as sm
except ImportError:
    sys.exit("Regression dependencies missing: pandas, numpy, statsmodels. Obtain installation approval first.")


ROOT = Path(__file__).resolve().parents[1]
OUTCOMES = ["recipient_hhi", "baseline_leader_procurement_share"]


def load_panel(panel_path, label_path):
    panel = pd.read_csv(panel_path, dtype=str, keep_default_na=False)
    labels = pd.read_csv(label_path, dtype=str, keep_default_na=False)
    if not {"psc", "fiscal_year", *OUTCOMES}.issubset(panel.columns):
        raise ValueError("Panel is missing required outcome or key columns")
    if not {"psc", "exposed"}.issubset(labels.columns):
        raise ValueError("Labels require psc and exposed columns")
    panel = panel[["psc", "fiscal_year", *OUTCOMES]].copy()
    labels = labels[["psc", "exposed"]].copy()
    for data in (panel, labels):
        if data.empty or not data["psc"].str.fullmatch(r"[A-Z0-9]{4}").all():
            raise ValueError("Inputs must be nonempty with four-character PSC codes")
    if labels["psc"].duplicated().any() or not labels["exposed"].isin(["0", "1"]).all():
        raise ValueError("Labels must have unique PSCs and exposure exactly 0 or 1")
    if set(panel["psc"]) != set(labels["psc"]):
        raise ValueError("Panel and labels must cover exactly the same PSCs")
    labels["exposed"] = labels["exposed"].astype(int)
    if labels["exposed"].nunique() != 2:
        raise ValueError("Both exposed and comparison PSCs are required")
    years = pd.to_numeric(panel["fiscal_year"], errors="raise")
    if not np.isfinite(years).all() or not ((years % 1 == 0) & years.between(2001, 9999)).all():
        raise ValueError("Fiscal years must be integers between 2001 and 9999")
    panel["fiscal_year"] = years.astype(int)
    if panel.duplicated(["psc", "fiscal_year"]).any():
        raise ValueError("Panel has duplicate PSC/FY keys")
    years = sorted(panel["fiscal_year"].unique().tolist())
    if (analysis_settings.REFERENCE_YEAR not in years
            or min(years) >= analysis_settings.REFERENCE_YEAR
            or max(years) < analysis_settings.TRANSITION_YEAR):
        raise ValueError(f"Require FY{analysis_settings.REFERENCE_YEAR}, an earlier pre-period year, "
                         f"and FY{analysis_settings.TRANSITION_YEAR} or later")
    if years != list(range(min(years), max(years) + 1)):
        raise ValueError("Panel is missing an entire fiscal year")
    if len(panel) != len(labels) * len(years):
        raise ValueError("Panel is missing PSC/year combinations; no automatic dropping")
    for outcome in OUTCOMES:
        panel[outcome] = pd.to_numeric(panel[outcome], errors="raise")
        if not np.isfinite(panel[outcome]).all() or not panel[outcome].between(0, 1).all():
            raise ValueError(f"{outcome}: missing, nonfinite, or outside [0,1]")
    return panel.merge(labels, on="psc", validate="many_to_one"), years


def estimate(panel, years):
    # Exposure's main effect is absorbed by PSC effects; omit the reference interaction.
    design = pd.get_dummies(panel[["psc", "fiscal_year"]].astype(str), drop_first=True, dtype=float)
    design = sm.add_constant(design, has_constant="add")
    terms = {year: f"exposure_{year}" for year in years if year != analysis_settings.REFERENCE_YEAR}
    for year, term in terms.items():
        design[term] = panel["exposed"] * (panel["fiscal_year"] == year)
    if len(panel) <= design.shape[1] or np.linalg.matrix_rank(design) != design.shape[1]:
        raise ValueError("Design is unidentified or has no residual degrees of freedom")
    clusters = panel["psc"].nunique()
    restrictions = np.eye(design.shape[1])[
        [design.columns.get_loc(term) for year, term in terms.items()
         if year < analysis_settings.TRANSITION_YEAR]
    ]
    coefficients, tests = [], {}
    for outcome in OUTCOMES:
        fit = sm.OLS(panel[outcome], design, missing="raise").fit(
            cov_type="cluster", use_t=True,
            cov_kwds={"groups": panel["psc"], "use_correction": True, "df_correction": True},
        )
        covariance = fit.cov_params().to_numpy()
        pre_covariance = restrictions @ covariance @ restrictions.T
        if not np.isfinite(covariance).all() or np.linalg.matrix_rank(pre_covariance) != len(restrictions):
            raise ValueError(f"{outcome}: joint pre-period covariance is undefined or singular")
        test = fit.f_test(restrictions)
        statistics = [float(np.asarray(test.fvalue).item()), float(test.pvalue)]
        if not np.isfinite(statistics).all():
            raise ValueError(f"{outcome}: joint pre-period test is nonfinite")
        tests[outcome] = dict(zip(["f_statistic", "p_value"], statistics))
        tests[outcome].update(df_num=float(test.df_num), df_denom=float(test.df_denom))
        intervals = fit.conf_int(alpha=0.05)
        for year, term in terms.items():
            values = [fit.params[term], fit.bse[term], *intervals.loc[term], fit.pvalues[term]]
            if not np.isfinite(values).all():
                raise ValueError(f"{outcome}/FY{year}: undefined coefficient or inference")
            coefficients.append(dict(outcome=outcome, fiscal_year=year, coefficient=values[0],
                                     standard_error=values[1], ci_low=values[2], ci_high=values[3],
                                     p_value=values[4]))
    summary = {
        "observations_per_model": len(panel), "psc_clusters": clusters,
        "exposed_pscs": int(panel.loc[panel.exposed == 1, "psc"].nunique()),
        "comparison_pscs": int(panel.loc[panel.exposed == 0, "psc"].nunique()),
        "fiscal_years": years, "reference_year": analysis_settings.REFERENCE_YEAR,
        "transition_year": analysis_settings.TRANSITION_YEAR,
        "weighting": "unweighted", "fixed_effects": ["psc", "fiscal_year"],
        "covariance": "PSC-clustered with finite-sample correction",
        "confidence_level": 0.95, "inference_df": clusters - 1,
        "pre_period_test_years": [year for year in terms if year < analysis_settings.TRANSITION_YEAR],
        "joint_pre_period_tests": tests,
        "limitation": "Few or imbalanced clusters can make inference unreliable; passing the pre-period test does not prove parallel trends.",
    }
    return pd.DataFrame(coefficients), summary


def main():
    parser = argparse.ArgumentParser(
        description=f"Estimate annual exposure effects relative to FY{analysis_settings.REFERENCE_YEAR}")
    parser.add_argument("--panel", type=Path, default=ROOT / "data/derived/outcome_panel.csv")
    parser.add_argument("--labels", type=Path, required=True, help="Explicitly selected, reviewed exposure CSV")
    parser.add_argument("--output-dir", type=Path, default=ROOT / "output/regressions")
    args = parser.parse_args()
    if args.output_dir.exists():
        raise ValueError("Output directory exists; select a new --output-dir to preserve results")
    panel, years = load_panel(args.panel, args.labels)
    coefficients, summary = estimate(panel, years)
    summary["inputs"] = {name: {"path": str(path.resolve()),
                               "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}
                         for name, path in [("panel", args.panel), ("labels", args.labels)]}
    summary["versions"] = {name: version(name) for name in ["numpy", "pandas", "statsmodels"]}
    args.output_dir.mkdir(parents=True, exist_ok=False)
    coefficients.to_csv(args.output_dir / "coefficients.csv", index=False)
    coefficient_bytes = (args.output_dir / "coefficients.csv").read_bytes()
    summary["outputs"] = {"coefficients": {"file": "coefficients.csv", "bytes": len(coefficient_bytes),
                                           "sha256": hashlib.sha256(coefficient_bytes).hexdigest()}}
    (args.output_dir / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(f"Saved two models: {len(panel)} observations each, {summary['psc_clusters']} PSC clusters.")
    print(summary["limitation"])
    print(f"Outputs -> {args.output_dir}")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError, np.linalg.LinAlgError) as error:
        print(f"Regression stopped: {error}", file=sys.stderr)
        sys.exit(1)
