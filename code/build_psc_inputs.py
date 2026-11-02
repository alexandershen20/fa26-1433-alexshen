"""Extract PSC information by explicit codes, two-character groups, or all codes.

After separate execution approval, run from the repository root, for example:
    .venv/bin/python code/build_psc_inputs.py --psc 1305 1310 --output data/derived/selected_pscs.csv
    .venv/bin/python code/build_psc_inputs.py --groups 13 14 --output data/derived/groups_13_14.csv
    .venv/bin/python code/build_psc_inputs.py --all --output data/derived/all_pscs.csv

--source selects a saved workbook with the same October 2020 sheet and columns;
the default is data/raw/psc_october_2020.xlsx. Selection uses entries active on
October 30, 2020. Group headings are excluded; four-character codes are retained.
--output selects the CSV destination; existing files are never overwritten.
The default destination is data/derived/psc_classification_inputs.csv.
Definition combines the full description, inclusions, exclusions, and notes.
No downloads, model calls, procurement outcomes, or exposure assignments.
Uses only Python's standard library; the XLSX reader targets this source layout.

Source: https://www.acquisition.gov/sites/default/files/manual/PSC%20October%202020.xlsx
Downloaded and inspected October 28, 2026.
Original SHA-256: 54ec6260ddb3553cb5d0cc579fe7072f7e7b503bb9a0c6a7364c484a9ffd1459
"""

import argparse
import csv
from datetime import date, timedelta
import hashlib
from pathlib import Path, PurePosixPath
import re
import sys
import xml.etree.ElementTree as ET
from zipfile import BadZipFile, ZipFile


