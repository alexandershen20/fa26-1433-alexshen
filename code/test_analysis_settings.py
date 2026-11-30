"""Check that changing the shared baseline updates all baseline consumers."""

from contextlib import redirect_stdout, redirect_stderr
import csv
from decimal import Decimal
import io
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import analysis_settings
import calculate_baseline_leader
import run_analysis


class SharedBaselineTests(unittest.TestCase):
    def test_shared_setting_changes_leader_selection(self):
        amounts = {("A", "1305", 2017): Decimal(100),
                   ("A", "1305", 2021): Decimal(1),
                   ("B", "1305", 2021): Decimal(20)}
        self.assertEqual(calculate_baseline_leader.calculate_leader_shares(
            amounts, ["1305"], range(2017, 2023))[0][2], "A")
        with patch.object(analysis_settings, "BASELINE_YEARS", (2020, 2021)):
            self.assertEqual(calculate_baseline_leader.calculate_leader_shares(
                amounts, ["1305"], range(2017, 2023))[0][2], "B")

    def test_shared_setting_changes_eligibility(self):
        with TemporaryDirectory() as temporary:
            output = Path(temporary)
            (output / "sample.csv").write_text("psc\n1305\n1310\n")
            (output / "reviewed_exposure.csv").write_text("psc,exposed\n1305,0\n1310,1\n")
            with (output / "recipient_psc_fy.csv").open("w", newline="") as target:
                writer = csv.writer(target)
                writer.writerow(["recipient_uei", "psc", "fiscal_year", "positive_obligations"])
                writer.writerows(["A", psc, year, 10] for psc in ["1305", "1310"] for year in [2020, 2021])
            with patch.object(analysis_settings, "BASELINE_YEARS", (2020, 2021)), redirect_stdout(io.StringIO()):
                self.assertEqual(run_analysis.select_analysis_sample(output, ["1305", "1310"]), ["1305", "1310"])

    def test_required_year_checks_follow_shared_baseline(self):
        with patch.object(analysis_settings, "BASELINE_YEARS", tuple(range(2016, 2022))):
            for module, argv in [
                (run_analysis, ["run_analysis.py", "--sample", "missing.csv", "--labels", "missing.csv",
                                "--output-dir", "/tmp/nonexistent-baseline-check-output"]),
                (calculate_baseline_leader, ["calculate_baseline_leader.py", "--fy", *map(str, range(2017, 2023)),
                                            "--psc", "1305"]),
            ]:
                with self.subTest(module=module.__name__), patch("sys.argv", argv), \
                        redirect_stderr(io.StringIO()) as errors, self.assertRaises(SystemExit):
                    module.main()
                self.assertIn("FY2016-2021", errors.getvalue())

    def test_run_manifest_uses_shared_years_and_description(self):
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            sample, labels, output = root / "sample.csv", root / "labels.csv", root / "output"
            sample.write_text("psc\n1305\n1310\n")
            labels.write_text("psc,exposed\n1305,0\n1310,1\n")
            argv = ["run_analysis.py", "--sample", str(sample), "--labels", str(labels),
                    "--output-dir", str(output), "--fy", "2020", "2021", "2022"]
            with patch.object(analysis_settings, "BASELINE_YEARS", (2020, 2021)), \
                    patch("sys.argv", argv), patch.object(run_analysis, "validate_downloads", return_value=[]), \
                    patch.object(run_analysis.subprocess, "run", side_effect=subprocess.CalledProcessError(1, "test")), \
                    redirect_stdout(io.StringIO()), self.assertRaises(subprocess.CalledProcessError):
                run_analysis.main()
            manifest = json.loads((output / "run_manifest.json").read_text())
            self.assertEqual(manifest["baseline_years"], [2020, 2021])
            self.assertEqual(manifest["eligibility_rule"], "Positive procurement in each FY2020-2021 baseline year")


if __name__ == "__main__":
    unittest.main()
