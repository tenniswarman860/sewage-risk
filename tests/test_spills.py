"""Tests for analysis/spills.py on small synthetic histories. Run: python3 -m unittest discover tests"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "analysis"))
import spills  # noqa: E402

D = "2026-12-19T"


def ts(hm):
    return f"{D}{hm}:00+00:00"


def run(hm, failed=""):
    return {"run_at": ts(hm), "feeds_failed": failed}


def row(hm, change, oid, status, status_start="", start="", end="", company="Co"):
    return {"run_at": ts(hm) if hm else "", "change": change, "company": company, "id": oid,
            "status": status, "status_start": ts(status_start) if status_start else "",
            "event_start": ts(start) if start else "", "event_end": ts(end) if end else "",
            "lat": "50.8", "lon": "-0.8", "water": "Sea"}


def state(oid, status, status_start="", start="", end=""):
    return row("", "", oid, status, status_start, start, end)


RUNS = [run(f"{h:02d}:30") for h in range(0, 10)]


class Build(unittest.TestCase):
    def build(self, events, st, runs=RUNS):
        sp, off = spills.build(runs, events, st)
        return {(s["id"], s["start"][11:16]): s for s in sp}, off

    def test_feed_end(self):
        sp, _ = self.build([row("01:30", "spill_start", "A", "1", "01:05", "01:05"),
                            row("02:30", "spill_stop", "A", "0", "02:10", "01:05", "02:10")],
                           [state("A", "0", "02:10", "01:05", "02:10")])
        s = sp[("A", "01:05")]
        self.assertEqual((s["status"], s["end_source"], s["end"], s["duration_h"]),
                         ("ended", "feed", ts("02:10"), 1.08))
        self.assertEqual(s["in_window"], 1)

    def test_poll_end_when_company_gives_none(self):
        sp, _ = self.build([row("01:30", "spill_start", "A", "1", "01:05", "01:05"),
                            row("03:30", "spill_stop", "A", "0", "03:00", "01:05", "")],
                           [state("A", "0", "03:00", "01:05", "")])
        s = sp[("A", "01:05")]
        self.assertEqual((s["end_source"], s["end"]), ("poll", ts("03:00")))

    def test_bounded_when_new_spill_replaces_old(self):
        sp, _ = self.build([row("01:30", "spill_start", "A", "1", "01:05", "01:05"),
                            row("02:30", "event_update", "A", "1", "01:05", "01:05"),   # hypothetically re-logged
                            row("04:30", "event_update", "A", "1", "04:00", "04:00"),
                            row("05:30", "spill_stop", "A", "0", "05:10", "04:00", "05:10")],
                           [state("A", "0", "05:10", "04:00", "05:10")])
        s = sp[("A", "01:05")]
        self.assertEqual((s["end_source"], s["end_min"], s["end_max"], s["end"]),
                         ("bounded", ts("02:30"), ts("04:00"), ts("03:15")))
        self.assertEqual(sp[("A", "04:00")]["end_source"], "feed")

    def test_lost_when_monitor_goes_offline(self):
        sp, off = self.build([row("01:30", "spill_start", "A", "1", "01:05", "01:05"),
                              row("02:30", "offline", "A", "-1", "02:15", "01:05", "")],
                             [state("A", "-1", "02:15", "01:05", "")])
        s = sp[("A", "01:05")]
        self.assertEqual((s["status"], s["end_source"], s["end_min"]), ("unknown_end", "lost", ts("01:30")))
        self.assertEqual([(o["start"], o["end"]) for o in off], [(ts("02:15"), "")])

    def test_monitor_back_mid_spill_reopens_it(self):
        """Missing for an hour while spilling, then back still spilling, then stops."""
        sp, off = self.build([row("01:30", "spill_start", "A", "1", "01:05", "01:05"),
                              row("02:30", "offline", "A", "-1", "02:30", "01:05", ""),
                              row("03:30", "spill_start", "A", "1", "01:05", "01:05"),
                              row("05:30", "spill_stop", "A", "0", "05:00", "01:05", "")],
                             [state("A", "0", "05:00", "01:05", "")])
        s = sp[("A", "01:05")]
        self.assertEqual((s["status"], s["end_source"], s["end"]), ("ended", "poll", ts("05:00")))
        self.assertEqual([(o["start"], o["end"]) for o in off], [(ts("02:30"), ts("03:30"))])

    def test_ongoing_and_pre_window(self):
        sp, _ = self.build([row("06:30", "spill_start", "B", "1", "06:00", "06:00")],
                           [state("B", "1", "06:00", "06:00"),
                            {**state("C", "0"), "event_start": "2026-11-01T10:00:00+00:00",
                             "event_end": "2026-11-01T12:00:00+00:00"}])
        b = sp[("B", "06:00")]
        self.assertEqual((b["status"], b["end"], b["duration_h"]), ("ongoing", "", 3.5))
        c = sp[("C", "10:00")]
        self.assertEqual((c["status"], c["in_window"]), ("ended", 0))

    def test_whole_spill_between_polls_and_dedupe(self):
        sp, _ = self.build([row("02:30", "event_update", "A", "0", "02:00", "01:40", "02:00"),
                            row("05:30", "event_update", "A", "0", "05:00", "04:40", "05:00")],
                           [state("A", "0", "05:00", "04:40", "05:00")])
        self.assertEqual(sorted(sp), [("A", "01:40"), ("A", "04:40")])

    def test_offline_then_back(self):
        _, off = self.build([row("01:30", "offline", "A", "-1", "01:00", "", ""),
                             row("04:30", "back_online", "A", "0", "04:00", "", "")],
                            [state("A", "0", "04:00")])
        self.assertEqual([(o["start"], o["end"], o["duration_h"]) for o in off],
                         [(ts("01:00"), ts("04:30"), 3.5)])


class Coverage(unittest.TestCase):
    def test_gaps_and_failed_feeds(self):
        runs = [run("00:30"), run("01:30"), run("02:30", "Co"), run("05:30")]
        cov = {c["company"]: c for c in spills.coverage(runs, {"Co", "Other"})}
        self.assertEqual((cov["Co"]["ok_runs"], cov["Co"]["gaps"], cov["Co"]["longest_gap_h"]), (3, 1, 4.0))
        self.assertEqual((cov["Other"]["ok_runs"], cov["Other"]["gaps"]), (4, 1))
        self.assertEqual(cov["Co"]["missed_h"], 3.0)


if __name__ == "__main__":
    unittest.main()
