"""Prepare binary exposure from saved model labels and optional human decisions.

After separate execution approval:
    .venv/bin/python code/prepare_exposure.py --labels MODEL_LABELS.csv --reviews HUMAN_DECISIONS.csv --output REVIEWED_EXPOSURE.csv

Both inputs use psc,suitability,justification columns. Human decisions may cover
any subset of model labels, including disagreements, but must be High suitability
or Low suitability with a justification. --reviews may be omitted if no cases
need resolution. High maps to 1 and low to 0. Unresolved Needs review cases stop
export; no categories are dropped. Unreviewed high/low model labels are retained,
not represented as independently human-validated.

Keeps both model and human justifications in the new output; never overwrites
existing files. Original inputs are unchanged. No model calls or dependencies.
Random-sample validation and agreement measurement are separate from this step.
"""

import argparse
import csv
from pathlib import Path
import re
import sys


BINARY = {"High suitability": 1, "Low suitability": 0}


def read_labels(path, allowed):
    with path.open(encoding="utf-8-sig", newline="") as source:
        reader = csv.DictReader(source)
        required = {"psc", "suitability", "justification"}
        if not required.issubset(reader.fieldnames or []):
            raise ValueError(f"{path}: require psc,suitability,justification columns")
        labels = {}
        for line, row in enumerate(reader, 2):
            code = row["psc"]
            if not code or not re.fullmatch(r"[A-Z0-9]{4}", code) or code in labels:
                raise ValueError(f"{path}, line {line}: malformed or duplicate PSC")
            if row["suitability"] not in allowed or not (row["justification"] or "").strip():
                raise ValueError(f"{path}, line {line}: invalid suitability or missing justification")
            labels[code] = row
    return labels


def prepare_labels(model_path, review_path=None):
    """Validate recorded decisions and return binary rows without writing files."""
    model = read_labels(model_path, {*BINARY, "Needs review"})
    reviews = read_labels(review_path, BINARY) if review_path else {}
    if not model:
        raise ValueError("Model label file has no PSCs")
    unknown = sorted(reviews.keys() - model.keys())
    if unknown:
        raise ValueError(f"Human decisions contain PSCs absent from model labels: {', '.join(unknown)}")
    unresolved = [code for code, row in model.items()
                  if row["suitability"] == "Needs review" and code not in reviews]
    if unresolved:
        raise ValueError(f"Needs review cases require human decisions: {', '.join(sorted(unresolved))}")

    rows = []
    for code, original in sorted(model.items()):
        review = reviews.get(code)
        final = review["suitability"] if review else original["suitability"]
        rows.append({"psc": code, "exposed": BINARY[final],
                     "model_suitability": original["suitability"], "final_suitability": final,
                     "model_justification": original["justification"],
                     "review_justification": review["justification"] if review else ""})
    return rows


def main():
    parser = argparse.ArgumentParser(description="Apply human decisions and export binary exposure")
    parser.add_argument("--labels", type=Path, required=True, help="Saved three-category model labels")
    parser.add_argument("--reviews", type=Path, help="Separate human decisions; never edit model labels")
    parser.add_argument("--output", type=Path, required=True, help="New CSV for the analysis runner")
    args = parser.parse_args()
    if args.output.exists():
        parser.error("Output exists; choose a new --output to preserve previous decisions")
    rows = prepare_labels(args.labels, args.reviews)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8", newline="") as target:
        writer = csv.DictWriter(target, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    reviewed = sum(bool(row["review_justification"]) for row in rows)
    print(f"Wrote {len(rows)} binary labels; {reviewed} recorded human decisions -> {args.output}")
    print("Model labels and human decision files unchanged.")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError, csv.Error) as error:
        print(f"Exposure preparation stopped: {error}", file=sys.stderr)
        sys.exit(1)
