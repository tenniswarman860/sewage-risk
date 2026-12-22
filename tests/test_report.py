"""Tests for analysis/report.py helpers. Run: python3 -m unittest discover tests"""
import datetime as dt
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "analysis"))
import report  # noqa: E402


class RainCoverage(unittest.TestCase):
    def test_lists_gaps_up_to_yesterday(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            for day in ("2026-12-18", "2026-12-20"):
                (d / f"{day}.csv").write_text("cell,var\n")
            (d / "cells.csv").write_text("cell\n")
            line = report.rain_coverage_line(d, today=dt.date(2026, 12, 22))
        self.assertIn("18 Dec to 20 Dec (2 days)", line)
        self.assertIn("Not yet saved: 19 Dec, 21 Dec", line)

    def test_empty(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertIn("none saved", report.rain_coverage_line(Path(tmp)))


if __name__ == "__main__":
    unittest.main()
