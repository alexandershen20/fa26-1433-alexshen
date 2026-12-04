"""Rebuild an expanded sample's outcomes and regressions from saved inputs.

After separate execution approval, run from the repository root:
    .venv/bin/python code/run_analysis.py --sample SAMPLE.csv --labels REVIEWED_LABELS.csv --output-dir output/analysis_run
Or prepare binary exposure within the same run:
    .venv/bin/python code/run_analysis.py --sample SAMPLE.csv --model-labels MODEL_LABELS.csv --reviews HUMAN_DECISIONS.csv --output-dir output/analysis_run

Sample CSV requires unique four-character psc codes; other columns are allowed.
Reviewed labels require the same PSCs and exposed=0/1, with both groups present.
Alternatively supply --model-labels and optional --reviews. Recorded decisions
are validated before processing; unresolved Needs review cases stop the run.
Model labels require a completed classifier manifest with the selected sample's
exact input SHA-256. Defaults to manifest.json beside the labels; use
--classification-manifest when stored separately. Binary --labels is independent.
Defaults: FY2017-2025, awarding-agency DoD, recipient-UEI suppliers.
Requires completed downloader ZIPs and request.json records for the exact sample,
unless --download is supplied to fetch/reuse them within this workflow.
Add --plot to generate both figures after regression in the same run directory.
Plotting requires Matplotlib and pandas; a plotting failure leaves the run incomplete.
No model calls, label decisions, or corporate-parent consolidation.

All generated files and input snapshots go into a new output directory. Existing
pilot outputs are unchanged. Stops on the first failure and preserves the partial
run with its status. Analysis eligibility requires positive procurement in every
FY2017-2021 baseline year. All requested data/labels are retained; exclusions are
recorded in sample_coverage.csv. Never fills undefined outcomes or silently drops
additional categories.
"""

import argparse
import csv
from datetime import datetime, timezone
import hashlib
import io
import json
from pathlib import Path
import re
import subprocess
import sys

from prepare_exposure import prepare_labels
from download_usaspending import archive_metadata
from raw_paths import raw_folder
import analysis_settings
from classification_provenance import verify_label_bytes
from verify_replication_inputs import verify as verify_replication_bundle


ROOT = Path(__file__).resolve().parents[1]


def read_codes(path):
    content = path.read_bytes()
    reader = csv.DictReader(io.StringIO(content.decode("utf-8-sig"), newline=""))
    if "psc" not in (reader.fieldnames or []):
        raise ValueError(f"{path}: missing psc column")
    rows = list(reader)
    codes = [row["psc"] for row in rows]
    if not codes or any(not code or not re.fullmatch(r"[A-Z0-9]{4}", code) for code in codes):
        raise ValueError(f"{path}: require nonempty, four-character uppercase PSC codes")
    if len(codes) != len(set(codes)):
        raise ValueError(f"{path}: duplicate PSC codes")
    return content, rows, sorted(codes)


def verify_classification_sample(manifest_path, sample_bytes):
    """Require a completed classifier run made from these exact sample bytes."""
    if not manifest_path.is_file():
        raise ValueError(f"Missing classifier manifest: {manifest_path}; keep labels with their "
                         "manifest.json or supply --classification-manifest")
    content = manifest_path.read_bytes()
    manifest = json.loads(content)
    if manifest.get("status") != "complete":
        raise ValueError("Classifier manifest must describe a complete run")
    if not manifest.get("input_sha256"):
        raise ValueError("Classifier manifest has no input_sha256")
    if manifest["input_sha256"] != hashlib.sha256(sample_bytes).hexdigest():
        raise ValueError("Classifier input SHA-256 differs from the selected sample; "
                         "use the original matching sample or classify the selected sample")
    return content


def verify_archived_classification(sample_path, labels_path, classifier_path, inventory_path):
    """Verify historical labels without adding fingerprints to archived manifests."""
    root = labels_path.resolve().parent.parent
    inventory_bytes = inventory_path.read_bytes()
    inventory = json.loads(inventory_bytes)
    listed = {entry["path"] for entry in inventory["files"]}
    for path in (sample_path, labels_path, classifier_path):
        relative = path.resolve().relative_to(root).as_posix()
        if relative not in listed:
            raise ValueError(f"Historical classification input is not listed in bundle inventory: {relative}")
    verify_replication_bundle(root, inventory_path)
    return inventory_bytes


