"""Tests for site/build_latest.py (mocked data, no network). Run: python3 -m unittest discover tests"""
import datetime as dt
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "site"))
import build_latest as bl  # noqa: E402

UTC = dt.timezone.utc
NOW = dt.datetime(2026, 12, 24, 12, 5, tzinfo=UTC)
SPOTS = {"Beach": (50.78, -0.70)}


def state_row(oid, status, lat=50.781, lon=-0.701, ended=None, company="Southern Water", start=None):
    return {"company": company, "id": oid, "status": str(status),
            "status_start": start or "2026-12-24T10:00:00+00:00", "event_start": "",
            "event_end": ended or "", "lat": str(lat), "lon": str(lon), "water": "ENGLISH CHANNEL"}


def runs(at="2026-12-24T11:58:00+00:00", failed=""):
    return [{"run_at": at, "feeds_failed": failed}]


def fake_api(rain_per_hour=0.0, n_locations=1):
    start = dt.datetime(2026, 12, 22, tzinfo=UTC)
    times = [(start + dt.timedelta(hours=h)).strftime("%Y-%m-%dT%H:%M") for h in range(24 * 7)]
    one = {"hourly": {"time": times, "precipitation": [rain_per_hour] * len(times)}}
    return lambda url, params: [one] * n_locations if n_locations > 1 else one


