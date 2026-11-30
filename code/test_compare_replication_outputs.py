"""Check manifest-based comparisons with synthetic files; no analysis required."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from compare_replication_outputs import compare


class ComparisonTests(unittest.TestCase):
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        root = Path(temporary.name)
        self.bundle = root / "bundle"
        self.output = root / "output"
        self.manifest = root / "manifest.json"
        self.paths = [f"reference/file_{index}.csv" for index in range(12)]
        self.paths.append("reference/regressions/coefficients.csv")
        for relative in self.paths:
            for path in (self.bundle / relative,
                         self.output / relative.removeprefix("reference/")):
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(b"value\n123\n")
        self.summary = {"pre_period_test_years": [2017, 2018, 2019, 2020],
                        "joint_pre_period_tests": {
                            outcome: {"f_statistic": 1.25, "p_value": 0.3, "df_num": 4.0, "df_denom": 30.0}
                            for outcome in ["recipient_hhi", "baseline_leader_procurement_share"]}}
        for directory in [self.bundle / "reference", self.output]:
            (directory / "regressions/summary.json").write_text(json.dumps(self.summary))
        self.write_manifest(self.paths)

    def write_manifest(self, paths):
        self.manifest.write_text(json.dumps({
            "format_version": 1, "files": [{"path": path} for path in [*paths, "reference/regressions/summary.json"]],
        }))

    def compare(self):
        return compare(self.bundle, self.output, self.manifest)

    def test_matching_files_and_unrelated_csvs(self):
        self.assertEqual(self.compare(), 13)
        (self.bundle / "reference/extra.csv").write_text("unrelated\n")
        (self.output / "extra.csv").write_text("different\n")
        self.assertEqual(self.compare(), 13)

    def test_missing_output(self):
        (self.output / "regressions/coefficients.csv").unlink()
        with self.assertRaisesRegex(ValueError, "coefficients.csv: missing rebuilt output"):
            self.compare()

    def test_changed_output_with_same_size(self):
        (self.output / "file_0.csv").write_bytes(b"value\n456\n")
        with self.assertRaisesRegex(ValueError, "file_0.csv: rebuilt output differs"):
            self.compare()

    def test_missing_reference(self):
        (self.bundle / self.paths[0]).unlink()
        with self.assertRaisesRegex(ValueError, "file_0.csv: missing archived reference"):
            self.compare()

    def test_wrong_count(self):
        self.write_manifest(self.paths[:-1])
        with self.assertRaisesRegex(ValueError, "Expected 13 reference CSVs.*found 12"):
            self.compare()

    def test_duplicate_reference(self):
        self.write_manifest(self.paths[:-1] + [self.paths[0]])
        with self.assertRaisesRegex(ValueError, "Duplicate reference CSV"):
            self.compare()

    def test_changed_joint_test_years_fail_with_identical_csvs(self):
        self.summary["pre_period_test_years"] = [2018, 2019, 2020]
        (self.output / "regressions/summary.json").write_text(json.dumps(self.summary))
        with self.assertRaisesRegex(ValueError, "pre_period_test_years differs"):
            self.compare()

    def test_changed_joint_statistics_fail_with_identical_csvs(self):
        for outcome, statistics in self.summary["joint_pre_period_tests"].items():
            for statistic in statistics:
                with self.subTest(outcome=outcome, statistic=statistic):
                    original = statistics[statistic]
                    statistics[statistic] += 0.01
                    (self.output / "regressions/summary.json").write_text(json.dumps(self.summary))
                    with self.assertRaisesRegex(ValueError, "joint_pre_period_tests differs"):
                        self.compare()
                    statistics[statistic] = original

    def test_unrelated_metadata_and_json_formatting_do_not_affect_comparison(self):
        self.summary["inputs"] = {"panel": {"path": "/different/machine/panel.csv"}}
        self.summary["generated_at"] = "a different timestamp"
        (self.output / "regressions/summary.json").write_text(json.dumps(self.summary, indent=4, sort_keys=True))
        self.assertEqual(self.compare(), 13)

    def test_missing_summary_or_test_field_fails(self):
        for relative in [self.output / "regressions/summary.json",
                         self.bundle / "reference/regressions/summary.json"]:
            with self.subTest(path=relative):
                original = relative.read_bytes()
                relative.unlink()
                with self.assertRaisesRegex(ValueError, "summary.json: missing"):
                    self.compare()
                relative.write_bytes(original)
        for field in self.summary:
            with self.subTest(field=field):
                (self.output / "regressions/summary.json").write_text(
                    json.dumps({key: value for key, value in self.summary.items() if key != field}))
                with self.assertRaisesRegex(ValueError, "missing required field " + field):
                    self.compare()

    def test_summary_must_be_listed_in_manifest(self):
        manifest = json.loads(self.manifest.read_text())
        manifest["files"] = [entry for entry in manifest["files"] if not entry["path"].endswith("summary.json")]
        self.manifest.write_text(json.dumps(manifest))
        with self.assertRaisesRegex(ValueError, "exactly one reference/regressions/summary.json"):
            self.compare()


if __name__ == "__main__":
    unittest.main()
