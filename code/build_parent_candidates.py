"""Propose recipient/parent links using nonblank exact OR matches; never merge suppliers.

After separate execution approval, run from the repository root:
    .venv/bin/python code/build_parent_candidates.py

Defaults to saved FY2017-2025 awarding-DoD downloads for PSCs 1305/1310/1315.
Uses all prime transactions, regardless of obligation sign. Matches parent UEI,
parent DUNS, normalized parent name, recipient UEI, OR normalized recipient name.
Identifiers match only within their own field; invalid IDs and placeholder
names cannot create links. Name normalization changes case, punctuation, &,
and spacing only. No fuzzy scores, legal-suffix removal, or CAGE-based links.

Writes one row per directly matched pair to output/parent_link_candidates.csv.
Candidate components include transitive links for review, not confirmed ownership.
Multiple parent identifiers/names are flagged; they may reflect ownership changes
or reporting differences. Observation ranges are not ownership-effective dates.
Unlinked profiles are counted, not exported. No crosswalk, concentration changes,
downloads, or dependencies. Existing reports are never overwritten.
"""

import argparse
from collections import defaultdict
import csv
from datetime import date
from itertools import combinations
from pathlib import Path
import re
import sys
from zipfile import BadZipFile

from audit_parents import RAW_DIR, prime_rows
from raw_paths import raw_folder


FIELDS = ["recipient_uei", "recipient_name", "recipient_parent_uei",
          "recipient_parent_duns", "recipient_parent_name", "recipient_parent_name_raw", "cage_code"]
MATCH_FIELDS = ["recipient_parent_uei", "recipient_parent_duns", "recipient_parent_name",
                "recipient_uei", "recipient_name"]
PLACEHOLDERS = {"", "UNKNOWN", "NONE", "NA", "N A", "NOT AVAILABLE", "NOT APPLICABLE", "UNAVAILABLE"}
OUTPUT = Path(__file__).resolve().parents[1] / "output/parent_link_candidates.csv"


def match_value(field, value):
    if field.endswith("uei"):
        return value if re.fullmatch(r"[A-Z0-9]{12}", value) else ""
    if field.endswith("duns"):
        return value if re.fullmatch(r"\d{9}", value) and value != "000000000" else ""
    name = re.sub(r"[^A-Z0-9]+", " ", value.upper().replace("&", " AND ")).strip()
    return "" if name in PLACEHOLDERS else name


def main():
    parser = argparse.ArgumentParser(description="Build OR-based parent-link candidates for review")
    parser.add_argument("--fy", type=int, nargs="+", default=list(range(2017, 2026)))
    parser.add_argument("--psc", nargs="+", default=["1305", "1310", "1315"])
    parser.add_argument("--agency", choices=["awarding", "funding"], default="awarding")
    parser.add_argument("--output", type=Path, default=OUTPUT)
    args = parser.parse_args()
    years, codes = sorted(set(args.fy)), sorted(set(code.upper() for code in args.psc))
    if any(not 2001 <= year <= 9999 for year in years):
        parser.error("Fiscal years must be between 2001 and 9999")
    if any(not re.fullmatch(r"[A-Z0-9]{4}", code) for code in codes):
        parser.error("Each PSC must contain exactly four letters/digits")
    if args.output.exists():
        raise ValueError("Output exists; choose a new --output to preserve the previous report")

    observations = {}
    for year in years:
        source = raw_folder(RAW_DIR, year, codes, args.agency) / "download.zip"
        for row in prime_rows(source, set(FIELDS) | {"action_date"}):
            observed = date.fromisoformat(row["action_date"])
            fiscal_year = observed.year + (observed.month >= 10)
            if fiscal_year != year:
                raise ValueError(f"{source}: action date is outside requested fiscal year")
            profile = tuple((row[field] or "").strip() for field in FIELDS)
            record = observations.setdefault(profile, {"dates": [], "years": set()})
            record["dates"].append(observed.isoformat())
            record["years"].add(year)
    if not observations:
        raise ValueError("No prime observations found")
    profiles = sorted(observations)
    index, matches = defaultdict(list), defaultdict(list)
    for number, profile in enumerate(profiles):
        data = dict(zip(FIELDS, profile))
        for field in MATCH_FIELDS:
            value = match_value(field, data[field])
            if value:
                index[field, value].append(number)
    for (field, value), members in index.items():
        for pair in combinations(members, 2):
            matches[pair].append(field)

    # Connected components organize candidate chains; they never assign parents.
    roots = list(range(len(profiles)))

    def find(node):
        while roots[node] != node:
            roots[node] = roots[roots[node]]
            node = roots[node]
        return node

    for left, right in matches:
        roots[find(right)] = find(left)
    groups = defaultdict(list)
    for number in range(len(profiles)):
        groups[find(number)].append(number)
    component, flags = {}, {}
    for group_id, members in enumerate(sorted(groups.values(), key=min), 1):
        names = []
        for field in MATCH_FIELDS[:3]:
            values = {match_value(field, profiles[n][FIELDS.index(field)]) for n in members} - {""}
            if len(values) > 1:
                names.append(f"multiple_{field}")
        for number in members:
            component[number], flags[number] = group_id, ";".join(names)

    def describe(number, prefix):
        profile = profiles[number]
        record = observations[profile]
        data = dict(zip(FIELDS, profile))
        data.update(fiscal_years=";".join(map(str, sorted(record["years"]))),
                    first_observed_action_date=min(record["dates"]),
                    last_observed_action_date=max(record["dates"]))
        return {prefix + field: value for field, value in data.items()}

    columns = ["candidate_component", "review_flags", "matched_on", "left_profile", "right_profile"]
    details = FIELDS + ["fiscal_years", "first_observed_action_date", "last_observed_action_date"]
    columns += [side + field for side in ["left_", "right_"] for field in details]
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8", newline="") as target:
        writer = csv.DictWriter(target, fieldnames=columns)
        writer.writeheader()
        for (left, right), reasons in sorted(matches.items()):
            writer.writerow(dict(candidate_component=component[left], review_flags=flags[left],
                                 matched_on=";".join(reasons), left_profile=left + 1, right_profile=right + 1,
                                 **describe(left, "left_"), **describe(right, "right_")))
    unlinked = sum(len(members) == 1 for members in groups.values())
    print(f"Read {len(profiles)} distinct profiles; {len(matches)} direct candidate pairs; {unlinked} unlinked profiles.")
    print(f"Wrote review report -> {args.output}")
    print("Candidate links are not verified ownership. No supplier assignments or outcomes changed.")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError, BadZipFile, csv.Error) as error:
        print(f"Parent candidate report stopped: {error}", file=sys.stderr)
        sys.exit(1)
