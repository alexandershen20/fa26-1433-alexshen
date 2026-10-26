"""Check the production HHI function against known answers.

After approving execution, run from the repository root:
    .venv/bin/python -B code/test_concentration.py

Uses only the standard library; reads no data and writes no files.
"""

from decimal import Decimal
import unittest

from calculate_concentration import calculate_hhi


class HHITests(unittest.TestCase):
    def test_known_answers(self):
        cases = [
            ([100], "1"),
            ([50, 50], "0.5"),
            ([25, 25, 25, 25], "0.25"),
            ([75, 25], "0.625"),
        ]
        for amounts, expected in cases:
            with self.subTest(amounts=amounts):
                self.assertEqual(calculate_hhi([Decimal(n) for n in amounts]), Decimal(expected))

    def test_scaling_does_not_change_hhi(self):
        amounts = [Decimal("75"), Decimal("25")]
        self.assertEqual(calculate_hhi(amounts), calculate_hhi([n * 10 for n in amounts]))

    def test_no_positive_obligations_is_undefined(self):
        self.assertIsNone(calculate_hhi([]))


if __name__ == "__main__":
    unittest.main()
