"""Check long-sample paths and pipeline lookup using a mocked ZIP download."""

from contextlib import redirect_stdout
import csv
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
import zipfile

import clean_usaspending
import download_usaspending
from raw_paths import raw_folder
from run_analysis import validate_downloads
import validate_cleaning


class RawPathTests(unittest.TestCase):
    def test_threshold_and_stable_selection_identifier(self):
        codes = [f"{number:04d}" for number in range(49)]
        short = raw_folder(Path("raw"), 2021, codes[:48], "awarding")
        self.assertEqual(short.name, "fy2021_awarding_" + "-".join(codes[:48]))
        long = raw_folder(Path("raw"), 2021, codes, "awarding")
        self.assertIn("psc-sha256-", long.name)
        self.assertLessEqual(len(long.name.encode()), 255)
        self.assertEqual(long, raw_folder(Path("raw"), 2021, list(reversed(codes)) + codes, "awarding"))
        self.assertNotEqual(long, raw_folder(Path("raw"), 2021, codes + ["9999"], "awarding"))
        self.assertNotEqual(long, raw_folder(Path("raw"), 2022, codes, "awarding"))
        self.assertNotEqual(long, raw_folder(Path("raw"), 2021, codes, "funding"))

    def test_release_bundle_paths_are_preserved(self):
        manifest_path = (Path(__file__).resolve().parents[1] /
                         "replication/groups_13_14_20261102_173631/manifest.json")
        manifest = json.loads(manifest_path.read_text())
        for download in manifest["raw_downloads"]:
            historical = Path(download["archive"])
            codes = historical.parent.name.split("_", 2)[2].split("-")
            self.assertEqual(raw_folder(Path("raw"), download["fiscal_year"], codes, "awarding") /
                             "download.zip", historical)

    def test_49_code_download_cleaning_and_validation(self):
        codes = [f"{number:04d}" for number in range(49)]
        transactions = io.StringIO(newline="")
        writer = csv.writer(transactions)
        writer.writerow(["contract_transaction_unique_key", "recipient_uei", "product_or_service_code",
                         "action_date", "federal_action_obligation"])
        for code in codes:
            writer.writerow([code, "AAAAAAAAAAAA", code, "2021-01-01", "10.25"])
        content = io.BytesIO()
        with zipfile.ZipFile(content, "w") as archive:
            archive.writestr("PrimeTransactions.csv", transactions.getvalue())
        with TemporaryDirectory() as temporary, redirect_stdout(io.StringIO()):
            raw = Path(temporary) / "raw"
            output = Path(temporary) / "cleaned.csv"
            job = {"file_name": "example.zip", "file_url": "https://example.invalid/example.zip"}
            with patch.object(download_usaspending, "api_json", side_effect=[job, {"status": "finished"}]), \
                    patch.object(download_usaspending, "urlopen", return_value=io.BytesIO(content.getvalue())):
                download_usaspending.download_year(2021, codes, "awarding", raw)
            folder = raw_folder(raw, 2021, codes, "awarding")
            self.assertTrue((folder / "download.zip").is_file())
            record = json.loads((folder / "request.json").read_text())
            self.assertEqual(record["request"]["filters"]["psc_codes"], codes)
            fingerprints = validate_downloads(raw, [2021], codes, "awarding")
            self.assertEqual(Path(fingerprints[0]["path"]), (folder / "download.zip").resolve())
            common = ["--fy", "2021", "--psc", *codes, "--agency", "awarding", "--raw-dir", str(raw)]
            with patch("sys.argv", ["clean_usaspending.py", *common, "--output", str(output)]):
                clean_usaspending.main()
            with patch("sys.argv", ["validate_cleaning.py", *common, "--input", str(output)]):
                validate_cleaning.main()
            with output.open(newline="") as source:
                self.assertEqual({row["psc"] for row in csv.DictReader(source)}, set(codes))
            with patch.object(download_usaspending, "api_json", side_effect=AssertionError("network")), \
                    patch.object(download_usaspending, "urlopen", side_effect=AssertionError("network")):
                download_usaspending.download_year(2021, codes, "awarding", raw)


if __name__ == "__main__":
    unittest.main()
