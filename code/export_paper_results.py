"""Export manuscript statistics and LaTeX tables from a verified analysis run."""

import argparse
import json
from decimal import Decimal
from pathlib import Path

import pandas as pd

from run_regressions import OUTCOMES

HHI, LEADER = OUTCOMES


def write_table(path, headings, rows):
    """Write a caption-free, booktabs tabular with already formatted values."""
    row_end = r" \\"
    lines = [
        r"\begin{tabular}{" + "l" + "r" * (len(headings) - 1) + "}",
        r"\toprule",
        " & ".join(headings) + row_end,
        r"\midrule",
        *(" & ".join(row) + row_end for row in rows),
        r"\bottomrule",
        r"\end{tabular}",
    ]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def export(run, destination):
    def read_csv(filename, **options):
        return pd.read_csv(run / filename, dtype={"psc": str, **options}, keep_default_na=False)

    summary = json.loads((run / "regressions/summary.json").read_text())
    panel = read_csv("outcome_panel.csv", positive_obligations=str)
    labels = read_csv("analysis_exposure.csv")
    panel = panel.merge(labels[["psc", "exposed"]], on="psc", validate="many_to_one")
    coverage = read_csv("sample_coverage.csv")
    exclusions = sorted(coverage.loc[coverage["included"] == 0, "psc"])
    decisions = read_csv("human_decisions.csv")
    (reviewed_exclusion,) = sorted(set(decisions["psc"]).intersection(exclusions))
    recipients = read_csv("analysis_recipient_psc_fy.csv")
    coeff = read_csv("regressions/coefficients.csv").set_index(["outcome", "fiscal_year"])

    reference = summary["reference_year"]
    transition = summary["transition_year"]
    # The manuscript equation and period labels describe this exact specification.
    if (summary["fiscal_years"], reference, transition) != (list(range(2017, 2026)), 2021, 2022):
        raise ValueError("The manuscript requires FY2017–2025 and the FY2021 reference year.")
    if len(panel) != summary["observations_per_model"]:
        raise ValueError("The joined outcome panel does not match the regression sample size.")

    totals = sum(Decimal(value) for value in panel["positive_obligations"])
    annual = panel.groupby(["exposed", "fiscal_year"])[LEADER].mean()
    # Preserve the draft's number words where they match the generated count.
    count_words = {2: "two", 7: "seven"}
    stats = {
        "requested-pscs": str(len(coverage)),
        "eligible-pscs": str(summary["psc_clusters"]),
        "reviewed-pscs": count_words.get(len(decisions), str(len(decisions))),
        "reviewed-exclusion": reviewed_exclusion,
        "excluded-pscs": count_words.get(len(exclusions), str(len(exclusions))),
        "excluded-psc-codes": ", ".join(exclusions[:-1]) + ", and " + exclusions[-1],
        "high-pscs": str(summary["exposed_pscs"]),
        "low-pscs": str(summary["comparison_pscs"]),
        "supplier-ueis": f"{recipients['recipient_uei'].nunique():,}",
        "obligations-billions": rf"\${totals / Decimal(1_000_000_000):,.2f}",
        "confidence-level": f"{summary['confidence_level']:.0%}".replace("%", r"\%"),
        "hhi-pretrend-p": f"{summary['joint_pre_period_tests'][HHI]['p_value']:.3f}",
        "leader-pretrend-p": f"{summary['joint_pre_period_tests'][LEADER]['p_value']:.3f}",
        "hhi-2023-low-magnitude": f"{abs(coeff.loc[(HHI, 2023), 'ci_low']):.3f}",
        "leader-2024-pp": f"{100 * coeff.loc[(LEADER, 2024), 'coefficient']:.1f}",
    }
    for year in range(2022, 2026):
        stats[f"hhi-{year}"] = f"{coeff.loc[(HHI, year), 'coefficient']:.3f}"
    for year in (2023, 2025):
        for bound in ("low", "high"):
            stats[f"hhi-{year}-{bound}"] = f"{coeff.loc[(HHI, year), f'ci_{bound}']:.3f}"
    for exposed, group in ((0, "low"), (1, "high")):
        for year in (2020, 2021):
            stats[f"{group}-leader-{year}"] = f"{annual.loc[(exposed, year)]:.0%}".replace("%", r"\%")

    destination.mkdir(parents=True, exist_ok=True)
    for name, value in stats.items():
        (destination / f"{name}.txt").write_text(value + "\n", encoding="utf-8")

    summary_rows = []
    for column, label in (
        (HHI, "Recipient HHI"),
        (LEADER, "Baseline-leader share"),
        ("supplier_count", "Recipient count"),
    ):
        values = panel[column]
        places, range_places = (2, 0) if column == "supplier_count" else (3, 3)
        summary_rows.append((
            label,
            f"{values.mean():.{places}f}",
            f"{values.std(ddof=1):.{places}f}",
            f"{values.min():.{range_places}f}",
            f"{values.max():.{range_places}f}",
        ))
    write_table(
        destination / "summary-statistics.tex",
        ("Variable", "Mean", "Standard deviation", "Minimum", "Maximum"),
        summary_rows,
    )

    period = panel["fiscal_year"] >= transition
    averages = panel.groupby(["exposed", period])[[HHI, LEADER]].mean()
    average_rows = []
    for column, label in ((HHI, "HHI"), (LEADER, "Baseline Leader Share")):
        for exposed, group in ((1, "High"), (0, "Low")):
            before = averages.loc[(exposed, False), column]
            after = averages.loc[(exposed, True), column]
            change = after - before
            if column == HHI:
                row = f"{before:.3f}", f"{after:.3f}", f"{change:+.3f}"
            else:
                row = rf"{100 * before:.1f}\%", rf"{100 * after:.1f}\%", f"{100 * change:+.1f} pp"
            average_rows.append((label, group, *row))
    write_table(
        destination / "average-outcomes.tex",
        ("Outcome", "Suitability", "FY2017--FY2021", "FY2022--FY2025", "Change"),
        average_rows,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run_dir", type=Path)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    export(args.run_dir, args.destination)
