"""Track each PSC's fixed FY2017–2021 leader using recipient UEIs.

After approving execution, run from the repository root:
    .venv/bin/python code/calculate_baseline_leader.py --fy 2017 2018 2019 2020 2021 2022 2023 2024 2025 --psc 1305 1310 1315

Reads validated data/derived/recipient_psc_fy.csv and creates or replaces
data/derived/baseline_leader_share.csv. The leader has the largest pooled
positive obligations in FY2017–2021 within its PSC. Exact ties stop execution.
Different UEIs remain separate; the leader never changes in later years.
Annual shares use positive obligations, not net or cumulative obligations.
A leader receiving no positive obligations has share zero when its PSC total
is positive; a zero-total PSC/FY has undefined (blank) share.

Run validate_cleaning.py for the same sample first so absent input groups mean
zero positive obligations, rather than incomplete cleaning. No network calls
or changes to inputs. Requires only Python's standard library.
Use --input and --output for separate sample files.
"""

import argparse
from collections import defaultdict
import csv
from decimal import Decimal, InvalidOperation
from pathlib import Path
import re
import sys

import analysis_settings


DATA_DIR = Path(__file__).resolve().parents[1] / "data/derived"
INPUT_PATH = DATA_DIR / "recipient_psc_fy.csv"
OUTPUT_PATH = DATA_DIR / "baseline_leader_share.csv"


def calculate_leader_shares(amounts, codes, years):
    """Select fixed leaders and annual shares from validated recipient amounts."""
    baseline = {psc: defaultdict(Decimal) for psc in codes}
    totals = {(psc, year): Decimal(0) for psc in codes for year in years}
    for (uei, psc, year), dollars in amounts.items():
        totals[psc, year] += dollars
        if year in analysis_settings.BASELINE_YEARS:
            baseline[psc][uei] += dollars

    leaders = {}
    for psc in codes:
        if not baseline[psc]:
            raise ValueError(f"PSC {psc}: no positive baseline obligations; leader undefined")
        largest = max(baseline[psc].values())
        tied = sorted(uei for uei, dollars in baseline[psc].items() if dollars == largest)
        if len(tied) > 1:
            raise ValueError(f"PSC {psc}: exact baseline tie among {', '.join(tied)}")
        leaders[psc] = tied[0]

    results = []
    for (psc, year), total in sorted(totals.items()):
        leader_amount = amounts.get((leaders[psc], psc, year), Decimal(0))
        if total:
            share = leader_amount / total
            if not Decimal(0) <= share <= Decimal(1):
                raise ValueError(f"{psc}/FY{year}: share outside its valid range")
            share_text = format(share, "f")
        else:
            share_text = ""
        results.append([psc, year, leaders[psc], share_text])
    return results


def main():
    parser = argparse.ArgumentParser(description=f"Track fixed {analysis_settings.baseline_period()} recipient leaders")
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
    if not set(analysis_settings.BASELINE_YEARS).issubset(years):
        parser.error(f"Selected years must include the entire {analysis_settings.baseline_period()} baseline")
    if any(re.fullmatch(r"[A-Z0-9]{4}", code) is None for code in codes):
        parser.error("Each PSC must contain exactly four letters/digits")

    amounts = {}
    with args.input.open(encoding="utf-8", newline="") as source:
        reader = csv.DictReader(source)
        required = {"recipient_uei", "psc", "fiscal_year", "positive_obligations"}
        if required - set(reader.fieldnames or []):
            raise ValueError("Input is missing required columns")
        for line, row in enumerate(reader, start=2):
            uei = row["recipient_uei"]
            psc, year = row["psc"], int(row["fiscal_year"])
            key = (uei, psc, year)
            if psc not in codes or year not in years:
                raise ValueError(f"Line {line}: group outside selected sample")
            if not uei or key in amounts:
                raise ValueError(f"Line {line}: missing UEI or duplicate recipient/PSC/FY key")
            dollars = Decimal(row["positive_obligations"])
            if not dollars.is_finite() or dollars <= 0:
                raise ValueError(f"Line {line}: obligations must be finite and positive")
            amounts[key] = dollars

    # Resolve every leader before opening the output; never break ties arbitrarily.
    results = calculate_leader_shares(amounts, codes, years)
    undefined = sum(row[3] == "" for row in results)

    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w", encoding="utf-8", newline="") as target:
        writer = csv.writer(target)
        writer.writerow(["psc", "fiscal_year", "baseline_leader_uei", "baseline_leader_procurement_share"])
        writer.writerows(results)
    print(f"Selected {len(codes)} fixed recipient leaders using pooled "
          f"{analysis_settings.baseline_period()} positive obligations.")
    print(f"Wrote {len(results)} PSC/FY rows -> {args.output}")
    print(f"Baseline-leader procurement shares use the 0–1 scale; {undefined} are undefined.")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, TypeError, KeyError, InvalidOperation, csv.Error) as error:
        print(f"Baseline-leader calculation stopped: {error}", file=sys.stderr)
        sys.exit(1)
