# Raw data

This directory holds original source files. `.gitignore` excludes its contents
except this README. Preserve the files separately from Git if exact replication
is required. The analysis scripts read saved inputs without modifying them.

For the completed Group 13/14 run, the unchanged FY2017–2025 ZIPs and request
records are available in the
[replication bundle](../../replication/groups_13_14_20261102_173631/README.md);
That guide provides the release location, download commands, and checksum
commands. Each ZIP has a SHA-256 in
the committed manifest; original retrieval timestamps were not recorded and
are marked unknown. The preserved extracts reproduce the saved results without
contacting USAspending for a revised download.

## USAspending transaction downloads

`code/download_usaspending.py` contacts `https://api.usaspending.gov` using the
transaction-download and download-status endpoints. Its request specifies:

- Department of Defense as either awarding or funding toptier agency, selected
  explicitly with `--agency`.
- Prime-contract award types A/B/C/D.
- An explicit list of four-character PSCs.
- `action_date` between October 1 of the prior calendar year and September 30
  of the selected fiscal year.
- CSV format, with no obligation-sign filter.

For the original three-PSC pilot, run from the repository root:

```bash
.venv/bin/python code/download_usaspending.py --fy 2017 2018 2019 2020 2021 2022 2023 2024 2025 --psc 1305 1310 1315 --agency awarding
```

For each year, the downloader saves files under the default
`data/raw/usaspending/` root:

```text
fy2017_awarding_1305-1310-1315/
    download.zip
    request.json
```

Folder PSCs are uppercased, deduplicated, and sorted. Expanded-sample folder
names contain the entire selected code list, not just the group prefixes.
`--raw-dir` selects another root. `run_analysis.py --download` invokes the same
downloader using the sample CSV's codes, selected years, agency, and raw root.
When the folder name would exceed 255 bytes, all downloaders and readers use
`fyYEAR_AGENCY_psc-sha256-DIGEST` instead. The digest is the full SHA-256 of
the sorted, deduplicated, hyphen-joined PSC list; `request.json` retains the full
list. Existing shorter folder names, including the release bundle, are preserved.

`request.json` records the request payload and returned job file name/URL.
New downloader runs also store an `archive` record with the ZIP's SHA-256,
byte count, UTC fingerprint time, and UTC retrieval time for a newly saved ZIP.
Reusing a ZIP preserves a recorded retrieval time; for historical ZIPs without
one, it records `retrieved_at_utc: null` rather than inferring a time from the
filesystem or download-job name. Reuse rejects a ZIP that differs from its
previously recorded fingerprint. The expanded runner independently hashes every
ZIP it uses, including reused and historical files, and saves these records
under `raw_inputs` in the run manifest without editing the raw files.
An existing record must match the requested filters. Completed ZIPs are reused
after checking that a CSV exists and archive integrity passes. A new transfer
uses `download.zip.part` and is renamed only after checks pass. Interrupted
transfers restart; saved jobs and completed years are reused on rerun. A corrupt
existing ZIP stops execution rather than being silently replaced.
An existing ZIP without `request.json` also stops before contacting USAspending,
leaving the ZIP untouched. Restore its original matching record, or download a
new extract into a separate directory using `--raw-dir`; a new request record
cannot establish the source of an older ZIP.

For a provider-reported failed job with no `download.zip`, preserve only that
year's `request.json` under an unused backup name (for example,
`request.failed-1.json`) and rerun the same download command. That submits a
fresh job for the failed year while reusing completed years. Keep each completed
ZIP's request record in place. See the
[failed-job recovery steps](../../code/README.md#recover-a-failed-download-job)
for exact instructions, including recovery during an expanded analysis run.

ZIP integrity does not validate source coverage. Cleaning separately checks
transaction keys, recipient UEIs, PSCs, dates, and amounts. The ZIP may contain
prime-transaction and subaward CSVs; the cleaner reads only CSV members whose
names contain `PrimeTransactions`. It uses `federal_action_obligation`, not
cumulative award obligations. Positive, zero, and negative transactions remain
in the raw download; only positive values enter the analysis sums.

Do not combine overlapping pilot/expanded or awarding/funding extracts.
The scripts read the exact combined-PSC folder for each selected year.
USAspending records can be revised, so a later live download may differ from
these saved inputs. The locally inspected raw transaction folders contain the
38-PSC Group 13/14 extracts for FY2017–2025; the pilot runner still requires
its separate three-PSC folders to be present or downloaded.

## PSC catalog

`code/build_psc_inputs.py` defaults to `data/raw/psc_october_2020.xlsx`. Its
source docstring records this URL:

[October 2020 PSC workbook](https://www.acquisition.gov/sites/default/files/manual/PSC%20October%202020.xlsx)

The script docstring records download/inspection on October 28, 2026 and an
original SHA-256 of
`54ec6260ddb3553cb5d0cc579fe7072f7e7b503bb9a0c6a7364c484a9ffd1459`.
The extractor prints the hash of the file it actually reads; it does not enforce
that original hash. It reads the named `PSC as of 10-30-2020` sheet, expects the
specific A:H header layout, and selects entries active on October 30, 2020.
It does not download the workbook. Use `--source` for a saved workbook with the
same layout. See [code/README.md](../../code/README.md) for selection options.

## Background material

`UKRAINE-INFOGRAPHIC-15JAN2024.pdf` is saved background material. The previous
source note identifies the first attachment at this
[DoD release](https://www.war.gov/News/Releases/Release/Article/3675738/infographic-ukraine-security-assistance-contract-actions-industrial-base-invest/)
and records an access date of `10-06-2026` (format unspecified in that note).
No Python script in this repository reads this PDF or uses it to assign
suitability labels. The classifier uses the selected PSC descriptions and its
prompt instead.
