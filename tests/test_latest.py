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
