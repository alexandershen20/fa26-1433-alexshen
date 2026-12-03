"""Plot saved regressions after verifying panel, label, and coefficient hashes.

Works standalone or as the last stage of run_analysis.py --plot. Uses recorded
SHA-256 values, not absolute source paths, so a run directory can be relocated.
Changed inputs or missing fingerprints stop plotting before figures are written.
"""

import argparse
import hashlib
import io
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import PercentFormatter
import pandas as pd


OUTCOMES = {
    "recipient_hhi": "Recipient HHI",
    "baseline_leader_procurement_share": "Baseline leader share",
}
BLUE = "#175483"
ORANGE = "#a4431e"


def make_figure(title, subtitle, years, ylabels, share_unit="%"):
    fig, axes = plt.subplots(1, 2, figsize=(11.5, 4.55))
    fig.subplots_adjust(left=0.09, right=0.98, top=0.72, bottom=0.26, wspace=0.30)
    fig.text(0.09, 0.93, title, fontsize=19, weight="bold")
    fig.text(0.09, 0.86, subtitle, fontsize=11)
    for ax, label, ylabel in zip(axes, OUTCOMES.values(), ylabels):
        ax.set_title(label, loc="left", weight="bold", pad=10)
        ax.set(xlabel="Fiscal year", ylabel=ylabel, xticks=years)
        ax.tick_params(axis="x", labelsize=9)
        ax.spines[["top", "right"]].set_visible(False)
        ax.set_axisbelow(True)
        ax.grid(axis="y", color="#e2e8f0")
    axes[1].yaxis.set_major_formatter(PercentFormatter(1, decimals=0, symbol=share_unit))
    return fig, axes


def plot_coefficients(coefficients, years, reference, transition, cluster_count):
    fig, axes = make_figure(
        "Event-study coefficients",
        f"Change in the high-minus-low suitability gap relative to FY{reference}",
        years, (r"Estimated $\beta_t$ (HHI units)", r"Estimated $\beta_t$ (percentage points)"),
        share_unit=" pp",
    )
    for ax, outcome in zip(axes, OUTCOMES):
        estimates = coefficients.loc[outcome]
        values = estimates["coefficient"]
        ax.axvspan(transition - 0.33, transition + 0.33, color="#e4ebf5", zorder=0)
        ax.axhline(0, color="#65758a", linewidth=1)
        ax.errorbar(
            estimates.index, values,
            yerr=[values - estimates["ci_low"], estimates["ci_high"] - values],
            fmt="none", ecolor="#9aabbb", elinewidth=1, capsize=2,
        )
        trajectory = values.reindex(years)
        trajectory.loc[reference] = 0
        ax.plot(years, trajectory, "o-", color=BLUE, linewidth=2, markersize=5)
        ax.scatter(reference, 0, facecolor="white", edgecolor=BLUE, s=34, zorder=4)
        ax.set_xlim(min(years) - 0.4, max(years) + 0.4)
    fig.text(
        0.09, 0.062,
        f"The line connects annual point estimates. The open marker denotes the FY{reference} reference.\n"
        "Light bars show 95% PSC-clustered confidence intervals.\n"
        f"Shading marks FY{transition}, which spans the February 2022 invasion. Sample includes {cluster_count} PSCs.",
        fontsize=9, linespacing=1.5,
    )
    return fig


