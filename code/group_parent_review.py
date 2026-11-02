"""Group the existing parent-review rows; do not change supplier outcomes.

After separate execution approval:
    .venv/bin/python code/group_parent_review.py

Links equal normalized parent names OR equal valid parent UEIs OR parent DUNS.
Blank identifiers never match. Names normalize case, punctuation, &, and spaces.
Preserves every input row/column and adds parent_group and review_different_names.
Groups linked across different normalized names require review. These are
matching-based groups, not verified historical ownership. Standard library only.
"""

from collections import defaultdict
import csv
from pathlib import Path
import re
import sys


OUTPUT_DIR = Path(__file__).resolve().parents[1] / "output"
SOURCE = OUTPUT_DIR / "parent_review_candidates.csv"
TARGET = OUTPUT_DIR / "parent_review_grouped.csv"


def normalize(name):
    return re.sub(r"[^A-Z0-9]+", " ", name.upper().replace("&", " AND ")).strip()


def main():
    with SOURCE.open(encoding="utf-8", newline="") as source:
        reader = csv.DictReader(source)
        fields, rows = reader.fieldnames, list(reader)
    required = {"recipient_parent_name", "recipient_parent_uei", "recipient_parent_duns"}
    if not required.issubset(fields or []) or not rows:
        raise ValueError("Input requires parent name, UEI, DUNS columns and at least one row")
    additions = ["parent_group", "review_different_names"]
    if set(additions) & set(fields):
        raise ValueError("Input already contains grouping columns")
    names = [normalize(row["recipient_parent_name"] or "") for row in rows]
    if any(not name for name in names):
        raise ValueError("Each row must have a nonblank parent name")
    roots = {name: name for name in names}

    def find(name):
        while roots[name] != name:
            roots[name] = roots[roots[name]]
            name = roots[name]
        return name

    identifiers = {}
    for row, name in zip(rows, names):
        for field, pattern in [("recipient_parent_uei", r"[A-Z0-9]{12}"),
                               ("recipient_parent_duns", r"\d{9}")]:
            value = (row[field] or "").strip()
            if re.fullmatch(pattern, value) and set(value) != {"0"}:
                other = identifiers.setdefault((field, value), name)
                roots[find(name)] = find(other)
    groups = defaultdict(set)
    for name in names:
        groups[find(name)].add(name)
    for row, name in zip(rows, names):
        members = groups[find(name)]
        row.update(parent_group=min(members), review_different_names=int(len(members) > 1))
    with TARGET.open("x", encoding="utf-8", newline="") as target:
        writer = csv.DictWriter(target, fieldnames=fields + additions)
        writer.writeheader()
        writer.writerows(rows)
    print(f"Preserved {len(rows)} rows; assigned {len(groups)} candidate parent groups.")
    print(f"Wrote -> {TARGET}")
    print("Original file and concentration outcomes unchanged.")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError, csv.Error) as error:
        print(f"Parent grouping stopped: {error}", file=sys.stderr)
        sys.exit(1)
