"""Check classifier output fingerprints using mocked jobs without API calls."""

from contextlib import redirect_stdout
import hashlib
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import MagicMock, patch

import classify_exposure as classifier


class ClassifierOutputTests(unittest.TestCase):
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.directory = Path(temporary.name) / "run"
        self.inputs = ([{"psc": "1305"}], "prompt", b"input", b"prompt", {"edsl_version": "test"}, self.directory)

    def run_classifier(self):
        with patch("sys.argv", ["classify_exposure.py", "--run"]), \
                patch.object(classifier, "read_inputs", return_value=self.inputs), redirect_stdout(io.StringIO()):
            classifier.main()

    def test_new_run_records_hash_and_reuse_rejects_changed_labels_without_network(self):
        result_rows = [{"scenario": {"psc": "1305"},
                        "answer": {"suitability": "High suitability", "justification": "Reason"}}]
        results = MagicMock()
        results.__iter__.side_effect = lambda: iter(result_rows)
        results.to_dict.return_value = {"results": result_rows}
        results.cache.to_dict.return_value = {}
        job, cache = MagicMock(), MagicMock()
        job.run.return_value = results
        with patch.object(classifier, "build_job", return_value=(job, cache, "")):
            self.run_classifier()
        manifest = json.loads((self.directory / "manifest.json").read_text())
        labels = self.directory / "labels.csv"
        self.assertEqual(manifest["status"], "complete")
        self.assertEqual(manifest["outputs"]["labels"],
                         {"sha256": hashlib.sha256(labels.read_bytes()).hexdigest(), "bytes": labels.stat().st_size})
        with patch.object(classifier, "build_job", side_effect=AssertionError("network")):
            self.run_classifier()
            labels.write_text(labels.read_text().replace("High suitability", "Low suitability"))
            with self.assertRaisesRegex(ValueError, "labels.csv differs"):
                self.run_classifier()

    def test_legacy_reuse_without_fingerprint_stops_without_modifying_manifest(self):
        self.directory.mkdir()
        manifest = self.directory / "manifest.json"
        manifest.write_text(json.dumps({"status": "complete"}))
        (self.directory / "labels.csv").write_text("psc,suitability,justification\n1305,High suitability,Reason\n")
        original = manifest.read_bytes()
        with patch.object(classifier, "build_job", side_effect=AssertionError("network")), \
                self.assertRaisesRegex(ValueError, "no labels.csv SHA-256"):
            self.run_classifier()
        self.assertEqual(manifest.read_bytes(), original)


if __name__ == "__main__":
    unittest.main()
