"""Reconcile synthetic ZIP transactions against recipient-level cleaned CSVs."""

from contextlib import redirect_stdout
import csv
import io
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
import zipfile

import validate_cleaning


class CleaningValidationTests(unittest.TestCase):
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.cleaned = self.root / "cleaned.csv"
        buffer = io.StringIO(newline="")
        writer = csv.writer(buffer)
        writer.writerow(["contract_transaction_unique_key", "recipient_uei",
                         "product_or_service_code", "action_date", "federal_action_obligation"])
        # October belongs to the following fiscal year. Nonpositive rows do not
        # reduce the recipient's positive-obligation sum or create a supplier.
        transactions = [("AAAAAAAAAAAA", "10.10"), (" AAAAAAAAAAAA ", "0.20"),
                        ("BBBBBBBBBBBB", "20.30"), ("AAAAAAAAAAAA", "-5"),
                        ("CCCCCCCCCCCC", "0"), ("DDDDDDDDDDDD", "-2")]
        for index, (uei, amount) in enumerate(transactions):
            writer.writerow([str(index), uei, "1305", "2020-10-01", amount])
        archive = self.root / "fy2021_awarding_1305/download.zip"
        archive.parent.mkdir()
        with zipfile.ZipFile(archive, "w") as target:
            target.writestr("PrimeTransactions.csv", buffer.getvalue())

    def validate(self, rows):
        with self.cleaned.open("w", newline="") as target:
            writer = csv.writer(target)
            writer.writerow(["recipient_uei", "psc", "fiscal_year", "positive_obligations"])
            for uei, amount in rows:
                writer.writerow([uei, "1305", 2021, amount])
        argv = ["validate_cleaning.py", "--fy", "2021", "--psc", "1305",
                "--agency", "awarding", "--raw-dir", str(self.root),
                "--input", str(self.cleaned)]
        output = io.StringIO()
        with patch("sys.argv", argv), redirect_stdout(output):
            validate_cleaning.main()
        return output.getvalue()

    def test_exact_recipient_sums_exclude_nonpositive_transactions(self):
        output = self.validate([("AAAAAAAAAAAA", "10.30"), ("BBBBBBBBBBBB", "20.30")])
        self.assertIn("all recipient/PSC/FY totals", output)

    def test_reallocated_dollars_fail_even_when_group_total_matches(self):
        with self.assertRaisesRegex(ValueError,
                                    "AAAAAAAAAAAA/1305/FY2021: raw=10.30, cleaned=11.30"):
            self.validate([("AAAAAAAAAAAA", "11.30"), ("BBBBBBBBBBBB", "19.30")])

    def test_missing_recipient_with_dollars_transferred_fails(self):
        with self.assertRaisesRegex(ValueError,
                                    "AAAAAAAAAAAA/1305/FY2021: raw=10.30, cleaned=0"):
            self.validate([("BBBBBBBBBBBB", "30.60")])

    def test_extra_recipient_with_same_group_total_fails(self):
        with self.assertRaisesRegex(ValueError, "000000000000/1305/FY2021: raw=0, cleaned=1"):
            self.validate([("000000000000", "1"), ("AAAAAAAAAAAA", "9.30"),
                           ("BBBBBBBBBBBB", "20.30")])

    def test_psc_year_total_check_remains(self):
        with self.assertRaisesRegex(ValueError, "PSC/FY totals differ"):
            self.validate([("AAAAAAAAAAAA", "10.30"), ("BBBBBBBBBBBB", "20.31")])


if __name__ == "__main__":
    unittest.main()
