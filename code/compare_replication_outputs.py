"""Compare 13 manifest-listed CSVs and saved joint pre-period test results.

Run after verify_replication_inputs.py and the analysis. Unlisted files do not
affect comparison. CSVs use exact bytes; summary.json compares only test years
and joint-test results, excluding paths and other run metadata. No files change.
"""

import argparse
from decimal import Decimal
import json
from pathlib import Path, PurePosixPath
import sys


def compare(bundle_dir, output_dir, manifest_path):
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if manifest.get("format_version") != 1 or not manifest.get("files"):
        raise ValueError("Expected a version-1 manifest with a nonempty files list")
    references = []
    summary_relative = PurePosixPath("reference/regressions/summary.json")
    summary_count = 0
    for entry in manifest["files"]:
        relative = PurePosixPath(entry["path"])
        if relative.is_absolute() or ".." in relative.parts or not relative.parts:
            raise ValueError(f"Invalid manifest path: {relative}")
        if relative.parts[0] == "reference" and relative.suffix == ".csv":
            references.append(relative)
        if relative == summary_relative:
            summary_count += 1
    if len(set(references)) != len(references):
        raise ValueError("Duplicate reference CSV path in manifest")
    if len(references) != 13:
        raise ValueError(f"Expected 13 reference CSVs in manifest; found {len(references)}")
    if summary_count != 1:
        raise ValueError("Expected exactly one reference/regressions/summary.json in manifest")

    bundle_root = bundle_dir.resolve(strict=True)
    output_root = output_dir.resolve(strict=True)
    failures = []
    for relative in [*references, summary_relative]:
        reference = bundle_root.joinpath(*relative.parts)
        rebuilt = output_root.joinpath(*relative.parts[1:])
        if not reference.resolve().is_relative_to(bundle_root):
            raise ValueError(f"Reference path escapes bundle: {relative}")
        if not rebuilt.resolve().is_relative_to(output_root):
            raise ValueError(f"Output path escapes output directory: {relative}")
        if not reference.is_file():
            failures.append(f"{relative}: missing archived reference")
        elif not rebuilt.is_file():
            failures.append(f"{relative}: missing rebuilt output")
        elif relative == summary_relative:
            # Decimal retains the recorded numeric precision without imposing
            # machine-specific formatting or JSON key-order requirements.
            archived = json.loads(reference.read_text(encoding="utf-8"), parse_float=Decimal)
            generated = json.loads(rebuilt.read_text(encoding="utf-8"), parse_float=Decimal)
            for field in ("pre_period_test_years", "joint_pre_period_tests"):
                if field not in archived or field not in generated:
                    failures.append(f"{relative}: missing required field {field}")
                elif archived[field] != generated[field]:
                    failures.append(f"{relative}: {field} differs from archived reference")
        elif reference.read_bytes() != rebuilt.read_bytes():
            failures.append(f"{relative}: rebuilt output differs from archived reference")
    if failures:
        raise ValueError("Output comparison failed:\n" + "\n".join(failures))
    return len(references)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle-dir", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--manifest", type=Path, required=True)
    args = parser.parse_args()
    count = compare(args.bundle_dir, args.output_dir, args.manifest)
    print(f"PASS: all {count} manifest-listed reference CSVs reproduced byte for byte; "
          "pre-period test years and joint-test results match exactly.")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError, TypeError) as error:
        print(f"Comparison stopped: {error}", file=sys.stderr)
        sys.exit(1)
