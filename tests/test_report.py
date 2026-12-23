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


class GroupTable(unittest.TestCase):
    def row(self, group, method, spills, csi):
        return {"lead_h": "24", "group_by": "kind", "group": group, "method": method, "rows": "100",
                "spill_blocks": str(spills), "hit_rate": "0.5", "false_alarm_share": "0.5", "csi": str(csi)}

    def test_verdicts_and_order(self):
        g = [self.row("river", "persistence", 50, 0.2), self.row("river", "rain model", 50, 0.3),
             self.row("sea", "persistence", 40, 0.3), self.row("sea", "rain model", 40, 0.31),
             self.row("estuary", "persistence", 5, 0.1), self.row("estuary", "rain model", 5, 0.5),
             self.row("unknown", "persistence", 0, ""), self.row("unknown", "rain model", 0, "")]
        L = report.group_table(g, 24, "kind", report.KIND_ORDER)
        self.assertEqual(len(L), 3)                     # unknown (no spills) left out
        self.assertTrue(L[0].startswith("| sea ") and "about level" in L[0])
        self.assertIn("too few spills", L[1])
        self.assertIn("rain model better", L[2])


if __name__ == "__main__":
    unittest.main()
