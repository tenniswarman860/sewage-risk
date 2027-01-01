"""Offline tests for logger.py with mocked feeds. Run: python3 -m unittest discover tests"""
import csv
import datetime as dt
import io
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import logger  # noqa: E402

UTC = dt.timezone.utc
NOW = dt.datetime(2026, 12, 20, 19, 0, tzinfo=UTC)


def ms(d):
    return int(d.timestamp() * 1000)


def scot(asset, status_id, published, device=None, start=None, end=None):
    return {"ASSET_ID": asset, "OVERFLOW_STATUS_ID": status_id,
            "OVERFLOW_STATUS_DESCRIPTION": {13: "OF - Overflowing", 14: "RO - Recent Overflow",
                                            15: "NO - No Overflows", 16: "DA - No Data Available"}[status_id],
            "OVERFLOW_START_DATETIME": ms(start) if start else None,
            "OVERFLOW_END_DATETIME": ms(end) if end else None,
            "LAST_TRANSMITTED_DATETIME": ms(published) if published else None,
            "DEVICE_LAST_TRANSMITTED_DATETIME": ms(device) if device else None,
            "DISCHARGE_OVERFLOW_LOCATION_LATITUDE": 55.6, "DISCHARGE_OVERFLOW_LOCATION_LONGITUDE": -4.5,
            "RECEIVING_WATER": "carmel water"}


H = dt.timedelta(hours=1)


class ScottishStaleness(unittest.TestCase):
    def parse(self, recs, now=NOW):
        with redirect_stderr(io.StringIO()) as err:
            rows = logger.parse_scottish(recs, now=now)
        return {r["id"]: r for r in rows}, err.getvalue()

    def test_fresh_feed_maps_normally(self):
        p = NOW - H
        rows, err = self.parse([scot("A", 13, p, p, start=NOW - 3 * H),
                                scot("B", 15, p, p, start=NOW - 30 * H, end=NOW - 28 * H),
                                scot("C", 16, p, p)])
        self.assertEqual([rows[k]["status"] for k in "ABC"], ["1", "0", "-1"])
        self.assertEqual(rows["A"]["event_end"], "")
        self.assertEqual(rows["B"]["status_start"], logger.iso(NOW - 28 * H))
        self.assertEqual(err, "")

    def test_frozen_feed_is_all_unknown(self):
        p = NOW - 46 * H   # like 18 Dec 21:00 seen on 20 Dec
        rows, err = self.parse([scot("A", 13, p, p + H / 2, start=p - 2 * H),
                                scot("B", 15, p, p, start=p - 30 * H, end=p - 28 * H)])
        self.assertEqual({r["status"] for r in rows.values()}, {"-1"})
        self.assertIn("treating every status as unknown", err)
        # spill times are kept from the raw data; "unknown since" = last heard
        self.assertEqual(rows["A"]["event_start"], logger.iso(p - 2 * H))
        self.assertEqual(rows["A"]["event_end"], "")
        self.assertEqual(rows["A"]["status_start"], logger.iso(p + H / 2))
        self.assertEqual(rows["B"]["event_end"], logger.iso(p - 28 * H))

    def test_one_silent_device(self):
        p = NOW - H
        rows, _ = self.parse([scot("A", 15, p, NOW - 50 * H), scot("B", 15, p, NOW - 47 * H)])
        self.assertEqual(rows["A"]["status"], "-1")
        self.assertEqual(rows["B"]["status"], "0")

    def test_no_timestamps_behaves_as_before(self):
        rows, err = self.parse([scot("A", 13, None, start=NOW - H), scot("B", 14, None)])
        self.assertEqual(rows["A"]["status"], "1")
        self.assertEqual(rows["B"]["status"], "0")
        self.assertEqual(err, "")


