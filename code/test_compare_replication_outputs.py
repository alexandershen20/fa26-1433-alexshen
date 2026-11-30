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
        self.write_manifest(self.paths)

    def write_manifest(self, paths):
        self.manifest.write_text(json.dumps({
            "format_version": 1, "files": [{"path": path} for path in paths],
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


if __name__ == "__main__":
    unittest.main()
