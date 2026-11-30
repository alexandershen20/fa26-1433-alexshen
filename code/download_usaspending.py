"""Download DoD contract transactions for explicit fiscal years and PSC codes.

Example, from the repository root:
    .venv/bin/python code/download_usaspending.py --fy 2021 --psc 1305 1310 1315 --agency awarding

For multiple years, list them after --fy (for example, --fy 2020 2021 2022).
Years run sequentially. Completed ZIPs are checked and reused. If a year fails,
the script stops; repeat the same command to reuse completed work and resume.
For a provider-reported failed job, preserve its request.json under a different
name (only when download.zip is absent), then rerun to submit a fresh job.

Requires only Python's standard library. Saves the unchanged ZIP and a small
request/job record in data/raw/usaspending/. Repeat the command to resume.
New ZIPs record SHA-256, size, and UTC retrieval time in request.json. Reuse
preserves known retrieval times and leaves historical unknown times as null.
Use --raw-dir to select another raw-data root.
The ZIP may include subawards; those are not prime-contract transactions.

API documentation checked 2026-10-23:
https://api.usaspending.gov/docs/endpoints
https://github.com/fedspendingtransparency/usaspending-api/blob/master/usaspending_api/api_contracts/contracts/v2/download/transactions.md
https://github.com/fedspendingtransparency/usaspending-api/blob/master/usaspending_api/api_contracts/contracts/v2/download/status.md
https://github.com/fedspendingtransparency/usaspending-api/blob/master/usaspending_api/api_contracts/search_filters.md
"""

import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import sys
import time
from urllib.parse import urlencode, urljoin
from urllib.request import Request, urlopen
import zipfile

from raw_paths import raw_folder

BASE_URL = "https://api.usaspending.gov"
RAW_DIR = Path(__file__).resolve().parents[1] / "data/raw/usaspending"


def archive_metadata(path):
    """Fingerprint the saved ZIP without changing it."""
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for block in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(block)
    return {"sha256": digest.hexdigest(), "bytes": path.stat().st_size}


def record_archive(record_path, record, archive, retrieved_at_utc=None):
    metadata = archive_metadata(archive)
    saved = record.get("archive", {})
    if retrieved_at_utc is None and saved.get("sha256") and saved["sha256"] != metadata["sha256"]:
        raise ValueError(f"{archive}: ZIP differs from its recorded SHA-256")
    metadata["retrieved_at_utc"] = retrieved_at_utc or saved.get("retrieved_at_utc")
    metadata["fingerprinted_at_utc"] = datetime.now(timezone.utc).isoformat()
    record["archive"] = metadata
    temporary_record = record_path.with_suffix(".json.tmp")
    temporary_record.write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
    temporary_record.replace(record_path)


def api_json(url, payload=None):
    headers = {"Accept": "application/json"}
    data = None
    if payload is not None:
        headers["Content-Type"] = "application/json"
        data = json.dumps(payload).encode("utf-8")
    with urlopen(Request(url, data=data, headers=headers), timeout=60) as response:
        return json.load(response)


def check_zip(path):
    """Detect incomplete/corrupt archives, without extracting or changing them."""
    with zipfile.ZipFile(path) as bundle:
        if not any(name.lower().endswith(".csv") for name in bundle.namelist()):
            raise ValueError("Download contains no CSV files")
        bad_member = bundle.testzip()
        if bad_member:
            raise ValueError(f"Corrupt ZIP member: {bad_member}")


def main():
    parser = argparse.ArgumentParser(description="Download DoD contract transactions by fiscal year")
    parser.add_argument("--fy", type=int, nargs="+", required=True, help="Fiscal years, e.g. 2020 2021 2022")
    parser.add_argument("--psc", nargs="+", required=True, help="Four-character PSC codes")
    parser.add_argument("--agency", choices=["awarding", "funding"], required=True)
    parser.add_argument("--raw-dir", type=Path, default=RAW_DIR)
    args = parser.parse_args()
    if any(not 2001 <= year <= 9999 for year in args.fy):
        parser.error("Each fiscal year must be between 2001 and 9999")
    codes = sorted(set(code.upper() for code in args.psc))
    if any(re.fullmatch(r"[A-Z0-9]{4}", code) is None for code in codes):
        parser.error("Each PSC must contain exactly four letters/digits")

    for year in sorted(set(args.fy)):
        download_year(year, codes, args.agency, args.raw_dir)