class Classify(unittest.TestCase):
    def row(self, status, s="a", e="b"):
        return {"status": status, "event_start": s, "event_end": e}

    def test_changes(self):
        c = logger.classify
        self.assertEqual(c(None, self.row("0")), "new")
        self.assertEqual(c(self.row("0"), self.row("1")), "spill_start")
        self.assertEqual(c(self.row("1"), self.row("0")), "spill_stop")
        self.assertEqual(c(self.row("0"), self.row("-1")), "offline")
        self.assertEqual(c(self.row("-1"), self.row("0")), "back_online")
        self.assertEqual(c(self.row("-1"), self.row("1")), "spill_start")
        self.assertEqual(c(self.row("0"), self.row("0", e="c")), "event_update")
        self.assertIsNone(c(self.row("0"), self.row("0")))


class MainRun(unittest.TestCase):
    """Two full runs in a temp data dir: Scottish feed freezes between them."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        d = Path(self.tmp.name)
        self.patches = [mock.patch.object(logger, "DATA", d), mock.patch.object(logger, "STATE", d / "state.csv"),
                        mock.patch.object(logger, "RUNS", d / "runs.csv"),
                        mock.patch.object(logger.sr, "SPOTS", {"Spot": (50.8, -0.8)}),
                        mock.patch.object(logger.sr, "fetch_rain",
                                          return_value={"past48": 1.0, "next24": 2.0, "next48": 3.0})]
        for p in self.patches:
            p.start()
        self.dir = d

    def tearDown(self):
        for p in self.patches:
            p.stop()
        self.tmp.cleanup()

    def run_with(self, scot_recs, england_rows, now):
        feeds = {"Southern Water": lambda: [dict(r) for r in england_rows],
                 "Scottish Water": lambda: logger.parse_scottish(scot_recs, now=now)}
        with mock.patch.object(logger, "all_feeds", return_value=feeds), \
                redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            logger.main()

    def read(self, name):
        p = self.dir / name
        if not p.exists():
            return []
        with p.open() as fh:
            return list(csv.DictReader(fh))

    def test_freeze(self):
        eng = [{"company": "Southern Water", "id": f"S{i}", "status": "0", "status_start": "",
                "event_start": "", "event_end": "", "lat": 50.8, "lon": -0.8, "water": "Sea"} for i in range(10)]
        p = NOW - H
        recs = [scot(f"C{i}", 15, p, p) for i in range(10)] + [scot("C99", 13, p, p, start=NOW - 2 * H)]
        self.run_with(recs, eng, NOW)
        state = {r["id"]: r for r in self.read("state.csv")}
        self.assertEqual(state["C99"]["status"], "1")
        # same data, 10 hours later: the feed has frozen
        self.run_with(recs, eng, NOW + 10 * H)
        state = {r["id"]: r for r in self.read("state.csv")}
        self.assertEqual({state[f"C{i}"]["status"] for i in range(10)} | {state["C99"]["status"]}, {"-1"})
        self.assertEqual({state[f"S{i}"]["status"] for i in range(10)}, {"0"})
        month = f"{dt.datetime.now(UTC):%Y-%m}.csv"
        events = self.read(f"events/{month}")
        self.assertEqual(len(events), 11)
        self.assertEqual({e["change"] for e in events}, {"offline"})
        runs = self.read("runs.csv")
        self.assertEqual(runs[-1]["offline"], "11")
        self.assertEqual(runs[-1]["feeds_ok"], "2")

    def test_repeated_ids_refetched_then_counted_once(self):
        """A feed paged while it was republished: ids repeat, others go missing (Severn Trent, 31 Dec)."""
        row = lambda i: {"company": "Southern Water", "id": f"S{i}", "status": "0", "status_start": "",  # noqa: E731
                         "event_start": "", "event_end": "", "lat": 50.8, "lon": -0.8, "water": "Sea"}
        good = [row(i) for i in range(20)]
        bad = [row(i) for i in range(15)] + [row(i) for i in range(5)]     # 20 rows, only 15 distinct
        self.run_with([], good, NOW)
        calls = []

        def run(*pages):
            feeds = {"Southern Water": lambda: calls.append(1) or [dict(r) for r in pages[len(calls) - 1]],
                     "Thames Water": lambda: [dict(row(0), company="Thames Water", id="T1")]}
            with mock.patch.object(logger, "all_feeds", return_value=feeds), \
                    redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
                logger.main()

        run(bad, good)                       # retry gets a clean copy
        self.assertEqual(len(calls), 2)
        self.assertEqual(len(self.read("state.csv")), 21)
        self.assertEqual(self.read("runs.csv")[-1]["feeds_failed"], "")
        calls.clear()
        run(bad, bad)                        # still inconsistent: 15 of 20 is a failed feed, state kept
        self.assertEqual(len(self.read("state.csv")), 21)
        self.assertEqual(self.read("runs.csv")[-1]["feeds_failed"], "Southern Water")
        month = f"{dt.datetime.now(UTC):%Y-%m}.csv"
        self.assertEqual([e["change"] for e in self.read(f"events/{month}")], [])   # T1: first run, no "new"

    def test_missing_overflows_kept_as_unknown_not_new(self):
        """A working feed leaves out a few overflows for an hour (United Utilities, 1 Jan 2027)."""
        row = lambda i, st="0": {"company": "Southern Water", "id": f"S{i}", "status": st,  # noqa: E731
                                 "status_start": "", "event_start": "", "event_end": "",
                                 "lat": 50.8, "lon": -0.8, "water": "Sea"}
        full = [row(i) for i in range(19)] + [row(19, "1")]
        month = f"{dt.datetime.now(UTC):%Y-%m}.csv"
        self.run_with([], full, NOW)
        self.run_with([], full[:18], NOW + H)                 # S18, S19 missing (18 of 20 > 90%)
        state = {r["id"]: r for r in self.read("state.csv")}
        self.assertEqual(len(state), 20)
        self.assertEqual((state["S18"]["status"], state["S19"]["status"]), ("-1", "-1"))
        self.assertTrue(state["S19"]["status_start"])           # unknown since this run
        self.run_with([], full[:18], NOW + 2 * H)             # still missing: kept, no new rows
        self.run_with([], full, NOW + 3 * H)                  # back
        state = {r["id"]: r for r in self.read("state.csv")}
        self.assertEqual((state["S18"]["status"], state["S19"]["status"]), ("0", "1"))
        changes = [(e["id"], e["change"]) for e in self.read(f"events/{month}")]
        self.assertEqual(changes, [("S18", "offline"), ("S19", "offline"),
                                   ("S18", "back_online"), ("S19", "spill_start")])
        self.assertNotIn("new", {c for _, c in changes})

    def test_missing_for_a_week_dropped(self):
        row = lambda i: {"company": "Southern Water", "id": f"S{i}", "status": "0",  # noqa: E731
                         "status_start": "", "event_start": "", "event_end": "",
                         "lat": 50.8, "lon": -0.8, "water": "Sea"}
        full = [row(i) for i in range(20)]
        self.run_with([], full, NOW)
        real_now = dt.datetime.now(UTC).replace(microsecond=0)
        self.run_with([], full[:19], NOW)
        self.assertEqual(len(self.read("state.csv")), 20)
        # pretend S19 has been unknown for 8 days
        rows = self.read("state.csv")
        for r in rows:
            if r["id"] == "S19":
                r["status_start"] = (real_now - 8 * 24 * H).isoformat()
        with (self.dir / "state.csv").open("w", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=logger.STATE_FIELDS)
            w.writeheader()
            w.writerows(rows)
        self.run_with([], full[:19], NOW)
        self.assertEqual(sorted(r["id"] for r in self.read("state.csv")), sorted(f"S{i}" for i in range(19)))


if __name__ == "__main__":
    unittest.main()
