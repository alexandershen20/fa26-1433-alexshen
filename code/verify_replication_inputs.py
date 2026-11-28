"""Verify an extracted replication bundle against a separately supplied manifest.

Uses only the standard library. Reads every listed file and checks its size and
SHA-256 without changing files or making network requests. Use the manifest
committed in replication/, not an untrusted replacement from another download.
"""

import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import sys


def verify(bundle_dir, manifest_path):
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if manifest.get("format_version") != 1 or not manifest.get("files"):
        raise ValueError("Expected a version-1 manifest with a nonempty files list")
    root = bundle_dir.resolve(strict=True)
    seen = set()
    failures = []
    for entry in manifest["files"]:
        relative = PurePosixPath(entry["path"])
        if relative.is_absolute() or ".." in relative.parts or not relative.parts:
            raise ValueError(f"Invalid manifest path: {relative}")
        if relative in seen:
            raise ValueError(f"Duplicate manifest path: {relative}")
        seen.add(relative)
        path = root.joinpath(*relative.parts)
        if not path.resolve().is_relative_to(root):
            raise ValueError(f"Manifest path escapes bundle: {relative}")
        if not path.is_file():
            failures.append(f"{relative}: missing file")
            continue
        digest = hashlib.sha256()
        with path.open("rb") as source:
            for block in iter(lambda: source.read(1024 * 1024), b""):
                digest.update(block)
        if path.stat().st_size != entry["bytes"] or digest.hexdigest() != entry["sha256"]:
            failures.append(f"{relative}: size or SHA-256 mismatch")
    if failures:
        raise ValueError("Bundle verification failed:\n" + "\n".join(failures))
    return len(seen)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle-dir", type=Path, required=True)
    parser.add_argument("--manifest", type=Path, required=True)
    args = parser.parse_args()
    count = verify(args.bundle_dir, args.manifest)
    print(f"PASS: all {count} listed files match their recorded sizes and SHA-256 fingerprints.")
    print("This verifies the archived bytes; it does not execute or validate the analysis.")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError, TypeError) as error:
        print(f"Verification stopped: {error}", file=sys.stderr)
        sys.exit(1)
