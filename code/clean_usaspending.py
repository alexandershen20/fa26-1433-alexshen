"""Aggregate positive prime-contract obligations by recipient UEI, PSC, and FY.

Run from the repository root after approving execution:
    .venv/bin/python code/clean_usaspending.py --fy 2017 2018 2019 2020 2021 2022 2023 2024 2025 --psc 1305 1310 1315 --agency awarding

Reads only the combined-PSC ZIP for each requested year, excluding subawards.
Different recipient UEIs stay separate, even when names or CAGE codes match.
Zero and negative obligations are excluded from these sums and retained in the
unchanged raw ZIPs. No network requests or corporate-parent merges are made.

After validating all inputs, creates or replaces
data/derived/recipient_psc_fy.csv with the selected sample. This is an input to
recipient-entity concentration measures; the script does not calculate HHI.
Requires only Python's standard library.
Use --raw-dir and --output to select separate sample locations; defaults above remain unchanged.
The output must not refer to any selected raw ZIP or its request.json record,
including filesystem aliases.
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


ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT / "data/raw/usaspending"
OUTPUT_PATH = ROOT / "data/derived/recipient_psc_fy.csv"
REQUIRED = {
    "contract_transaction_unique_key", "recipient_uei", "product_or_service_code",
    "action_date", "federal_action_obligation",
}


def prime_rows(path):
    """Read prime-transaction CSV parts directly from an unchanged ZIP."""
    with zipfile.ZipFile(path) as archive:
        names = sorted(name for name in archive.namelist()
                       if "PrimeTransactions" in name and name.lower().endswith(".csv"))
        if not names:
            raise ValueError(f"No prime-transaction CSV in {path}")
        for name in names:
            with archive.open(name) as source:
                reader = csv.DictReader(io.TextIOWrapper(source, encoding="utf-8-sig", newline=""))
                missing = REQUIRED - set(reader.fieldnames or [])
                if missing:
                    raise ValueError(f"{path}: missing columns {sorted(missing)}")
                yield from reader


def main():
    parser = argparse.ArgumentParser(description="Aggregate positive obligations by recipient UEI, PSC, and FY")
    parser.add_argument("--fy", type=int, nargs="+", required=True)
    parser.add_argument("--psc", nargs="+", required=True)
    parser.add_argument("--agency", choices=["awarding", "funding"], required=True)
    parser.add_argument("--raw-dir", type=Path, default=RAW_DIR)
    parser.add_argument("--output", type=Path, default=OUTPUT_PATH)
    args = parser.parse_args()
    if any(not 2001 <= year <= 9999 for year in args.fy):
        parser.error("Each fiscal year must be between 2001 and 9999")
    codes = sorted(set(code.upper() for code in args.psc))
    if any(re.fullmatch(r"[A-Z0-9]{4}", code) is None for code in codes):
        parser.error("Each PSC must contain exactly four letters/digits")

    inputs = {year: raw_folder(args.raw_dir, year, codes, args.agency) / "download.zip"
              for year in sorted(set(args.fy))}
    output_path = args.output.resolve()
    protected_paths = [path for archive in inputs.values()
                       for path in (archive, archive.with_name("request.json"))]
    for path in protected_paths:
        if output_path == path.resolve() or (
            args.output.exists() and path.exists() and args.output.samefile(path)
        ):
            parser.error(f"Output must not overwrite a selected raw ZIP or request record: {path}; choose a separate --output CSV")

    totals = defaultdict(Decimal)
    seen_keys = set()
    count = zero_count = negative_count = 0
    for year, path in inputs.items():
        for row_number, row in enumerate(prime_rows(path), start=1):
            context = f"FY{year}, prime row {row_number}"
            count += 1
            key = (row["contract_transaction_unique_key"] or "").strip()
            if not key or key in seen_keys:
                raise ValueError(f"{context}: missing or duplicate transaction key {key!r}")
            seen_keys.add(key)
            uei = (row["recipient_uei"] or "").strip()
            if re.fullmatch(r"[A-Z0-9]{12}", uei) is None:
                raise ValueError(f"{context}: missing or invalid recipient UEI {uei!r}")
            psc = (row["product_or_service_code"] or "").strip()
            if psc not in codes:
                raise ValueError(f"{context}: unexpected PSC {psc!r}")
            action_date = row["action_date"]
            try:
                date = datetime.strptime(action_date, "%Y-%m-%d").date()
                if date.isoformat() != action_date:
                    raise ValueError("Date must use YYYY-MM-DD")
            except (ValueError, TypeError):
                raise ValueError(f"{context}: invalid action_date {action_date!r}") from None
            fiscal_year = date.year + (date.month >= 10)
            if fiscal_year != year:
                raise ValueError(f"{context}: action_date is outside the requested fiscal year")
            try:
                obligation = Decimal(row["federal_action_obligation"])
            except (InvalidOperation, TypeError):
                raise ValueError(f"{context}: invalid obligation") from None
            if not obligation.is_finite():
                raise ValueError(f"{context}: nonfinite obligation")
            if obligation < 0:
                negative_count += 1
            elif obligation == 0:
                zero_count += 1
            else:
                totals[uei, psc, fiscal_year] += obligation

    # Validate the whole sample before opening the output, preserving earlier
    # output if an input file or transaction fails a check.
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w", encoding="utf-8", newline="") as target:
        writer = csv.writer(target)
        writer.writerow(["recipient_uei", "psc", "fiscal_year", "positive_obligations"])
        for identifiers, amount in sorted(totals.items()):
            writer.writerow([*identifiers, format(amount, "f")])

    print(f"Cleaned PSCs {', '.join(codes)}; {args.agency} DoD; recipient UEIs kept separate.")
    print(f"Prime transactions read: {count:,}")
    print(f"Excluded from positive sums: {zero_count:,} zero; {negative_count:,} negative transactions.")
    print(f"Aggregate rows written: {len(totals):,} -> {args.output}")
    print("Raw ZIPs unchanged. Output includes only groups with positive obligations.")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError, csv.Error, zipfile.BadZipFile) as error:
        print(f"Cleaning stopped: {error}", file=sys.stderr)
        sys.exit(1)
