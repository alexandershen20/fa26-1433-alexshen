"""Rebuild the approved pilot outcome panel from saved USAspending downloads.

After approving execution, run from the repository root:
    .venv/bin/python code/run_pilot.py

Pilot: FY2017–2025, PSCs 1305/1310/1315, awarding-agency DoD.
Uses the same Python interpreter for every step and stops on the first failure.
Replaces the four derived CSVs produced by the existing scripts; raw ZIPs are
unchanged. No downloads, exposure classification, or regression estimation.
If a step fails, earlier outputs may already have been replaced; the run is
complete only when the final success message appears. Fix the cause and rerun.
Requires only Python's standard library.
"""

from pathlib import Path
import subprocess
import sys


ROOT = Path(__file__).resolve().parents[1]
SAMPLE_ARGS = ["--fy", *map(str, range(2017, 2026)), "--psc", "1305", "1310", "1315"]
AGENCY_ARGS = ["--agency", "awarding"]


def main():
    steps = [
        ("test_concentration.py", []),
        ("test_baseline_leader.py", []),
        ("clean_usaspending.py", SAMPLE_ARGS + AGENCY_ARGS),
        ("validate_cleaning.py", SAMPLE_ARGS + AGENCY_ARGS),
        ("calculate_concentration.py", SAMPLE_ARGS),
        ("calculate_baseline_leader.py", SAMPLE_ARGS),
        ("build_outcome_panel.py", []),
    ]
    for number, (script, arguments) in enumerate(steps, start=1):
        print(f"[{number}/{len(steps)}] {script}", flush=True)
        subprocess.run(
            [sys.executable, "-B", str(ROOT / "code" / script), *arguments],
            cwd=ROOT,
            check=True,
        )
    print("Pilot complete: data/derived/outcome_panel.csv rebuilt successfully.")


if __name__ == "__main__":
    try:
        main()
    except subprocess.CalledProcessError as error:
        print(f"Pilot stopped: {Path(error.cmd[2]).name} failed (exit {error.returncode}).", file=sys.stderr)
        sys.exit(1)
    except (OSError, KeyboardInterrupt) as error:
        print(f"Pilot stopped: {error or 'interrupted'}", file=sys.stderr)
        sys.exit(1)
