"""Inspect corporate-parent fields without modifying data or assigning suppliers.

Run from the repository root after approving execution:
    .venv/bin/python code/audit_parents.py --fy 2017 2018 2019 2020 2021 2022 2023 2024 2025 --psc 1305 1310 1315 --agency awarding

Reads only the combined-PSC ZIP for each requested year, excluding subawards.
Prints missingness by year, positive-obligation coverage, and mapping flags.
Writes output/parent_review_candidates.csv for names with multiple parent UEIs.
Each row preserves a parent name/UEI/DUNS/raw-name combination, recipient UEI,
CAGE code, and fiscal year, with first/last observed transaction dates for that
combination within the year. These are observations, not ownership dates.
The CSV is regenerated on each run; do not edit it to record research decisions.
Raw data are unchanged and no network requests are made.

Add --recipient to check recipient UEIs, names, and CAGE codes instead.
This mode prints results only and writes no files.
"""

import argparse
from collections import defaultdict
import csv
from datetime import datetime
from decimal import Decimal, InvalidOperation
import io
from pathlib import Path
import re
import sys
import zipfile

from raw_paths import raw_folder


RAW_DIR = Path(__file__).resolve().parents[1] / "data/raw/usaspending"
REVIEW_PATH = Path(__file__).resolve().parents[1] / "output/parent_review_candidates.csv"
PARENT_FIELDS = {
    "UEI": "recipient_parent_uei",
    "DUNS": "recipient_parent_duns",
    "name": "recipient_parent_name",
}
PAIRS = [("UEI", "DUNS"), ("DUNS", "UEI"), ("UEI", "name"),
         ("DUNS", "name"), ("name", "UEI"), ("name", "DUNS")]


def prime_rows(path, required=None):
    """Read all prime-transaction CSV parts, never subaward CSVs."""
    required = required if required is not None else set(PARENT_FIELDS.values()) | {
        "federal_action_obligation", "recipient_parent_name_raw", "action_date",
        "recipient_uei", "cage_code",
    }
    with zipfile.ZipFile(path) as archive:
        names = sorted(name for name in archive.namelist()
                       if "PrimeTransactions" in name and name.lower().endswith(".csv"))
        if not names:
            raise ValueError(f"No prime-transaction CSV in {path}")
        for name in names:
            with archive.open(name) as source:
                reader = csv.DictReader(io.TextIOWrapper(source, encoding="utf-8-sig", newline=""))
                missing = required - set(reader.fieldnames or [])
                if missing:
                    raise ValueError(f"{path}: missing columns {sorted(missing)}")
                yield from reader


def share(amount, total):
    return f"{100 * amount / total:.2f}%" if total else "undefined"


def audit_recipients(args, codes):
    """Check recipient identifiers without merging suppliers or writing files."""
    columns = {"UEI": "recipient_uei", "name": "recipient_name", "CAGE": "cage_code"}
    pairs = [("UEI", "name"), ("UEI", "CAGE"), ("name", "UEI"), ("CAGE", "UEI")]
    mappings = {pair: defaultdict(set) for pair in pairs}
    required = set(columns.values()) | {"federal_action_obligation"}
    print(f"Recipient audit: PSCs {', '.join(codes)}; {args.agency} DoD")
    print("Each missingness cell = missing rows / share of that year's positive obligations.")
    print("FY | Prime rows | Missing UEI | Missing name | Missing CAGE | Invalid UEI")
    for year in sorted(set(args.fy)):
        path = raw_folder(RAW_DIR, year, codes, args.agency) / "download.zip"
        missing = dict.fromkeys(columns, 0)
        missing_dollars = dict.fromkeys(columns, Decimal(0))
        total = Decimal(0)
        count = invalid = 0
        for row in prime_rows(path, required):
            count += 1
            values = {label: (row[column] or "").strip() for label, column in columns.items()}
            try:
                obligation = Decimal(row["federal_action_obligation"])
            except (InvalidOperation, TypeError):
                raise ValueError(f"FY{year}, prime row {count}: invalid obligation") from None
            if not obligation.is_finite():
                raise ValueError(f"FY{year}, prime row {count}: nonfinite obligation")
            positive = max(obligation, Decimal(0))
            total += positive
            if values["UEI"] and re.fullmatch(r"[A-Z0-9]{12}", values["UEI"]) is None:
                invalid += 1
            for label, value in values.items():
                if not value:
                    missing[label] += 1
                    missing_dollars[label] += positive
            for left, right in pairs:
                if values[left] and values[right]:
                    mappings[left, right][values[left]].add(values[right])
        cells = [f"{missing[label]} / {share(missing_dollars[label], total)}" for label in columns]
        print(f"{year} | {count} | " + " | ".join(cells) + f" | {invalid}")
    print("\nMappings across all selected years and all obligation signs:")
    for (left, right), mapping in mappings.items():
        flagged = sum(len(values) > 1 for values in mapping.values())
        print(f"{left} -> multiple {right}: {flagged} of {len(mapping)} observed {left} values")
    print("UEI format check: 12 uppercase letters/digits; this does not verify registration.")
    print("Blank means empty or whitespace-only; nonblank placeholders are not resolved.")
    print("Different recipient UEIs remain separate even when names or CAGE codes match.")
    print("Mapping flags alone do not establish errors. Corporate ownership remains unresolved.")
    print("Audit complete; no files written.")