def validate_downloads(raw, years, codes, agency):
    """Check request filters and return fingerprints of every actual saved ZIP."""
    inputs = []
    for year in years:
        folder = raw_folder(raw, year, codes, agency)
        if not (folder / "download.zip").is_file():
            raise ValueError(f"Missing saved download: {folder / 'download.zip'}; use --download to obtain it")
        request_bytes = (folder / "request.json").read_bytes()
        record = json.loads(request_bytes)
        request = record["request"]
        expected = {
            "filters": {"award_type_codes": ["A", "B", "C", "D"], "psc_codes": codes,
                        "time_period": [{"start_date": f"{year - 1}-10-01", "end_date": f"{year}-09-30",
                                         "date_type": "action_date"}],
                        "agencies": [{"type": agency, "tier": "toptier", "name": "Department of Defense"}]},
            "file_format": "csv",
        }
        if request != expected:
            raise ValueError(f"{folder}: saved download request differs from selected sample")
        metadata = archive_metadata(folder / "download.zip")
        saved = record.get("archive", {})
        if saved.get("sha256") and saved["sha256"] != metadata["sha256"]:
            raise ValueError(f"{folder}: ZIP differs from its recorded SHA-256")
        inputs.append({"fiscal_year": year, "path": str((folder / "download.zip").resolve()),
                       **metadata, "retrieved_at_utc": saved.get("retrieved_at_utc"),
                       "request_path": str((folder / "request.json").resolve()),
                       "request_sha256": hashlib.sha256(request_bytes).hexdigest()})
    return inputs


def select_analysis_sample(output, codes):
    """Select on baseline coverage only, after cleaned positive amounts validate."""
    with (output / "recipient_psc_fy.csv").open(encoding="utf-8", newline="") as source:
        baseline = {(row["psc"], int(row["fiscal_year"])) for row in csv.DictReader(source)
                    if int(row["fiscal_year"]) in analysis_settings.BASELINE_YEARS}
    missing = {code: sorted(year for year in analysis_settings.BASELINE_YEARS if (code, year) not in baseline)
               for code in codes}
    eligible = [code for code in codes if not missing[code]]
    with (output / "sample_coverage.csv").open("x", encoding="utf-8", newline="") as target:
        writer = csv.DictWriter(target, fieldnames=["psc", "included", "missing_baseline_years"])
        writer.writeheader()
        writer.writerows({"psc": code, "included": int(code in eligible),
                          "missing_baseline_years": ";".join(map(str, missing[code]))} for code in codes)
    if not eligible:
        raise ValueError("No PSC has positive procurement in every baseline year; see sample_coverage.csv")
    for original, selected in [("sample.csv", "analysis_sample.csv"),
                               ("reviewed_exposure.csv", "analysis_exposure.csv"),
                               ("recipient_psc_fy.csv", "analysis_recipient_psc_fy.csv")]:
        with (output / original).open(encoding="utf-8-sig", newline="") as source:
            reader = csv.DictReader(source)
            with (output / selected).open("x", encoding="utf-8", newline="") as target:
                writer = csv.DictWriter(target, fieldnames=reader.fieldnames)
                writer.writeheader()
                writer.writerows(row for row in reader if row["psc"] in eligible)
    _, labels, _ = read_codes(output / "analysis_exposure.csv")
    if {row["exposed"] for row in labels} != {"0", "1"}:
        raise ValueError("Baseline-eligible sample lacks both exposure groups; see sample_coverage.csv")
    print(f"Baseline coverage: {len(eligible)} PSCs included; {len(codes) - len(eligible)} excluded.")
    print("Exclusions recorded in sample_coverage.csv; full inputs and cleaned data retained.")
    return eligible


