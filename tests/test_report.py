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


class SpotSection(unittest.TestCase):
    def test_table_from_day_by_day_rows(self):
        import csv
        fields = ["lead_h", "test", "area", "method", "spots", "rows", "spill_blocks", "alerts", "hits",
                  "misses", "false_alarms", "hit_rate", "false_alarm_share", "csi"]
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "model_spots.csv"
            with p.open("w", newline="") as fh:
                w = csv.DictWriter(fh, fieldnames=fields)
                w.writeheader()
                for area in ("3 km", "3 km + upstream"):
                    for m, c in (("persistence", "0.2"), ("rain model", "0.3"), ("own threshold", "")):
                        for test in ("hold-out", "day by day"):
                            w.writerow({"lead_h": "24", "test": test, "area": area, "method": m, "spots": "9",
                                        "rows": "50", "spill_blocks": "1200", "alerts": "5", "hits": "1",
                                        "misses": "1", "false_alarms": "1", "hit_rate": "0.5",
                                        "false_alarm_share": "0.6", "csi": c})
            L = report.spot_section(p)
            rows = [x for x in L if x.startswith("| 1 day before")]
            self.assertEqual(len(rows), 2)                  # one per area, hold-out rows ignored
            self.assertIn("| 3 km + upstream | 9 | 1,200 | 0.20 (50% caught, 60% false) | 0.30", rows[1])
            self.assertTrue(rows[0].endswith("| – |"))
            self.assertEqual(report.spot_section(Path(d) / "none.csv"), [])


if __name__ == "__main__":
    unittest.main()