def export_candidates(observations, name_to_ueis):
    """Export identifiers for review; never decide whether they are one parent."""
    flagged_names = {name for name, ueis in name_to_ueis.items() if len(ueis) > 1}
    REVIEW_PATH.parent.mkdir(parents=True, exist_ok=True)
    count = 0
    with REVIEW_PATH.open("w", encoding="utf-8", newline="") as target:
        writer = csv.writer(target)
        writer.writerow([
            "recipient_parent_name", "recipient_parent_uei", "recipient_parent_duns",
            "recipient_parent_name_raw", "recipient_uei", "cage_code", "fiscal_year",
            "first_observed_action_date", "last_observed_action_date",
        ])
        for identifiers, dates in sorted(observations.items()):
            if identifiers[0] in flagged_names:
                writer.writerow([*identifiers, *dates])
                count += 1
    print(f"Review candidates: {len(flagged_names)} names, {count} rows -> {REVIEW_PATH}")
    print("Observed date ranges are not ownership dates or proof of continuous ownership.")


def main():
    parser = argparse.ArgumentParser(description="Audit corporate-parent fields in saved downloads")
    parser.add_argument("--fy", type=int, nargs="+", required=True)
    parser.add_argument("--psc", nargs="+", required=True)
    parser.add_argument("--agency", choices=["awarding", "funding"], required=True)
    parser.add_argument("--recipient", action="store_true", help="Audit recipients instead of parents; write no files")
    args = parser.parse_args()
    if any(not 2001 <= year <= 9999 for year in args.fy):
        parser.error("Each fiscal year must be between 2001 and 9999")
    codes = sorted(set(code.upper() for code in args.psc))
    if any(re.fullmatch(r"[A-Z0-9]{4}", code) is None for code in codes):
        parser.error("Each PSC must contain exactly four letters/digits")
    if args.recipient:
        audit_recipients(args, codes)
        return

    mappings = {pair: defaultdict(set) for pair in PAIRS}
    observations = {}
    summaries = []
    fields = [*PARENT_FIELDS, "neither ID"]
    for year in sorted(set(args.fy)):
        path = raw_folder(RAW_DIR, year, codes, args.agency) / "download.zip"
        missing_rows = dict.fromkeys(fields, 0)
        missing_dollars = dict.fromkeys(fields, Decimal(0))
        positive_total = Decimal(0)
        row_count = 0
        for row in prime_rows(path):
            row_count += 1
            # Strip surrounding whitespace only; do not merge names or IDs.
            parent = {label: (row[column] or "").strip() for label, column in PARENT_FIELDS.items()}
            try:
                obligation = Decimal(row["federal_action_obligation"])
            except (InvalidOperation, TypeError):
                raise ValueError(f"FY{year}, prime row {row_count}: invalid obligation") from None
            if not obligation.is_finite():
                raise ValueError(f"FY{year}, prime row {row_count}: nonfinite obligation")
            action_date = row["action_date"]
            try:
                parsed_date = datetime.strptime(action_date, "%Y-%m-%d").date()
                if parsed_date.isoformat() != action_date:
                    raise ValueError("Date must use YYYY-MM-DD")
            except (ValueError, TypeError):
                raise ValueError(f"FY{year}, prime row {row_count}: invalid action_date") from None
            if parent["name"] and parent["UEI"]:
                # Fiscal years run October through September; derive from action_date.
                fiscal_year = parsed_date.year + (parsed_date.month >= 10)
                identifiers = (parent["name"], parent["UEI"], parent["DUNS"],
                               row["recipient_parent_name_raw"] or "",
                               (row["recipient_uei"] or "").strip(),
                               (row["cage_code"] or "").strip(), fiscal_year)
                first, last = observations.get(identifiers, (action_date, action_date))
                observations[identifiers] = (min(first, action_date), max(last, action_date))
            positive = max(obligation, Decimal(0))
            positive_total += positive
            absent = {label: not value for label, value in parent.items()}
            absent["neither ID"] = not parent["UEI"] and not parent["DUNS"]
            for label in fields:
                if absent[label]:
                    missing_rows[label] += 1
                    missing_dollars[label] += positive
            # Mapping checks use all transactions and only nonblank pairs.
            for left, right in PAIRS:
                if parent[left] and parent[right]:
                    mappings[left, right][parent[left]].add(parent[right])
        summaries.append((year, row_count, positive_total, missing_rows, missing_dollars))

    print(f"Parent audit: PSCs {', '.join(codes)}; {args.agency} DoD")
    print("Each missingness cell = missing rows / share of that year's positive obligations.")
    print("FY | Prime rows | Positive obligations ($) | Missing UEI | Missing DUNS | Missing name | Neither ID")
    for year, count, total, missing_rows, missing_dollars in summaries:
        cells = [f"{missing_rows[label]} / {share(missing_dollars[label], total)}" for label in fields]
        print(f"{year} | {count} | {total:,.2f} | " + " | ".join(cells))

    print("\nMapping flags across all selected years and all obligation signs:")
    print("Counts are distinct source values associated with multiple nonblank target values.")
    examples_left = 3
    for pair in PAIRS:
        conflicts = {key: values for key, values in mappings[pair].items() if len(values) > 1}
        left, right = pair
        print(f"{left} -> multiple {right}: {len(conflicts)} of {len(mappings[pair])} observed {left} values")
        if conflicts and examples_left:
            key = sorted(conflicts)[0]
            values = sorted(conflicts[key])
            preview = ", ".join(repr(value) for value in values[:3])
            print(f"  Example: {key!r} -> {preview}" + (" ..." if len(values) > 3 else ""))
            examples_left -= 1
    print("\nBlank means empty or whitespace-only; nonblank placeholder values are not automatically resolved.")
    print("Flags are review prompts, not proof of errors or a rule for combining suppliers.")
    print("Historical ownership interpretation: [UNVERIFIED]. Final parent rule: [UNDECIDED].")
    export_candidates(observations, mappings["name", "UEI"])


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError, zipfile.BadZipFile) as error:
        print(f"Parent audit stopped: {error}", file=sys.stderr)
        sys.exit(1)