ROOT = Path(__file__).resolve().parents[1]
INPUT_PATH = ROOT / "data/raw/psc_october_2020.xlsx"
OUTPUT_PATH = ROOT / "data/derived/psc_classification_inputs.csv"
AS_OF = date(2020, 10, 30)
SHEET_NAME = "PSC as of 10-30-2020"
NS = {"s": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
HEADERS = [
    "PSC CODE", "PRODUCT AND SERVICE CODE NAME", "START DATE", "END DATE",
    "PRODUCT AND SERVICE CODE FULL NAME (DESCRIPTION)",
    "PRODUCT AND SERVICE CODE INCLUDES", "PRODUCT AND SERVICE CODE EXCLUDES",
    "PRODUCT AND SERVICE CODE NOTES",
]


def read_rows(path):
    """Yield A:H values from the named sheet, resolving XLSX shared strings."""
    with ZipFile(path) as archive:
        workbook = ET.fromstring(archive.read("xl/workbook.xml"))
        properties = workbook.find("s:workbookPr", NS)
        if properties is not None and properties.get("date1904") in {"1", "true"}:
            raise ValueError("Unsupported workbook date system: expected Excel 1900 dates")
        sheets = [s for s in workbook.findall("s:sheets/s:sheet", NS)
                  if s.get("name") == SHEET_NAME]
        if len(sheets) != 1:
            raise ValueError(f"Expected exactly one sheet named {SHEET_NAME!r}")
        relationship_id = sheets[0].get(
            "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id")
        relationships = ET.fromstring(archive.read("xl/_rels/workbook.xml.rels"))
        targets = [r.get("Target") for r in relationships if r.get("Id") == relationship_id]
        if len(targets) != 1 or not targets[0]:
            raise ValueError("Missing or ambiguous worksheet relationship")
        target = targets[0]
        sheet_path = target.lstrip("/") if target.startswith("/") else str(
            PurePosixPath("xl") / target)
        strings = []
        if "xl/sharedStrings.xml" in archive.namelist():
            shared = ET.fromstring(archive.read("xl/sharedStrings.xml"))
            strings = ["".join(t.text or "" for t in item.findall(".//s:t", NS))
                       for item in shared.findall("s:si", NS)]
        sheet = ET.fromstring(archive.read(sheet_path))
        for row in sheet.findall("s:sheetData/s:row", NS):
            values = [""] * len(HEADERS)
            for cell in row.findall("s:c", NS):
                column = re.sub(r"\d", "", cell.get("r", ""))
                if column not in list("ABCDEFGH"):
                    continue
                if cell.find("s:f", NS) is not None:
                    raise ValueError(f"Unexpected formula in source cell {cell.get('r')}")
                value = cell.findtext("s:v", default="", namespaces=NS)
                if cell.get("t") == "s":
                    value = strings[int(value)]
                elif cell.get("t") == "inlineStr":
                    value = "".join(t.text or "" for t in cell.findall("s:is//s:t", NS))
                values[ord(column) - ord("A")] = value.strip()
            yield row.get("r"), values


def excel_date(value):
    """Decode dates in the inspected workbook's Excel 1900 date system."""
    serial = float(value)
    if not serial.is_integer() or serial < 61:
        raise ValueError(f"Unexpected Excel date value: {value!r}")
    return date(1899, 12, 30) + timedelta(days=int(serial))


def select_rows(rows, codes=None, groups=None):
    """Select active four-character entries; None/None selects the whole catalog."""
    selected = {}
    header_found = False
    for row_number, values in rows:
        if not header_found:
            if values[0] == HEADERS[0]:
                if values != HEADERS:
                    raise ValueError("Source columns differ from the inspected workbook layout")
                header_found = True
            continue
        code, title, start, end, description, includes, excludes, notes = values
        if not re.fullmatch(r"[A-Z0-9]{4}", code):
            continue
        if codes is not None and code not in codes:
            continue
        if groups is not None and code[:2] not in groups:
            continue
        end_date = excel_date(end) if end else None
        if end_date is not None and end_date < AS_OF:
            continue
        if not start:
            raise ValueError(f"Row {row_number}: missing start date for {code}")
        start_date = excel_date(start)
        if end_date is not None and end_date < start_date:
            raise ValueError(f"Row {row_number}: end date precedes start date for {code}")
        if start_date > AS_OF:
            continue
        if code in selected:
            raise ValueError(f"Multiple entries active on {AS_OF} for PSC {code}")
        if not title or not description:
            raise ValueError(f"Row {row_number}: missing title or full description for {code}")
        parts = [description]
        for label, text in [("Includes", includes), ("Excludes", excludes), ("Notes", notes)]:
            if text:
                parts.append(f"{label}: {text}")
        selected[code] = {"psc": code, "title": title, "definition": "\n".join(parts)}

    if not header_found:
        raise ValueError("PSC column header not found")
    found = set(selected) if codes is not None else {code[:2] for code in selected}
    missing = sorted(set(codes or groups or []) - found)
    if missing:
        raise ValueError(f"No entry active on {AS_OF} for requested codes/groups: {', '.join(missing)}")
    if not selected:
        raise ValueError(f"No matching four-character PSCs active on {AS_OF}")
    return [selected[code] for code in sorted(selected)]


def write_csv(path, rows):
    """Write validated records without replacing an existing file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8", newline="") as target:
        writer = csv.DictWriter(target, fieldnames=["psc", "title", "definition"])
        writer.writeheader()
        writer.writerows(rows)


def main():
    parser = argparse.ArgumentParser(description="Extract PSC information from a saved catalog")
    selection = parser.add_mutually_exclusive_group(required=True)
    selection.add_argument("--psc", nargs="+", help="Explicit four-character PSC codes")
    selection.add_argument("--groups", nargs="+", help="Two-character PSC group prefixes")
    selection.add_argument("--all", action="store_true", help="All active four-character PSCs")
    parser.add_argument("--source", type=Path, default=INPUT_PATH)
    parser.add_argument("--output", type=Path, default=OUTPUT_PATH)
    args = parser.parse_args()
    for values, length in [(args.psc, 4), (args.groups, 2)]:
        if values is not None:
            values[:] = [value.upper() for value in values]
            if len(values) != len(set(values)) or any(
                re.fullmatch(rf"[A-Z0-9]{{{length}}}", value) is None for value in values
            ):
                parser.error(f"Selections must be unique {length}-character letter/digit codes")
    if args.output.exists():
        parser.error("Output already exists; choose a new --output to preserve it")
    rows = select_rows(read_rows(args.source), args.psc, args.groups)
    write_csv(args.output, rows)
    print(f"Selected exactly one entry per PSC active on {AS_OF}.")
    print(f"Source: {args.source}; SHA-256: {hashlib.sha256(args.source.read_bytes()).hexdigest()}")
    print(f"Wrote {len(rows)} classifier input rows -> {args.output}")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError, IndexError, OverflowError, BadZipFile, ET.ParseError, csv.Error) as error:
        print(f"PSC input extraction stopped: {error}", file=sys.stderr)
        sys.exit(1)
