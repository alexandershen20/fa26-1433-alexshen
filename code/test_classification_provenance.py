"""Check sample provenance before exposure preparation or analysis work."""

import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import run_analysis


class ClassificationProvenanceTests(unittest.TestCase):
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.sample = self.root / "sample.csv"
        self.sample.write_text("psc,title,definition\n1305,A,Original definition\n1310,B,Other definition\n")
        self.labels = self.root / "labels.csv"
        self.labels.write_text("psc,suitability,justification\n1305,High suitability,Reason\n1310,Low suitability,Reason\n")
        self.manifest = self.root / "manifest.json"
        self.record = {"status": "complete", "input_sha256": hashlib.sha256(self.sample.read_bytes()).hexdigest()}
        self.save_manifest()
        self.output = self.root / "output"

    def save_manifest(self):
        self.manifest.write_text(json.dumps(self.record))

    def argv(self, *extra):
        return ["run_analysis.py", "--sample", str(self.sample), "--model-labels", str(self.labels),
                "--output-dir", str(self.output), *extra]

    def test_changed_definitions_with_same_codes_stop_before_preparation(self):
        self.sample.write_text(self.sample.read_text().replace("Original definition", "Changed definition"))
        with patch("sys.argv", self.argv("--download")), \
                patch.object(run_analysis, "prepare_labels") as prepare, \
                patch.object(run_analysis, "validate_downloads") as downloads, \
                patch.object(run_analysis.subprocess, "run") as execute, \
                self.assertRaisesRegex(ValueError, "Classifier input SHA-256 differs"):
            run_analysis.main()
        prepare.assert_not_called()
        downloads.assert_not_called()
        execute.assert_not_called()
        self.assertFalse(self.output.exists())

    def test_missing_incomplete_or_unfingerprinted_manifest_rejected(self):
        for record, message in [(None, "Missing classifier manifest"),
                                ({**self.record, "status": "incomplete"}, "complete run"),
                                ({"status": "complete"}, "no input_sha256")]:
            with self.subTest(record=record):
                if record is None:
                    self.manifest.unlink()
                else:
                    self.manifest.write_text(json.dumps(record))
                with self.assertRaisesRegex(ValueError, message):
                    run_analysis.verify_classification_sample(self.manifest, self.sample.read_bytes())

    def test_matching_and_relocated_manifest_pass_to_download_validation(self):
        for explicit in (False, True):
            with self.subTest(explicit=explicit):
                manifest = self.manifest
                extra = []
                if explicit:
                    manifest = self.root / "provenance.json"
                    self.manifest.rename(manifest)
                    extra = ["--classification-manifest", str(manifest)]
                with patch("sys.argv", self.argv(*extra)), \
                        patch.object(run_analysis, "validate_downloads", side_effect=RuntimeError("preflight reached")) as downloads, \
                        self.assertRaisesRegex(RuntimeError, "preflight reached"):
                    run_analysis.main()
                downloads.assert_called_once()
                self.assertFalse(self.output.exists())

    def test_binary_labels_need_no_classifier_manifest(self):
        self.manifest.unlink()
        self.labels.write_text("psc,exposed\n1305,1\n1310,0\n")
        argv = self.argv()
        argv[argv.index("--model-labels")] = "--labels"
        with patch("sys.argv", argv), \
                patch.object(run_analysis, "validate_downloads", side_effect=RuntimeError("preflight reached")), \
                self.assertRaisesRegex(RuntimeError, "preflight reached"):
            run_analysis.main()


if __name__ == "__main__":
    unittest.main()