def download_year(year, codes, agency, raw_dir=RAW_DIR):
    start, end = f"{year - 1}-10-01", f"{year}-09-30"
    payload = {
        "filters": {
            "award_type_codes": ["A", "B", "C", "D"],
            "time_period": [{"start_date": start, "end_date": end, "date_type": "action_date"}],
            "psc_codes": codes,
            "agencies": [{"type": agency, "tier": "toptier", "name": "Department of Defense"}],
        },
        "file_format": "csv",
    }
    # No amount filter: request positive, zero, and negative obligations.
    folder = raw_folder(raw_dir, year, codes, agency)
    folder.mkdir(parents=True, exist_ok=True)
    archive = folder / "download.zip"
    record_path = folder / "request.json"
    print(f"FY{year}: {start} through {end}; PSCs {', '.join(codes)}; {agency} DoD", flush=True)

    if archive.exists() and not record_path.exists():
        raise ValueError(
            f"{archive}: existing ZIP has no matching request.json. "
            "Restore its original matching request record, or use --raw-dir "
            "with a separate directory to fetch a new extract. Existing ZIP left untouched."
        )

    if record_path.exists():
        record = json.loads(record_path.read_text(encoding="utf-8"))
        if record["request"] != payload:
            raise ValueError("Saved request differs from current inputs")
    else:
        job = api_json(BASE_URL + "/api/v2/download/transactions/", payload)
        record = {"request": payload, "file_name": job["file_name"], "file_url": job["file_url"]}
        record_path.write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")

    if archive.exists():
        check_zip(archive)
        record_archive(record_path, record, archive)
        print(f"Existing ZIP passed integrity check: {archive}")
        return

    status_url = BASE_URL + "/api/v2/download/status/?" + urlencode({"file_name": record["file_name"]})
    previous_state = None
    while True:
        status = api_json(status_url)
        state = status["status"]
        if state != previous_state:
            print(f"Download job: {state}", flush=True)
            previous_state = state
        if state == "finished":
            break
        if state == "failed":
            raise ValueError(
                f"USAspending job failed: {status.get('message')}. Saved request: {record_path}. "
                f"To start a fresh job, confirm {archive} is absent, then move only this "
                "request.json aside to an unused name such as request.failed-1.json and rerun "
                "the same download command. Keep records for completed ZIPs in place; "
                "completed years will be reused. See code/README.md, Recover a failed download job."
            )
        if state not in {"ready", "running"}:
            raise ValueError(f"Unrecognized job status: {state}")
        time.sleep(10)

    file_url = urljoin(BASE_URL, status.get("file_url") or record["file_url"])
    temporary = folder / "download.zip.part"
    # An interrupted transfer restarts; only a checked ZIP gets the final name.
    with urlopen(file_url, timeout=60) as response, temporary.open("wb") as target:
        for block in iter(lambda: response.read(1024 * 1024), b""):
            target.write(block)
    check_zip(temporary)
    temporary.replace(archive)
    record_archive(record_path, record, archive, datetime.now(timezone.utc).isoformat())
    print(f"Saved ZIP ({archive.stat().st_size:,} bytes): {archive}")
    print("ZIP integrity passed. Transaction dates, PSCs, and source coverage are not yet validated.")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("Stopped. Repeat the command to resume a saved job.", file=sys.stderr)
        sys.exit(1)
    except (OSError, ValueError, KeyError, zipfile.BadZipFile) as error:
        print(f"Download stopped: {error}", file=sys.stderr)
        sys.exit(1)