class Latest(unittest.TestCase):
    def doc(self, state, runs_rows=None, rain=0.0, rains=None):
        if rains is None:
            rains = bl.fetch_rain_all(SPOTS, NOW, fetch=fake_api(rain))
        return bl.build(NOW, state, runs() if runs_rows is None else runs_rows, rains, SPOTS)

    def test_quiet_spot_is_low_with_rain_and_outlook(self):
        d = self.doc([state_row("A", 0, ended="2026-10-01T00:00:00+00:00")])
        s = d["spots"][0]
        self.assertEqual(s["level"], "LOW")
        self.assertEqual(len(s["hourly"]), 96)
        self.assertEqual([o["level"] for o in s["outlook"]], ["LOW"] * 4)
        self.assertEqual(s["outlook"][0]["date"], "2026-12-24")
        self.assertEqual(s["nearby"][0]["water"], "English Channel")
        self.assertIn("not a water quality test", d["disclaimer"])

    def test_spilling_overflow_is_high(self):
        s = self.doc([state_row("A", 1)])["spots"][0]
        self.assertEqual(s["level"], "HIGH")
        self.assertEqual(s["nearby"][0]["sinceH"], 2.1)
        self.assertEqual(s["outlook"][0]["level"], "HIGH")   # today at least the live level

    def test_very_long_spill_is_flagged_but_still_high(self):
        s = self.doc([state_row("A", 1, start="2026-10-01T00:00:00+00:00")])["spots"][0]
        self.assertEqual(s["level"], "HIGH")
        self.assertTrue(s["nearby"][0]["long"])
        self.assertIn("monitor fault", s["reasons"][0])
        s = self.doc([state_row("A", 1, start="2026-12-20T00:00:00+00:00")])["spots"][0]  # 4.5 days
        self.assertNotIn("long", s["nearby"][0])
        self.assertNotIn("monitor fault", s["reasons"][0])

    def test_offline_monitor_never_green(self):
        s = self.doc([state_row("A", 0), state_row("B", -1, lat=50.782)])["spots"][0]
        self.assertEqual(s["level"], "UNKNOWN")
        self.assertEqual(s["outlook"][0]["level"], "UNKNOWN")
        self.assertFalse(any("none spilling" in r for r in s["reasons"]))

    def test_stale_data_and_failed_feed_are_unknown(self):
        s = self.doc([state_row("A", 1)], runs_rows=runs(at="2026-12-24T06:00:00+00:00"))["spots"][0]
        self.assertEqual(s["level"], "UNKNOWN")                 # even a spill: data too old to trust
        self.assertIn("6 h old", s["reasons"][0])
        s = self.doc([state_row("A", 0)], runs_rows=runs(failed="Southern Water"))["spots"][0]
        self.assertEqual(s["level"], "UNKNOWN")
        s = self.doc([state_row("A", 0)], runs_rows=[])["spots"][0]
        self.assertEqual(s["level"], "UNKNOWN")

    def test_missing_rain_is_unknown(self):
        s = self.doc([state_row("A", 0)], rains={})["spots"][0]
        self.assertEqual(s["level"], "UNKNOWN")
        self.assertEqual(s["outlook"], [])

    def test_rain_outlook_needs_a_recently_active_overflow(self):
        recent = "2026-12-01T00:00:00+00:00"
        s = self.doc([state_row("A", 0, ended=recent)], rain=1.0)["spots"][0]   # 24 mm/day
        self.assertEqual([o["level"] for o in s["outlook"][1:]], ["ELEVATED"] * 3)
        self.assertEqual(s["outlook"][1]["rain_mm"], 24.0)
        s = self.doc([state_row("A", 0, ended="2025-01-01T00:00:00+00:00")], rain=1.0)["spots"][0]
        self.assertEqual([o["level"] for o in s["outlook"][1:]], ["LOW"] * 3)

    def test_area_overflows_and_far_ones_left_out(self):
        d = self.doc([state_row("A", 0), state_row("FAR", 0, lat=55.0, lon=-3.0, company="Scottish Water")])
        self.assertEqual([o["id"] for o in d["overflows"]], ["A"])
        self.assertIn("lat", d["overflows"][0])

    def test_fetch_checks_location_count_and_gaps(self):
        with self.assertRaises(RuntimeError):
            bl.fetch_rain_all({"a": (50, 0), "b": (51, 0)}, NOW, fetch=fake_api(0, n_locations=1))
        two = bl.fetch_rain_all({"a": (50, 0), "b": (51, 0)}, NOW, fetch=fake_api(0, n_locations=2))
        self.assertEqual(set(two), {"a", "b"})
        times = ["2026-12-24T00:00"]
        with self.assertRaises(RuntimeError):
            bl.rain_summary(times, [0.0], NOW)

    def test_logged_rain_fallback(self):
        rows = [{"run_at": "2026-12-24T11:58:00+00:00", "spot": "Beach", "past48_mm": "3.5",
                 "next24_mm": "1", "next48_mm": "2"},
                {"run_at": "2026-12-23T11:58:00+00:00", "spot": "Old", "past48_mm": "1",
                 "next24_mm": "1", "next48_mm": "1"}]
        r = bl.logged_rain(rows, NOW)
        self.assertEqual(set(r), {"Beach"})
        s = self.doc([state_row("A", 0)], rains=r)["spots"][0]
        self.assertEqual((s["level"], s["hourly"], s["rain"]["past48"]), ("LOW", None, 3.5))

    def test_write_is_compact_json(self):
        import json
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "data" / "latest.json"
            bl.write(self.doc([state_row("A", 0)]), p)
            self.assertEqual(json.loads(p.read_text())["spots"][0]["name"], "Beach")
            self.assertNotIn("\n ", p.read_text())
            self.assertNotIn("0.0,", p.read_text())   # whole numbers written as ints



def ev(run_at, change, oid, status, status_start="", start="", end="", lat=50.781, lon=-0.701):
    return {"run_at": run_at, "change": change, "company": "Southern Water", "id": oid,
            "status": str(status), "status_start": status_start, "event_start": start,
            "event_end": end, "lat": str(lat), "lon": str(lon), "water": "ENGLISH CHANNEL"}


