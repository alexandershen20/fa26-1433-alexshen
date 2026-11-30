"""Exercise ZIP provenance using synthetic downloads; no network calls."""

from contextlib import redirect_stdout
from datetime import datetime, timezone
import hashlib
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
import zipfile

import download_usaspending as downloader
from run_analysis import validate_downloads


def make_zip(value):
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("PrimeTransactions.csv", "amount\n" + value + "\n")
    return buffer.getvalue()


class RawProvenanceTests(unittest.TestCase):
    def setUp(self):
        self.directory = TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.raw = Path(self.directory.name)
        self.folder = self.raw / "fy2021_awarding_1305"
        self.archive = self.folder / "download.zip"
        self.record_path = self.folder / "request.json"
        self.contents = make_zip("100")
        job = {"file_name": "example.zip", "file_url": "https://example.invalid/example.zip"}
        with patch.object(downloader, "api_json", side_effect=[job, {"status": "finished"}]), \
                patch.object(downloader, "urlopen", return_value=io.BytesIO(self.contents)), \
                redirect_stdout(io.StringIO()):
            downloader.download_year(2021, ["1305"], "awarding", self.raw)

    def record(self):
        return json.loads(self.record_path.read_text())

    def make_historical(self):
        record = self.record()
        del record["archive"]
        self.record_path.write_text(json.dumps(record))

    def test_new_download_records_utc_time_and_exact_bytes(self):
        metadata = self.record()["archive"]
        self.assertEqual(metadata["sha256"], hashlib.sha256(self.contents).hexdigest())
        self.assertEqual(metadata["bytes"], len(self.contents))
        timestamp = datetime.fromisoformat(metadata["retrieved_at_utc"])
        self.assertEqual(timestamp.tzinfo, timezone.utc)

    def test_reuse_preserves_original_retrieval_time_without_network(self):
        timestamp = self.record()["archive"]["retrieved_at_utc"]
        with patch.object(downloader, "api_json", side_effect=AssertionError("network")), \
                patch.object(downloader, "urlopen", side_effect=AssertionError("network")), \
                redirect_stdout(io.StringIO()):
            downloader.download_year(2021, ["1305"], "awarding", self.raw)
        self.assertEqual(self.record()["archive"]["retrieved_at_utc"], timestamp)
        self.assertEqual(validate_downloads(self.raw, [2021], ["1305"], "awarding")[0]["retrieved_at_utc"], timestamp)

    def test_historical_reuse_keeps_retrieval_unknown(self):
        self.make_historical()
        with patch.object(downloader, "api_json", side_effect=AssertionError("network")), \
                redirect_stdout(io.StringIO()):
            downloader.download_year(2021, ["1305"], "awarding", self.raw)
        self.assertIsNone(self.record()["archive"]["retrieved_at_utc"])
        self.assertEqual(self.record()["archive"]["sha256"], hashlib.sha256(self.contents).hexdigest())

    def test_zip_without_record_stops_before_network_and_stays_untouched(self):
        original_record = self.record_path.read_bytes()
        self.record_path.unlink()
        original_stat = self.archive.stat()
        with patch.object(downloader, "api_json", side_effect=AssertionError("network")) as api, \
                patch.object(downloader, "urlopen", side_effect=AssertionError("network")) as download, \
                redirect_stdout(io.StringIO()), \
                self.assertRaisesRegex(ValueError, "existing ZIP has no matching request.json.*--raw-dir"):
            downloader.download_year(2021, ["1305"], "awarding", self.raw)
        api.assert_not_called()
        download.assert_not_called()
        self.assertEqual(self.archive.read_bytes(), self.contents)
        self.assertEqual(self.archive.stat().st_mtime_ns, original_stat.st_mtime_ns)
        self.assertEqual({path.name for path in self.folder.iterdir()}, {"download.zip"})
        with self.assertRaises(FileNotFoundError):
            validate_downloads(self.raw, [2021], ["1305"], "awarding")

        # Restoring the original record allows normal reuse without a new job.
        self.record_path.write_bytes(original_record)
        with patch.object(downloader, "api_json", side_effect=AssertionError("network")), \
                patch.object(downloader, "urlopen", side_effect=AssertionError("network")), \
                redirect_stdout(io.StringIO()):
            downloader.download_year(2021, ["1305"], "awarding", self.raw)
        self.assertEqual(self.archive.read_bytes(), self.contents)

    def test_replacement_zip_is_rejected_when_fingerprint_exists(self):
        self.archive.write_bytes(make_zip("200"))
        with self.assertRaisesRegex(ValueError, "ZIP differs"):
            validate_downloads(self.raw, [2021], ["1305"], "awarding")
        with redirect_stdout(io.StringIO()), self.assertRaisesRegex(ValueError, "ZIP differs"):
            downloader.download_year(2021, ["1305"], "awarding", self.raw)

    def test_same_filters_different_historical_bytes_are_identifiable(self):
        self.make_historical()
        request_bytes = self.record_path.read_bytes()
        first = validate_downloads(self.raw, [2021], ["1305"], "awarding")[0]
        self.archive.write_bytes(make_zip("200"))
        second = validate_downloads(self.raw, [2021], ["1305"], "awarding")[0]
        self.assertNotEqual(first["sha256"], second["sha256"])
        self.assertEqual(first["request_sha256"], second["request_sha256"])
        self.assertIsNone(second["retrieved_at_utc"])
        self.assertEqual(self.record_path.read_bytes(), request_bytes)

    def test_failed_job_can_be_preserved_and_restarted_without_redownloading_completed_year(self):
        completed_record = self.record_path.read_bytes()
        completed_zip = self.archive.read_bytes()
        job = {"file_name": "failed.zip", "file_url": "https://example.invalid/failed.zip"}
        failed_folder = self.raw / "fy2022_awarding_1305"
        failed_record = failed_folder / "request.json"
        with patch.object(downloader, "api_json", side_effect=[job, {"status": "failed", "message": "Try again"}]), \
                patch.object(downloader, "urlopen", side_effect=AssertionError("download")), \
                redirect_stdout(io.StringIO()), self.assertRaises(ValueError) as error:
            downloader.download_year(2022, ["1305"], "awarding", self.raw)
        self.assertIn(str(failed_record), str(error.exception))
        self.assertIn("request.failed-1.json", str(error.exception))
        self.assertIn("completed years will be reused", str(error.exception))
        self.assertFalse((failed_folder / "download.zip").exists())
        original_failed = failed_record.read_bytes()
        backup = failed_folder / "request.failed-1.json"
        failed_record.rename(backup)
        fresh_job = {"file_name": "fresh.zip", "file_url": "https://example.invalid/fresh.zip"}
        with patch("sys.argv", ["download_usaspending.py", "--fy", "2021", "2022", "--psc", "1305",
                                "--agency", "awarding", "--raw-dir", str(self.raw)]), \
                patch.object(downloader, "api_json", side_effect=[fresh_job, {"status": "finished"}]) as api, \
                patch.object(downloader, "urlopen", return_value=io.BytesIO(self.contents)) as download, \
                redirect_stdout(io.StringIO()):
            downloader.main()
        self.assertEqual(api.call_count, 2)
        self.assertEqual(api.call_args_list[0].args[1]["filters"]["time_period"][0]["start_date"], "2021-10-01")
        download.assert_called_once()
        self.assertEqual(backup.read_bytes(), original_failed)
        self.assertEqual(json.loads(failed_record.read_text())["file_name"], "fresh.zip")
        self.assertEqual(self.archive.read_bytes(), completed_zip)
        self.assertEqual(self.record()["request"], json.loads(completed_record)["request"])
        self.assertEqual(len(validate_downloads(self.raw, [2021, 2022], ["1305"], "awarding")), 2)


if __name__ == "__main__":
    unittest.main()
