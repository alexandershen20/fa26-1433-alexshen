"""Protect selected raw ZIPs and request records from cleaner output paths."""

from contextlib import redirect_stdout, redirect_stderr
import csv
import io
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
import zipfile

import clean_usaspending as cleaner


class CleanerOutputTests(unittest.TestCase):
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.archives = []
        for year in [2020, 2021]:
            archive = self.root / f"fy{year}_awarding_1305/download.zip"
            archive.parent.mkdir()
            with zipfile.ZipFile(archive, "w") as target:
                target.writestr("PrimeTransactions.csv",
                                "contract_transaction_unique_key,recipient_uei,product_or_service_code,action_date,federal_action_obligation\n"
                                f"{year},AAAAAAAAAAAA,1305,{year}-01-01,10.25\n")
            self.archives.append(archive)
            archive.with_name("request.json").write_text('{"request": {"fiscal_year": ' + str(year) + '}}\n')
        self.protected_paths = [path for archive in self.archives
                                for path in (archive, archive.with_name("request.json"))]
        self.originals = [path.read_bytes() for path in self.protected_paths]

    def run_cleaner(self, output):
        argv = ["clean_usaspending.py", "--fy", "2020", "2021", "--psc", "1305",
                "--agency", "awarding", "--raw-dir", str(self.root), "--output", str(output)]
        with patch("sys.argv", argv), redirect_stdout(io.StringIO()):
            cleaner.main()

    def assert_rejected(self, output):
        with redirect_stderr(io.StringIO()) as errors, \
                patch.object(cleaner, "prime_rows", side_effect=AssertionError("should stop before reading")), \
                self.assertRaises(SystemExit) as error:
            self.run_cleaner(output)
        self.assertEqual(error.exception.code, 2)
        self.assertIn("Output must not overwrite a selected raw ZIP", errors.getvalue())
        self.assertEqual([path.read_bytes() for path in self.protected_paths], self.originals)

    def test_direct_output_to_first_or_later_selected_raw_file_is_rejected(self):
        for path in self.protected_paths:
            with self.subTest(path=path):
                self.assert_rejected(path)

    def test_symlink_to_zip_is_rejected(self):
        alias = self.root / "alias.csv"
        alias.symlink_to(self.archives[1])
        self.assert_rejected(alias)
        self.assertTrue(alias.is_symlink())

    def test_symlinked_parent_directory_is_rejected(self):
        alias = self.root / "alias_directory"
        alias.symlink_to(self.archives[0].parent, target_is_directory=True)
        self.assert_rejected(alias / "download.zip")

    def test_hardlink_to_zip_is_rejected(self):
        alias = self.root / "hardlink.csv"
        alias.hardlink_to(self.archives[0])
        self.assert_rejected(alias)

    def test_symlink_to_request_record_is_rejected(self):
        alias = self.root / "request_alias.csv"
        alias.symlink_to(self.archives[1].with_name("request.json"))
        self.assert_rejected(alias)
        self.assertTrue(alias.is_symlink())

    def test_request_record_via_symlinked_parent_is_rejected(self):
        alias = self.root / "request_directory"
        alias.symlink_to(self.archives[0].parent, target_is_directory=True)
        self.assert_rejected(alias / "request.json")

    def test_hardlink_to_request_record_is_rejected(self):
        alias = self.root / "request_hardlink.csv"
        alias.hardlink_to(self.archives[0].with_name("request.json"))
        self.assert_rejected(alias)

    def test_separate_csv_can_be_created_and_replaced(self):
        output = self.root / "derived/cleaned.csv"
        for _ in range(2):
            self.run_cleaner(output)
            with output.open(newline="") as source:
                rows = list(csv.DictReader(source))
            self.assertEqual([row["fiscal_year"] for row in rows], ["2020", "2021"])
            self.assertEqual([row["positive_obligations"] for row in rows], ["10.25", "10.25"])
        self.assertEqual([path.read_bytes() for path in self.protected_paths], self.originals)


if __name__ == "__main__":
    unittest.main()
