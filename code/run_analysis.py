"""Rebuild an expanded sample's outcomes and regressions from saved inputs.

After separate execution approval, run from the repository root:
    .venv/bin/python code/run_analysis.py --sample SAMPLE.csv --labels REVIEWED_LABELS.csv --output-dir output/analysis_run
Or prepare binary exposure within the same run:
    .venv/bin/python code/run_analysis.py --sample SAMPLE.csv --model-labels MODEL_LABELS.csv --reviews HUMAN_DECISIONS.csv --output-dir output/analysis_run

Sample CSV requires unique four-character psc codes; other columns are allowed.
Reviewed labels require the same PSCs and exposed=0/1, with both groups present.
Alternatively supply --model-labels and optional --reviews. Recorded decisions
are validated before processing; unresolved Needs review cases stop the run.
Defaults: FY2017-2025, awarding-agency DoD, recipient-UEI suppliers.
Requires completed downloader ZIPs and request.json records for the exact sample.
No downloads, model calls, label decisions, or corporate-parent consolidation.

All generated files and input snapshots go into a new output directory. Existing
pilot outputs are unchanged. Stops on the first failure and preserves the partial
run with its status. Never fills undefined outcomes or silently drops categories.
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


def main():
    parser = argparse.ArgumentParser(description="Run sample-driven outcome construction and regressions")
    parser.add_argument("--sample", type=Path, required=True)
    label_input = parser.add_mutually_exclusive_group(required=True)
    label_input.add_argument("--labels", type=Path, help="Already-prepared binary exposure CSV")
    label_input.add_argument("--model-labels", type=Path, help="Saved three-category model labels")
    parser.add_argument("--reviews", type=Path, help="Human decisions to apply with --model-labels")
    parser.add_argument("--output-dir", type=Path, required=True, help="New directory for this run")
    parser.add_argument("--raw-dir", type=Path, default=ROOT / "data/raw/usaspending")
    parser.add_argument("--fy", type=int, nargs="+", default=list(range(2017, 2026)))
    parser.add_argument("--agency", choices=["awarding", "funding"], default="awarding")
    args = parser.parse_args()
    if args.reviews and not args.model_labels:
        parser.error("--reviews requires --model-labels")
    output, raw = args.output_dir.resolve(), args.raw_dir.resolve()
    if output.exists():
        parser.error("Output directory exists; select a new --output-dir")
    years = sorted(set(args.fy))
    if any(not 2001 <= year <= 9999 for year in years):
        parser.error("Fiscal years must be between 2001 and 9999")
    if years != list(range(min(years), max(years) + 1)) or not set(range(2017, 2023)).issubset(years):
        parser.error("Require consecutive fiscal years including FY2017-2022")
    sample_bytes, _, codes = read_codes(args.sample)
    sources = {"sample": (args.sample, sample_bytes, "sample.csv")}
    if args.model_labels:
        labels = prepare_labels(args.model_labels, args.reviews)
        label_codes = sorted(row["psc"] for row in labels)
        sources["model_labels"] = (args.model_labels, args.model_labels.read_bytes(), "model_labels.csv")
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

    # Confirm the saved request matches the agency, dates, and complete PSC list.
    for year in years:
        folder = raw / f"fy{year}_{args.agency}_{'-'.join(codes)}"
        if not (folder / "download.zip").is_file():
            raise ValueError(f"Missing saved download: {folder / 'download.zip'}")
        request = json.loads((folder / "request.json").read_text(encoding="utf-8"))["request"]
        expected = {
            "filters": {"award_type_codes": ["A", "B", "C", "D"], "psc_codes": codes,
                        "time_period": [{"start_date": f"{year - 1}-10-01", "end_date": f"{year}-09-30",
                                         "date_type": "action_date"}],
                        "agencies": [{"type": args.agency, "tier": "toptier", "name": "Department of Defense"}]},
            "file_format": "csv",
        }
        if request != expected:
            raise ValueError(f"{folder}: saved download request differs from selected sample")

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
        ("calculate_concentration.py", sample_args + ["--input", recipient, "--output", concentration]),
        ("calculate_baseline_leader.py", sample_args + ["--input", recipient, "--output", leaders]),
        ("build_outcome_panel.py", ["--concentration", concentration, "--leaders", leaders, "--output", panel]),
        ("run_regressions.py", ["--panel", panel, "--labels", output / "reviewed_exposure.csv",
                                "--output-dir", output / "regressions"]),
    ]
    if args.model_labels:
        prepare_args = ["--labels", output / "model_labels.csv", "--output", output / "reviewed_exposure.csv"]
        if args.reviews:
            prepare_args += ["--reviews", output / "human_decisions.csv"]
        steps.insert(0, ("prepare_exposure.py", prepare_args))
    manifest = {
        "status": "started", "started_at_utc": datetime.now(timezone.utc).isoformat(),
        "pscs": codes, "fiscal_years": years, "agency": args.agency,
        "supplier_definition": "recipient_uei", "raw_dir": str(raw),
        "inputs": {name: {"path": str(path.resolve()), "sha256": hashlib.sha256(content).hexdigest()}
                   for name, (path, content, snapshot) in sources.items()},
        "python": sys.version, "completed_steps": [],
    }
    output.mkdir(parents=True, exist_ok=False)
    for path, content, snapshot in sources.values():
        (output / snapshot).write_bytes(content)
    try:
        for number, (script, arguments) in enumerate(steps, 1):
            manifest["current_step"] = script
            print(f"[{number}/{len(steps)}] {script}", flush=True)
            subprocess.run([sys.executable, "-B", str(ROOT / "code" / script), *map(str, arguments)],
                           cwd=ROOT, check=True)
            manifest["completed_steps"].append(script)
        manifest["status"] = "complete"
    finally:
        if manifest["status"] != "complete":
            manifest["status"] = "incomplete"
        manifest["finished_at_utc"] = datetime.now(timezone.utc).isoformat()
        (output / "run_manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(f"Analysis complete -> {output / 'regressions'}")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError, csv.Error, subprocess.CalledProcessError, KeyboardInterrupt) as error:
        print(f"Analysis stopped: {error}", file=sys.stderr)
        sys.exit(1)