def plot_pre_trends(panel, reference, group_sizes):
    pre = panel.loc[panel["fiscal_year"] <= reference]
    averages = pre.groupby(["exposed", "fiscal_year"])[list(OUTCOMES)].mean()
    years = sorted(pre["fiscal_year"].unique())
    fig, axes = make_figure(
        "Pre-invasion trends by suitability",
        f"Unweighted PSC averages by exposure group, FY{years[0]}–{reference}",
        years, ("Mean HHI", "Mean share"),
    )
    for ax, outcome in zip(axes, OUTCOMES):
        for exposed, label, color, style, marker in (
            (1, "High suitability", BLUE, "-", "o"),
            (0, "Low suitability", ORANGE, "--", "s"),
        ):
            series = averages.loc[exposed, outcome]
            ax.plot(
                series.index, series, label=f"{label} ({group_sizes[exposed]} PSCs)",
                color=color, linestyle=style, marker=marker, linewidth=2, markersize=5,
            )
        ax.set_ylim(0, 1)
    fig.legend(
        *axes[0].get_legend_handles_labels(), loc="lower center",
        bbox_to_anchor=(0.53, 0.07), ncol=2, frameon=False,
    )
    return fig


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-dir", type=Path, required=True, help="Analysis run directory with saved regression results")
    parser.add_argument("--output-dir", type=Path, help="Defaults to RUN_DIR/figures")
    args = parser.parse_args()
    run = args.run_dir
    output = args.output_dir or run / "figures"

    summary = json.loads((run / "regressions/summary.json").read_text())
    coefficient_hash = summary.get("outputs", {}).get("coefficients", {}).get("sha256")
    if not coefficient_hash:
        parser.error("Regression summary has no coefficient SHA-256 fingerprint; rerun regression or use the verified historical archive workflow.")
    coefficient_bytes = (run / "regressions/coefficients.csv").read_bytes()
    if hashlib.sha256(coefficient_bytes).hexdigest() != coefficient_hash:
        parser.error("coefficients.csv differs from the saved regression output; restore it or rerun regression before plotting.")
    inputs = {}
    for key, filename in [("panel", "outcome_panel.csv"), ("labels", "analysis_exposure.csv")]:
        expected_hash = summary.get("inputs", {}).get(key, {}).get("sha256")
        if not expected_hash:
            parser.error(f"Regression summary has no {key} SHA-256 fingerprint; rerun regression before plotting.")
        content = (run / filename).read_bytes()
        if hashlib.sha256(content).hexdigest() != expected_hash:
            parser.error(f"{filename} differs from the input used for regression; restore it or rerun regression before plotting.")
        inputs[key] = content
    years = summary["fiscal_years"]
    reference = summary["reference_year"]
    transition = summary["transition_year"]
    coefficients = pd.read_csv(io.BytesIO(coefficient_bytes)).set_index(["outcome", "fiscal_year"])
    estimated_years = [year for year in years if year != reference]
    expected = pd.MultiIndex.from_product([OUTCOMES, estimated_years])
    if not coefficients.index.sort_values().equals(expected.sort_values()):
        parser.error("Expected one coefficient per outcome and non-reference year.")

    # Match regression's literal PSC parsing, including codes such as NULL.
    labels = pd.read_csv(io.BytesIO(inputs["labels"]), dtype={"psc": str}, keep_default_na=False)
    panel = pd.read_csv(io.BytesIO(inputs["panel"]), dtype={"psc": str}, keep_default_na=False)
    expected = pd.MultiIndex.from_product([labels["psc"], years])
    group_sizes = labels["exposed"].value_counts().to_dict()
    if (
        group_sizes != {0: summary["comparison_pscs"], 1: summary["exposed_pscs"]}
        or not panel.set_index(["psc", "fiscal_year"]).index.sort_values().equals(expected.sort_values())
        or not panel[list(OUTCOMES)].apply(lambda column: column.between(0, 1)).all().all()
    ):
        parser.error("Expected valid outcomes for every PSC and fiscal year in the regression sample.")
    panel = panel.merge(labels[["psc", "exposed"]], on="psc", validate="many_to_one")

    figures = {
        "event_study_coefficients": plot_coefficients(
            coefficients, years, reference, transition, len(labels),
        ),
        "pre_invasion_trends": plot_pre_trends(panel, reference, group_sizes),
    }
    output.mkdir(parents=True, exist_ok=True)
    for name, fig in figures.items():
        png = output / f"{name}.png"
        fig.savefig(png, dpi=240, facecolor="white")
        print(png)

        # The paper supplies captions and notes. Keep the standalone PNG as drawn.
        for annotation in list(fig.texts):
            annotation.remove()
        pdf = output / f"{name}.pdf"
        fig.savefig(pdf, bbox_inches="tight", facecolor="white")
        print(pdf)
        plt.close(fig)


if __name__ == "__main__":
    main()