class SpillHistory(unittest.TestCase):
    """The per-spot "Spill history" chart data (spills per day, rain per day)."""
    RUNS = [{"run_at": "2026-12-20T09:00:00+00:00", "feeds_failed": ""},
            {"run_at": "2026-12-24T11:58:00+00:00", "feeds_failed": ""}]

    def hist(self, events, state, data=None, days=7):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            return bl.spill_history(SPOTS, self.RUNS, events, state, NOW, days=days, data=Path(data or tmp))

    def test_days_split_and_counted(self):
        # A: spilled 21 Dec 22:00 -> 22 Dec 02:00 (2 h + 2 h); B far away (ignored)
        events = [ev("2026-12-21T22:30:00+00:00", "spill_start", "A", 1, "2026-12-21T22:00:00+00:00",
                     "2026-12-21T22:00:00+00:00"),
                  ev("2026-12-22T02:30:00+00:00", "spill_stop", "A", 0, "2026-12-22T02:00:00+00:00",
                     "2026-12-21T22:00:00+00:00", "2026-12-22T02:00:00+00:00"),
                  ev("2026-12-22T05:00:00+00:00", "spill_start", "B", 1, "2026-12-22T04:00:00+00:00",
                     "2026-12-22T04:00:00+00:00", lat=51.5, lon=0.1)]
        state = [state_row("A", 0, ended="2026-12-22T02:00:00+00:00"),
                 state_row("B", 1, lat=51.5, lon=0.1, start="2026-12-22T04:00:00+00:00")]
        h = self.hist(events, state)
        self.assertEqual(h["days"], [f"2026-12-{d}" for d in range(18, 25)])
        row = h["spots"]["Beach"]["days"]
        self.assertEqual(row[:2], [None, None])          # 18-19 Dec: before logging began
        self.assertEqual(row[2], [0, 0, 0])               # 20 Dec: logged, nothing
        self.assertEqual(row[3], [1, 2, 0])               # 21 Dec: 2 h
        self.assertEqual(row[4], [1, 2, 0])               # 22 Dec: 2 h (B is too far away)
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:   # B upstream on a river to the spot: counts
            state[1]["event_start"] = "2026-12-22T04:00:00+00:00"
            h = bl.spill_history(SPOTS, self.RUNS, events, state, NOW, days=7, data=Path(tmp),
                                 links={"Beach": {"B": (9.0, "R")}})
        self.assertEqual(h["spots"]["Beach"]["days"][4][0], 2)
        self.assertEqual(h["spots"]["Beach"]["rain"], [None] * 7)   # no rain history: unknown
        self.assertFalse(h["spots"]["Beach"]["long"])

    def test_overlaps_merge_and_ongoing_runs_to_now(self):
        # two overflows spilling at once count 1 h, not 2; C still spilling at NOW (12:05)
        events = [ev("2026-12-23T10:30:00+00:00", "spill_start", "A", 1, "2026-12-23T10:00:00+00:00",
                     "2026-12-23T10:00:00+00:00"),
                  ev("2026-12-23T10:30:00+00:00", "spill_start", "C", 1, "2026-12-23T10:00:00+00:00",
                     "2026-12-23T10:00:00+00:00", lat=50.782),
                  ev("2026-12-23T11:30:00+00:00", "spill_stop", "A", 0, "2026-12-23T11:00:00+00:00",
                     "2026-12-23T10:00:00+00:00", "2026-12-23T11:00:00+00:00")]
        state = [state_row("A", 0, ended="2026-12-23T11:00:00+00:00"),
                 {**state_row("C", 1, lat=50.782, start="2026-12-23T10:00:00+00:00"),
                  "event_start": "2026-12-23T10:00:00+00:00"}]
        row = self.hist(events, state)["spots"]["Beach"]["days"]
        self.assertEqual(row[5][:2], [2, 14])             # 23 Dec 10:00-24:00, A inside C
        self.assertEqual(row[6][:2], [1, 12.1])           # 24 Dec 00:00-12:05 (now)

    def test_offline_day_flagged(self):
        events = [ev("2026-12-22T08:00:00+00:00", "offline", "A", -1, "2026-12-22T07:00:00+00:00"),
                  ev("2026-12-22T15:00:00+00:00", "back_online", "A", 0, "2026-12-22T14:00:00+00:00")]
        row = self.hist(events, [state_row("A", 0)])["spots"]["Beach"]["days"]
        self.assertEqual(row[4], [0, 0, 1])
        self.assertEqual(row[3][2], 0)

    def test_rain_from_history_cells_saved_days_only(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            rh = Path(tmp) / "rain_history"
            rh.mkdir()
            (rh / "cells.csv").write_text("cell,lat,lon,overflows\n508_-5,50.8,-0.75,3\n")
            hdr = "cell,var," + ",".join(f"h{h:02d}" for h in range(24)) + "\n"
            wet = "508_-5,obs," + ",".join(["10"] * 12 + ["0"] * 12) + "\n"     # 12 mm
            fcst = "508_-5,d1," + ",".join(["99"] * 24) + "\n"                  # forecast row: ignored
            failed = "508_-5,obs," + ",".join([""] * 24) + "\n"
            for d in ("17", "18", "19", "20", "21"):
                (rh / f"2026-12-{d}.csv").write_text(hdr)                       # saved, dry
            (rh / "2026-12-22.csv").write_text(hdr + wet + fcst)
            (rh / "2026-12-23.csv").write_text(hdr + failed)
            h = self.hist([], [state_row("A", 0)], data=tmp)
        # 18-21 dry, 22 wet, 23 failed fetch (unknown), 24 not saved yet (unknown)
        self.assertEqual(h["spots"]["Beach"]["rain"], [0, 0, 0, 0, 12, None, None])

    def test_reuse_previous_daily_rain_when_fetch_failed(self):
        prev = {"generated": "2026-12-24T09:00:00+00:00", "spots": [{"name": "Beach", "outlook": [
            {"date": "2026-12-23", "rain_mm": 9, "level": "LOW"},
            {"date": "2026-12-24", "rain_mm": 1, "level": "LOW"},
            {"date": "2026-12-25", "rain_mm": 22, "level": "LOW"}]}]}
        rains = {"Beach": {"past48": 0.0, "next24": 1.0, "next48": 20.0, "hourly": None, "days": None}}
        self.assertIsNotNone(bl.reuse_days(rains, prev, NOW))
        self.assertEqual([(d.isoformat(), mm) for d, mm in rains["Beach"]["days"]],
                         [("2026-12-24", 1), ("2026-12-25", 22)])            # yesterday dropped
        d = bl.build(NOW, [state_row("A", 0, ended="2026-12-01T00:00:00+00:00")], runs(), rains, SPOTS)
        self.assertEqual([o["level"] for o in d["spots"][0]["outlook"]], ["LOW", "ELEVATED"])
        # too old, or a fresh fetch already has days: nothing reused
        old = {**prev, "generated": "2026-12-24T04:00:00+00:00"}
        r2 = {"Beach": {"past48": 0, "next24": 0, "next48": 0, "hourly": None, "days": None}}
        self.assertIsNone(bl.reuse_days(r2, old, NOW))
        self.assertIsNone(r2["Beach"]["days"])
        self.assertIsNone(bl.reuse_days({}, prev, NOW))
        chained = {**prev, "generated": "2026-12-24T11:00:00+00:00", "rain_days_from": "2026-12-24T04:00:00+00:00"}
        self.assertIsNone(bl.reuse_days(r2, chained, NOW))                  # an earlier reuse doesn't renew it

    def test_build_carries_history(self):
        d = bl.build(NOW, [state_row("A", 0)], runs(), bl.fetch_rain_all(SPOTS, NOW, fetch=fake_api()),
                     SPOTS, history={"days": [], "spots": {}})
        self.assertEqual(d["history"], {"days": [], "spots": {}})


class PrototypeBuild(unittest.TestCase):
    def test_snapshot_embeds_data_and_drops_leaflet(self):
        sys.path.insert(0, str(ROOT / "site" / "prototype"))
        import build
        page = (ROOT / "site" / "index.html").read_text()
        self.assertIn(build.MARK, page)
        self.assertIn("vendor/leaflet/leaflet.js", page)
        for data in (ROOT / "site" / "prototype" / "snapshot_2026-12-19.json", ROOT / "site" / "data" / "latest.json"):
            html = build.build(data, bathing_path=ROOT / "site" / "data" / "bathing.json")
            self.assertNotIn(build.MARK, html)
            self.assertNotIn("leaflet.js", html)
            self.assertEqual(html.count("</script>"), page.count("</script>") - 1)   # data can't close a tag
            self.assertIn("not a safety guarantee", html)
            self.assertIn('"LAND":[[[', html)


if __name__ == "__main__":
    unittest.main()
