"""Calculate recipient-entity concentration from validated positive obligations.

After approving execution, run from the repository root:
    .venv/bin/python code/calculate_concentration.py --fy 2017 2018 2019 2020 2021 2022 2023 2024 2025 --psc 1305 1310 1315

Reads data/derived/recipient_psc_fy.csv and creates or replaces
data/derived/psc_fy_concentration.csv for the selected sample.
HHI = sum of squared recipient obligation shares, on the fractional 0–1 scale.
Supplier count includes only recipients with positive obligations. Different
UEIs remain separate; these measures do not consolidate corporate ownership.
Groups with no positive obligations have total/count zero and blank HHI.
Run validate_cleaning.py for the same sample first: absent cleaned groups must
represent zero positive obligations, rather than incomplete cleaning.
No network requests or changes to the input file. Standard library only.
Use --input and --output for separate sample files.
"""

import argparse
import csv
from decimal import Decimal, InvalidOperation
from pathlib import Path
import re
import sys


DATA_DIR = Path(__file__).resolve().parents[1] / "data/derived"
INPUT_PATH = DATA_DIR / "recipient_psc_fy.csv"
OUTPUT_PATH = DATA_DIR / "psc_fy_concentration.csv"


def calculate_hhi(amounts):
    """Return fractional HHI for validated positive amounts; None if empty."""
    total = sum(amounts, Decimal(0))
    if not total:
        return None
    # Equivalent to summing squared shares; avoids rounding each share.
    return sum((amount * amount for amount in amounts), Decimal(0)) / (total * total)


def main():
    parser = argparse.ArgumentParser(description="Calculate recipient HHI, supplier counts, and obligations")
    parser.add_argument("--fy", type=int, nargs="+", required=True)
    parser.add_argument("--psc", nargs="+", required=True)
    parser.add_argument("--input", type=Path, default=INPUT_PATH)
    parser.add_argument("--output", type=Path, default=OUTPUT_PATH)
    args = parser.parse_args()
    if args.input.resolve() == args.output.resolve():
        parser.error("Input and output must be different files")
    years = sorted(set(args.fy))
    codes = sorted(set(code.upper() for code in args.psc))
    if any(not 2001 <= year <= 9999 for year in years):
        parser.error("Each fiscal year must be between 2001 and 9999")
    if any(re.fullmatch(r"[A-Z0-9]{4}", code) is None for code in codes):
        parser.error("Each PSC must contain exactly four letters/digits")

    groups = {(psc, year): [] for psc in codes for year in years}
    seen = set()
    with args.input.open(encoding="utf-8", newline="") as source:
        reader = csv.DictReader(source)
        required = {"recipient_uei", "psc", "fiscal_year", "positive_obligations"}
        if required - set(reader.fieldnames or []):
            raise ValueError("Input is missing required columns")
        for line, row in enumerate(reader, start=2):
            group = (row["psc"], int(row["fiscal_year"]))
            key = (row["recipient_uei"], *group)
            if group not in groups:
                raise ValueError(f"Line {line}: group outside selected sample {group}")
            if not key[0] or key in seen:
                raise ValueError(f"Line {line}: missing UEI or duplicate recipient/PSC/FY key")
            seen.add(key)
            dollars = Decimal(row["positive_obligations"])
            if not dollars.is_finite() or dollars <= 0:
                raise ValueError(f"Line {line}: obligations must be finite and positive")
            groups[group].append(dollars)

    results = []
    undefined = 0
    for (psc, year), amounts in sorted(groups.items()):
        total = sum(amounts, Decimal(0))
        hhi = calculate_hhi(amounts)
        if hhi is not None:
            if not Decimal(0) < hhi <= Decimal(1):
                raise ValueError(f"{psc}/FY{year}: HHI outside its valid range")
            hhi_text = format(hhi, "f")
        else:
            hhi_text = ""
            undefined += 1
        results.append([psc, year, hhi_text, len(amounts), format(total, "f")])

    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w", encoding="utf-8", newline="") as target:
        writer = csv.writer(target)
        writer.writerow(["psc", "fiscal_year", "recipient_hhi", "supplier_count", "positive_obligations"])
        writer.writerows(results)
    print(f"Wrote {len(results)} PSC/FY rows -> {args.output}")
    print(f"Recipient HHI uses fractional shares; {undefined} groups have undefined HHI.")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, TypeError, KeyError, InvalidOperation, csv.Error) as error:
        print(f"Concentration calculation stopped: {error}", file=sys.stderr)
        sys.exit(1)