def main():
    parser = argparse.ArgumentParser(description="Run sample-driven outcome construction and regressions")
    parser.add_argument("--sample", type=Path, required=True)
    label_input = parser.add_mutually_exclusive_group(required=True)
    label_input.add_argument("--labels", type=Path, help="Already-prepared binary exposure CSV")
    label_input.add_argument("--model-labels", type=Path, help="Saved three-category model labels")
    parser.add_argument("--classification-manifest", type=Path,
                        help="Classifier manifest; defaults to manifest.json beside --model-labels")
    parser.add_argument("--replication-manifest", type=Path,
                        help="Trusted bundle inventory for historical labels without a classifier output hash")
    parser.add_argument("--reviews", type=Path, help="Human decisions to apply with --model-labels")
    parser.add_argument("--output-dir", type=Path, required=True, help="New directory for this run")
    parser.add_argument("--raw-dir", type=Path, default=ROOT / "data/raw/usaspending")
    parser.add_argument("--download", action="store_true", help="Fetch/reuse the exact sample's USAspending downloads")
    parser.add_argument("--plot", action="store_true", help="Generate both figures after successful regression")
    parser.add_argument("--fy", type=int, nargs="+", default=list(range(2017, 2026)))
    parser.add_argument("--agency", choices=["awarding", "funding"], default="awarding")
    args = parser.parse_args()
    if args.reviews and not args.model_labels:
        parser.error("--reviews requires --model-labels")
    if args.classification_manifest and not args.model_labels:
        parser.error("--classification-manifest requires --model-labels")
    if args.replication_manifest and not args.model_labels:
        parser.error("--replication-manifest requires --model-labels")
    output, raw = args.output_dir.resolve(), args.raw_dir.resolve()
    if output.exists():
        parser.error("Output directory exists; select a new --output-dir")
    years = sorted(set(args.fy))
    if any(not 2001 <= year <= 9999 for year in years):
        parser.error("Fiscal years must be between 2001 and 9999")
    required_years = set(analysis_settings.BASELINE_YEARS) | {
        analysis_settings.REFERENCE_YEAR, analysis_settings.TRANSITION_YEAR,
    }
    if years != list(range(min(years), max(years) + 1)) or not required_years.issubset(years):
        parser.error(f"Require consecutive fiscal years including the {analysis_settings.baseline_period()} "
                     f"baseline and regression years FY{analysis_settings.REFERENCE_YEAR} "
                     f"and FY{analysis_settings.TRANSITION_YEAR}")
    sample_bytes, _, codes = read_codes(args.sample)
    sources = {"sample": (args.sample, sample_bytes, "sample.csv")}
    if args.model_labels:
        classification_manifest = args.classification_manifest or args.model_labels.parent / "manifest.json"
        classification_bytes = verify_classification_sample(classification_manifest, sample_bytes)
        classification = json.loads(classification_bytes)
        model_bytes = args.model_labels.read_bytes()
        if args.replication_manifest:
            inventory_bytes = verify_archived_classification(
                args.sample, args.model_labels, classification_manifest, args.replication_manifest)
            sources["replication_manifest"] = (args.replication_manifest, inventory_bytes, "replication_manifest.json")
        # Historical inventories provide the missing output fingerprint. If a
        # classifier hash exists, it must agree even on the bundle workflow.
        if not args.replication_manifest or classification.get("outputs", {}).get("labels", {}).get("sha256"):
            verify_label_bytes(classification, model_bytes)
        sources["classification_manifest"] = (classification_manifest, classification_bytes,
                                               "classification_manifest.json")
        labels = prepare_labels(args.model_labels, args.reviews)
        label_codes = sorted(row["psc"] for row in labels)
        sources["model_labels"] = (args.model_labels, model_bytes, "model_labels.csv")
        if args.reviews:
            sources["human_decisions"] = (args.reviews, args.reviews.read_bytes(), "human_decisions.csv")
    else:
        label_bytes, labels, label_codes = read_codes(args.labels)
        sources["binary_labels"] = (args.labels, label_bytes, "reviewed_exposure.csv")
    # The shared preparation function returns integers; CSV inputs contain strings.
    exposure = [str(row.get("exposed", "")) for row in labels]
    if codes != label_codes or any(value not in {"0", "1"} for value in exposure):
        raise ValueError("Reviewed labels must cover exactly the sample with exposed=0/1")
    if set(exposure) != {"0", "1"}:
        raise ValueError("Both exposure groups are required; suitability labels alone cannot be used")

    raw_inputs = validate_downloads(raw, years, codes, args.agency) if not args.download else []

    sample_args = ["--fy", *map(str, years), "--psc", *codes]
    raw_args = ["--agency", args.agency, "--raw-dir", raw]
    recipient = output / "recipient_psc_fy.csv"
    concentration = output / "psc_fy_concentration.csv"
    leaders = output / "baseline_leader_share.csv"
    panel = output / "outcome_panel.csv"
    steps = [
        ("test_concentration.py", []),
        ("test_baseline_leader.py", []),
        ("clean_usaspending.py", sample_args + raw_args + ["--output", recipient]),
        ("validate_cleaning.py", sample_args + raw_args + ["--input", recipient]),
        ("select_analysis_sample", []),
    ]
    if args.download:
        steps.insert(2, ("download_usaspending.py", sample_args + raw_args))
    if args.model_labels:
        prepare_args = ["--labels", output / "model_labels.csv", "--output", output / "reviewed_exposure.csv"]
        if args.reviews:
            prepare_args += ["--reviews", output / "human_decisions.csv"]
        steps.insert(0, ("prepare_exposure.py", prepare_args))
    manifest = {
        "status": "started", "started_at_utc": datetime.now(timezone.utc).isoformat(),
        "pscs": codes, "fiscal_years": years, "agency": args.agency,
        "supplier_definition": "recipient_uei", "raw_dir": str(raw), "download_requested": args.download,
        "plot_requested": args.plot,
        "raw_inputs": raw_inputs,
        "baseline_years": list(analysis_settings.BASELINE_YEARS),
        "eligibility_rule": f"Positive procurement in each {analysis_settings.baseline_period()} baseline year",
        "inputs": {name: {"path": str(path.resolve()), "sha256": hashlib.sha256(content).hexdigest()}
                   for name, (path, content, snapshot) in sources.items()},
        "python": sys.version, "completed_steps": [],
    }
    output.mkdir(parents=True, exist_ok=False)
    for path, content, snapshot in sources.values():
        (output / snapshot).write_bytes(content)
    total_steps = len(steps) + 4 + int(args.plot)
    try:
        for number, (script, arguments) in enumerate(steps, 1):
            manifest["current_step"] = script
            print(f"[{number}/{total_steps}] {script}", flush=True)
            if script == "select_analysis_sample":
                eligible = select_analysis_sample(output, codes)
                manifest["analysis_pscs"] = eligible
                manifest["excluded_pscs"] = sorted(set(codes) - set(eligible))
                analysis_args = ["--fy", *map(str, years), "--psc", *eligible]
                analysis_recipient = output / "analysis_recipient_psc_fy.csv"
                steps.extend([
                    ("calculate_concentration.py", analysis_args + ["--input", analysis_recipient, "--output", concentration]),
                    ("calculate_baseline_leader.py", analysis_args + ["--input", analysis_recipient, "--output", leaders]),
                    ("build_outcome_panel.py", ["--concentration", concentration, "--leaders", leaders, "--output", panel]),
                    ("run_regressions.py", ["--panel", panel, "--labels", output / "analysis_exposure.csv",
                                            "--output-dir", output / "regressions"]),
                ])
                if args.plot:
                    steps.append(("plot_results.py", ["--run-dir", output]))
                manifest["completed_steps"].append(script)
                continue
            subprocess.run([sys.executable, "-B", str(ROOT / "code" / script), *map(str, arguments)],
                           cwd=ROOT, check=True)
            if script == "download_usaspending.py":
                manifest["raw_inputs"] = validate_downloads(raw, years, codes, args.agency)
            manifest["completed_steps"].append(script)
        manifest["status"] = "complete"
    finally:
        if manifest["status"] != "complete":
            manifest["status"] = "incomplete"
        manifest["finished_at_utc"] = datetime.now(timezone.utc).isoformat()
        (output / "run_manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(f"Analysis complete -> {output / 'regressions'}")
    if args.plot:
        print(f"Figures -> {output / 'figures'}")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError, csv.Error, subprocess.CalledProcessError, KeyboardInterrupt) as error:
        print(f"Analysis stopped: {error}", file=sys.stderr)
        sys.exit(1)
