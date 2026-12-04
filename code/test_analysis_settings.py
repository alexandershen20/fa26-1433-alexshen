"""Check that shared year settings update baseline and regression consumers."""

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
import run_regressions

import numpy as np
import pandas as pd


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


class SharedRegressionYearTests(unittest.TestCase):
    def test_runner_requires_each_configured_regression_year(self):
        argv = ["run_analysis.py", "--sample", "missing.csv", "--labels", "missing.csv",
                "--output-dir", "/tmp/nonexistent-regression-year-check-output"]
        for setting in ("REFERENCE_YEAR", "TRANSITION_YEAR"):
            with self.subTest(setting=setting), patch.object(analysis_settings, setting, 2026), \
                    patch("sys.argv", argv), redirect_stderr(io.StringIO()) as errors, \
                    self.assertRaises(SystemExit):
                run_analysis.main()
            self.assertIn("FY2026", errors.getvalue())

    def test_runner_accepts_years_without_the_old_transition_year(self):
        argv = ["run_analysis.py", "--sample", "missing.csv", "--labels", "missing.csv",
                "--output-dir", "/tmp/nonexistent-regression-year-check-output",
                "--fy", "2019", "2020", "2021"]
        with patch.object(analysis_settings, "BASELINE_YEARS", (2019,)), \
                patch.object(analysis_settings, "REFERENCE_YEAR", 2020), \
                patch.object(analysis_settings, "TRANSITION_YEAR", 2021), \
                patch("sys.argv", argv), \
                patch.object(run_analysis, "read_codes", side_effect=RuntimeError("reached input loading")), \
                self.assertRaisesRegex(RuntimeError, "reached input loading"):
            run_analysis.main()

    def test_changed_years_update_estimation_and_saved_summary(self):
        years = list(range(2019, 2025))
        codes = [f"{number:04d}" for number in range(12)]
        rng = np.random.default_rng(1433)
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            panel_path, labels_path = root / "panel.csv", root / "labels.csv"
            pd.DataFrame([
                {"psc": code, "fiscal_year": year,
                 **{outcome: rng.uniform(0.1, 0.9) for outcome in run_regressions.OUTCOMES}}
                for code in codes for year in years
            ]).to_csv(panel_path, index=False)
            pd.DataFrame({"psc": codes, "exposed": [0] * 6 + [1] * 6}).to_csv(labels_path, index=False)
            for reference, transition in [(2021, 2022), (2020, 2022), (2021, 2023)]:
                with self.subTest(reference=reference, transition=transition), \
                        patch.object(analysis_settings, "REFERENCE_YEAR", reference), \
                        patch.object(analysis_settings, "TRANSITION_YEAR", transition):
                    output = root / f"run_{reference}_{transition}"
                    argv = ["run_regressions.py", "--panel", str(panel_path),
                            "--labels", str(labels_path), "--output-dir", str(output)]
                    with patch("sys.argv", argv), redirect_stdout(io.StringIO()):
                        run_regressions.main()
                    summary = json.loads((output / "summary.json").read_text())
                    coefficients = pd.read_csv(output / "coefficients.csv")
                    self.assertEqual(summary["reference_year"], reference)
                    self.assertEqual(summary["transition_year"], transition)
                    self.assertEqual(set(coefficients["fiscal_year"]), set(years) - {reference})
                    pre_years = [year for year in years if year < transition and year != reference]
                    self.assertEqual(summary["pre_period_test_years"], pre_years)
                    for test in summary["joint_pre_period_tests"].values():
                        self.assertEqual(test["df_num"], len(pre_years))

    def test_regression_validation_uses_configured_years(self):
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            panel, labels = root / "panel.csv", root / "labels.csv"
            labels.write_text("psc,exposed\n1305,0\n1310,1\n")
            with panel.open("w", newline="") as target:
                writer = csv.writer(target)
                writer.writerow(["psc", "fiscal_year", *run_regressions.OUTCOMES])
                writer.writerows([code, year, 0.2, 0.3]
                                 for code in ("1305", "1310") for year in (2019, 2020, 2021))
            for setting in ("REFERENCE_YEAR", "TRANSITION_YEAR"):
                with self.subTest(setting=setting), patch.object(analysis_settings, setting, 2023), \
                        self.assertRaisesRegex(ValueError, "FY2023"):
                    run_regressions.load_panel(panel, labels)
            with patch.object(analysis_settings, "REFERENCE_YEAR", 2020), \
                    patch.object(analysis_settings, "TRANSITION_YEAR", 2021):
                _, years = run_regressions.load_panel(panel, labels)
            self.assertEqual(years, [2019, 2020, 2021])


if __name__ == "__main__":
    unittest.main()
