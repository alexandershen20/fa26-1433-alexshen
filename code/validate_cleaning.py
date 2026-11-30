"""Check cleaned keys, positive amounts, and exact recipient/PSC/FY raw totals.

After approving execution, run from the repository root:
    .venv/bin/python code/validate_cleaning.py --fy 2017 2018 2019 2020 2021 2022 2023 2024 2025 --psc 1305 1310 1315 --agency awarding

Reads saved prime transactions and data/derived/recipient_psc_fy.csv.
Reuses only the cleaner's ZIP reader and paths, independently sums positive raw
obligations by recipient UEI/PSC/FY and PSC/FY, and compares using Decimal
(no rounding tolerance). Makes no network requests and writes no files.
Does not repeat the full raw data audit.
Use --raw-dir and --input to validate another sample's files.
"""

import argparse
from collections import defaultdict
import csv
from datetime import datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path
import re
import sys
import zipfile

# Keep this read-only check from creating an import cache.
sys.dont_write_bytecode = True
from clean_usaspending import OUTPUT_PATH, RAW_DIR, prime_rows
from raw_paths import raw_folder


def amount(value):
    number = Decimal(value)
    if not number.is_finite():
        raise ValueError("Nonfinite obligation amount")
    return number


def main():
    parser = argparse.ArgumentParser(description="Validate cleaned recipient obligations")
    parser.add_argument("--fy", type=int, nargs="+", required=True)
    parser.add_argument("--psc", nargs="+", required=True)
    parser.add_argument("--agency", choices=["awarding", "funding"], required=True)
    parser.add_argument("--raw-dir", type=Path, default=RAW_DIR)
    parser.add_argument("--input", type=Path, default=OUTPUT_PATH)
    args = parser.parse_args()
    years = sorted(set(args.fy))
    codes = sorted(set(code.upper() for code in args.psc))
    if any(not 2001 <= year <= 9999 for year in years):
        parser.error("Each fiscal year must be between 2001 and 9999")
    if any(re.fullmatch(r"[A-Z0-9]{4}", code) is None for code in codes):
        parser.error("Each PSC must contain exactly four letters/digits")

    raw_totals = {(psc, year): Decimal(0) for psc in codes for year in years}
    clean_totals = raw_totals.copy()
    raw_recipients = defaultdict(Decimal)
    clean_recipients = {}
    keys = set()
    with args.input.open(encoding="utf-8", newline="") as source:
        reader = csv.DictReader(source)
        required = {"recipient_uei", "psc", "fiscal_year", "positive_obligations"}
        if required - set(reader.fieldnames or []):
            raise ValueError("Cleaned file is missing required columns")
        for line, row in enumerate(reader, start=2):
            group = (row["psc"], int(row["fiscal_year"]))
            key = (row["recipient_uei"], *group)
            if not key[0] or key in keys:
                raise ValueError(f"Cleaned line {line}: missing recipient UEI or duplicate key {key}")
            keys.add(key)
            if group not in clean_totals:
                raise ValueError(f"Cleaned line {line}: group outside selected sample {group}")
            dollars = amount(row["positive_obligations"])
            if dollars <= 0:
                raise ValueError(f"Cleaned line {line}: amount must be positive")
            clean_totals[group] += dollars
            clean_recipients[key] = dollars

    for year in years:
        path = raw_folder(args.raw_dir, year, codes, args.agency) / "download.zip"
        for row in prime_rows(path):
            date = datetime.strptime(row["action_date"], "%Y-%m-%d").date()
            group = (row["product_or_service_code"].strip(), date.year + (date.month >= 10))
            if group not in raw_totals:
                raise ValueError(f"Raw group outside selected sample: {group}")
            dollars = amount(row["federal_action_obligation"])
            if dollars > 0:
                uei = (row["recipient_uei"] or "").strip()
                if re.fullmatch(r"[A-Z0-9]{12}", uei) is None:
                    raise ValueError(f"Raw positive obligation has missing or invalid recipient UEI: {uei!r}")
                raw_totals[group] += dollars
                raw_recipients[uei, *group] += dollars

    differences = [f"{psc}/FY{year}: raw={raw_totals[psc, year]}, cleaned={clean_totals[psc, year]}"
                   for psc, year in raw_totals if raw_totals[psc, year] != clean_totals[psc, year]]
    if differences:
        raise ValueError("PSC/FY totals differ: " + "; ".join(differences))
    for key in sorted(raw_recipients.keys() | clean_recipients.keys()):
        raw = raw_recipients.get(key, Decimal(0))
        cleaned = clean_recipients.get(key, Decimal(0))
        if raw != cleaned:
            uei, psc, year = key
            raise ValueError(f"Recipient/PSC/FY totals differ at {uei}/{psc}/FY{year}: "
                             f"raw={raw}, cleaned={cleaned}")
    print(f"PASS: {len(keys):,} unique recipient/PSC/FY rows; all amounts positive; "
          f"all recipient/PSC/FY totals and {len(raw_totals)} PSC/FY totals "
          "exactly match positive raw obligations.")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, TypeError, KeyError, InvalidOperation, csv.Error, zipfile.BadZipFile) as error:
        print(f"FAIL: {error}", file=sys.stderr)
        sys.exit(1)
