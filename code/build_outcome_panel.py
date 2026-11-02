"""Join the calculated outcomes into one PSC-by-fiscal-year panel.

After approving execution, run from the repository root:
    .venv/bin/python code/build_outcome_panel.py

Reads data/derived/psc_fy_concentration.csv and baseline_leader_share.csv.
Creates or replaces data/derived/outcome_panel.csv only after checking that
each input has unique PSC/FY keys and that both inputs cover the same keys.
Preserves existing outcome values, including blanks for undefined measures.
No exposure labels, network requests, or changes to input files.
Requires only Python's standard library.
Use --concentration, --leaders, and --output for separate sample files.
"""

import argparse
import csv
from pathlib import Path
import sys


DATA_DIR = Path(__file__).resolve().parents[1] / "data/derived"
CONCENTRATION_FIELDS = ["psc", "fiscal_year", "recipient_hhi", "supplier_count", "positive_obligations"]
LEADER_FIELDS = ["psc", "fiscal_year", "baseline_leader_uei", "baseline_leader_procurement_share"]


def read_outcomes(path, fields):
    rows = {}
    with path.open(encoding="utf-8", newline="") as source:
        reader = csv.DictReader(source)
        if set(fields) - set(reader.fieldnames or []):
            raise ValueError(f"{path.name}: missing required columns")
        for line, row in enumerate(reader, start=2):
            if any(row[field] is None for field in fields):
                raise ValueError(f"{path.name}, line {line}: incomplete CSV row")
            psc = row["psc"]
            if not psc or not row["fiscal_year"]:
                raise ValueError(f"{path.name}, line {line}: missing PSC/FY key")
            key = (psc, int(row["fiscal_year"]))
            if key in rows:
                raise ValueError(f"{path.name}: duplicate PSC/FY key {key}")
            rows[key] = {field: row[field] for field in fields}
    if not rows:
        raise ValueError(f"{path.name}: no outcome rows")
    return rows


def main():
    parser = argparse.ArgumentParser(description="Join concentration and baseline-leader outcomes")
    parser.add_argument("--concentration", type=Path, default=DATA_DIR / "psc_fy_concentration.csv")
    parser.add_argument("--leaders", type=Path, default=DATA_DIR / "baseline_leader_share.csv")
    parser.add_argument("--output", type=Path, default=DATA_DIR / "outcome_panel.csv")
    args = parser.parse_args()
    if args.output.resolve() in {args.concentration.resolve(), args.leaders.resolve()}:
        parser.error("Output must differ from both input files")
    concentration = read_outcomes(args.concentration, CONCENTRATION_FIELDS)
    leaders = read_outcomes(args.leaders, LEADER_FIELDS)
    if concentration.keys() != leaders.keys():
        missing_leaders = sorted(concentration.keys() - leaders.keys())
        missing_concentration = sorted(leaders.keys() - concentration.keys())
        raise ValueError(f"PSC/FY keys differ: missing leader rows {missing_leaders}; "
                         f"missing concentration rows {missing_concentration}")

    output = args.output
    fields = CONCENTRATION_FIELDS + LEADER_FIELDS[2:]
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("w", encoding="utf-8", newline="") as target:
        writer = csv.DictWriter(target, fieldnames=fields)
        writer.writeheader()
        for key in sorted(concentration):
            writer.writerow({**concentration[key], **leaders[key]})
    print(f"PASS: unique, matching PSC/FY keys; all {len(concentration)} input rows preserved.")
    print(f"Wrote outcome panel -> {output}")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError, csv.Error) as error:
        print(f"Outcome panel stopped: {error}", file=sys.stderr)
        sys.exit(1)
