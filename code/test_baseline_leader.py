"""Check production baseline-leader calculations using synthetic amounts.

After approving execution, run from the repository root:
    .venv/bin/python -B code/test_baseline_leader.py

Reads no data files and writes no files. Standard library only.
"""

from decimal import Decimal
import unittest

from calculate_baseline_leader import calculate_leader_shares


class BaselineLeaderTests(unittest.TestCase):
    def setUp(self):
        self.amounts = {
            ("A", "1305", 2017): Decimal(60),
            ("A", "1305", 2021): Decimal(60),
            ("B", "1305", 2021): Decimal(100),
            ("A", "1305", 2022): Decimal(100),
            ("B", "1305", 2022): Decimal(300),
            ("B", "1305", 2023): Decimal(50),
        }

    def test_pooled_baseline_and_separate_pscs(self):
        # A wins the pooled baseline despite B winning its final year.
        self.amounts["B", "1310", 2017] = Decimal(200)
        rows = calculate_leader_shares(self.amounts, ["1305", "1310"], range(2017, 2026))
        leaders = {psc: leader for psc, year, leader, share in rows}
        self.assertEqual(leaders, {"1305": "A", "1310": "B"})

    def test_later_spending_does_not_change_leader(self):
        rows = calculate_leader_shares(self.amounts, ["1305"], range(2017, 2026))
        self.assertTrue(all(row[2] == "A" for row in rows))
        row = next(row for row in rows if row[1] == 2022)
        self.assertEqual(Decimal(row[3]), Decimal("0.25"))

    def test_absent_leader_has_zero_share(self):
        rows = calculate_leader_shares(self.amounts, ["1305"], range(2017, 2026))
        row = next(row for row in rows if row[1] == 2023)
        self.assertEqual(Decimal(row[3]), Decimal(0))

    def test_zero_total_has_undefined_share(self):
        rows = calculate_leader_shares(self.amounts, ["1305"], range(2017, 2026))
        row = next(row for row in rows if row[1] == 2024)
        self.assertEqual(row[3], "")

    def test_exact_baseline_tie_stops(self):
        self.amounts["B", "1305", 2021] = Decimal(120)
        with self.assertRaisesRegex(ValueError, "exact baseline tie"):
            calculate_leader_shares(self.amounts, ["1305"], range(2017, 2026))


if __name__ == "__main__":
    unittest.main()
