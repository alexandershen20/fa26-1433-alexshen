"""Check that plotting accepts moved runs and rejects changed regression inputs.

Uses synthetic CSVs in temporary directories; no procurement data or model calls.
Requires the plotting dependencies from requirements-lock.txt.
"""

import contextlib
import csv
import hashlib
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import plot_results
from run_regressions import load_panel


class PlotInputTests(unittest.TestCase):
    def setUp(self):
        self.directory = TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.run = Path(self.directory.name)
        (self.run / "regressions").mkdir()
        self.write_csv("analysis_exposure.csv", ["psc", "exposed"], [["1305", 0], ["1310", 1]])
        self.write_csv("outcome_panel.csv",
                       ["psc", "fiscal_year", *plot_results.OUTCOMES],
                       [[psc, year, 0.2, 0.5] for psc in ["1305", "1310"]
                        for year in [2020, 2021, 2022]])
        self.write_csv("regressions/coefficients.csv",
                       ["outcome", "fiscal_year", "coefficient", "ci_low", "ci_high"],
                       [[outcome, year, 0.01, -0.01, 0.03]
                        for outcome in plot_results.OUTCOMES for year in [2020, 2022]])
        self.summary = {"fiscal_years": [2020, 2021, 2022], "reference_year": 2021,
                        "transition_year": 2022, "comparison_pscs": 1, "exposed_pscs": 1,
                        "inputs": {}}
        self.summary["outputs"] = {"coefficients": {
            "sha256": hashlib.sha256((self.run / "regressions/coefficients.csv").read_bytes()).hexdigest()}}
        for key, filename in [("panel", "outcome_panel.csv"), ("labels", "analysis_exposure.csv")]:
            self.summary["inputs"][key] = {
                "path": "/original/location/" + filename,
                "sha256": hashlib.sha256((self.run / filename).read_bytes()).hexdigest(),
            }
        self.save_summary()

    def write_csv(self, filename, fields, rows):
        with (self.run / filename).open("w", newline="", encoding="utf-8") as target:
            writer = csv.writer(target)
            writer.writerow(fields)
            writer.writerows(rows)

    def save_summary(self):
        (self.run / "regressions/summary.json").write_text(json.dumps(self.summary))

    def run_plotter(self):
        with patch("sys.argv", ["plot_results.py", "--run-dir", str(self.run)]):
            plot_results.main()

    def assert_rejected(self, message):
        errors = io.StringIO()
        with contextlib.redirect_stderr(errors), self.assertRaises(SystemExit) as error:
            self.run_plotter()
        self.assertEqual(error.exception.code, 2)
        self.assertIn(message, errors.getvalue())
        self.assertFalse((self.run / "figures").exists())

    def test_relocated_matching_run_generates_both_figures(self):
        with contextlib.redirect_stdout(io.StringIO()):
            self.run_plotter()
        for name in ["event_study_coefficients.png", "pre_invasion_trends.png"]:
            self.assertEqual((self.run / "figures" / name).read_bytes()[:8], b"\x89PNG\r\n\x1a\n")

    def test_changed_valid_outcome_is_rejected(self):
        panel = self.run / "outcome_panel.csv"
        panel.write_bytes(panel.read_bytes().replace(b"0.2", b"0.3", 1))
        self.assert_rejected("outcome_panel.csv differs")

    def test_literal_pscs_match_regression_and_reach_figures(self):
        for key, filename in [("panel", "outcome_panel.csv"), ("labels", "analysis_exposure.csv")]:
            path = self.run / filename
            content = path.read_bytes().replace(b"1305", b"NULL").replace(b"1310", b"0001")
            path.write_bytes(content)
            self.summary["inputs"][key]["sha256"] = hashlib.sha256(content).hexdigest()
        self.save_summary()
        regression_panel, _ = load_panel(self.run / "outcome_panel.csv",
                                         self.run / "analysis_exposure.csv")
        with patch.object(plot_results, "plot_pre_trends", wraps=plot_results.plot_pre_trends) as trends, \
                contextlib.redirect_stdout(io.StringIO()):
            self.run_plotter()
        plotted_panel = trends.call_args.args[0]
        self.assertEqual(set(plotted_panel["psc"]), {"NULL", "0001"})
        self.assertEqual(plotted_panel[["psc", "fiscal_year", "exposed"]].to_dict("records"),
                         regression_panel[["psc", "fiscal_year", "exposed"]].to_dict("records"))
        for name in ["event_study_coefficients.png", "pre_invasion_trends.png"]:
            self.assertEqual((self.run / "figures" / name).read_bytes()[:8], b"\x89PNG\r\n\x1a\n")

    def test_swapped_labels_with_unchanged_group_counts_are_rejected(self):
        self.write_csv("analysis_exposure.csv", ["psc", "exposed"], [["1305", 1], ["1310", 0]])
        self.assert_rejected("analysis_exposure.csv differs")

    def test_missing_fingerprint_is_rejected(self):
        del self.summary["inputs"]["panel"]["sha256"]
        self.save_summary()
        self.assert_rejected("no panel SHA-256 fingerprint")

    def test_changed_coefficients_with_same_keys_are_rejected(self):
        coefficients = self.run / "regressions/coefficients.csv"
        coefficients.write_bytes(coefficients.read_bytes().replace(b"0.01", b"0.02", 1))
        self.assert_rejected("coefficients.csv differs")

    def test_missing_coefficient_fingerprint_is_rejected(self):
        del self.summary["outputs"]
        self.save_summary()
        self.assert_rejected("no coefficient SHA-256 fingerprint")


if __name__ == "__main__":
    unittest.main()
