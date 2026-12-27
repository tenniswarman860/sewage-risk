"""Tests for site/build_bathing.py (mocked data, no network). Run: python3 -m unittest discover tests"""
import datetime as dt
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "site"))
import build_bathing as bb  # noqa: E402

UTC = dt.timezone.utc
NOW = dt.datetime(2026, 12, 24, 12, 5, tzinfo=UTC)


def site(sid, nation="England", lat=50.78, lon=-0.70, name=None):
    return {"id": sid, "name": name or sid, "nation": nation, "lat": str(lat), "lon": str(lon),
            "type": "coastal"}


def state_row(oid, status, lat=50.781, lon=-0.701, ended="", company="Southern Water",
              start="2026-12-24T10:00:00+00:00"):
    return {"company": company, "id": oid, "status": str(status), "status_start": start,
            "event_start": "", "event_end": ended, "lat": str(lat), "lon": str(lon), "water": "SEA"}


RUNS = [{"run_at": "2026-12-24T11:58:00+00:00", "feeds_failed": ""}]


def fake_api(rain_per_hour=0.0, calls=None, fail=None):
    start = dt.datetime(2026, 12, 22, tzinfo=UTC)
    times = [(start + dt.timedelta(hours=h)).strftime("%Y-%m-%dT%H:%M") for h in range(24 * 7)]

    def fetch(url, params):
        n = len(params["latitude"].split(","))
        if calls is not None:
            calls.append(n)
        if fail:
            raise RuntimeError(fail)
        one = {"hourly": {"time": times, "precipitation": [rain_per_hour] * len(times)}}
        return [one] * n if n > 1 else one
    return fetch


class Bathing(unittest.TestCase):
    def doc(self, sites, state, rain=0.0, cache=None, runs=RUNS):
        sites = bb.load_sites(sites)
        if cache is None:
            cache = {}
            bb.refresh({s["cell"] for s in sites}, cache, NOW, fetch=fake_api(rain), pause=0)
        return bb.build(NOW, sites, state, runs, cache)

    def test_quiet_england_site_is_low(self):
        d = self.doc([site("A")], [state_row("O1", 0, ended="2026-10-01T00:00:00+00:00")])
        s = d["sites"][0]
        self.assertEqual((s["level"], s["live"], s["overflows"]), ("LOW", True, 1))
        self.assertEqual(s["outlook"], ["LOW"] * 4)
        self.assertEqual(len(d["days"]), 4)
        self.assertNotIn("reasons", s)
        self.assertIn("not a water quality test", d["disclaimer"])

    def test_spill_is_high_and_listed(self):
        s = self.doc([site("A")], [state_row("O1", 1)])["sites"][0]
        self.assertEqual((s["level"], s["spilling"]), ("HIGH", ["O1"]))
        self.assertTrue(any("spilling now" in r for r in s["reasons"]))

    def test_long_spill_listed_only_when_present(self):
        d = self.doc([site("X")], [state_row("A", 1, start="2026-09-29T00:00:00+00:00")])
        self.assertEqual(d["sites"][0]["longSpill"], ["A"])
        self.assertEqual(d["sites"][0]["level"], "HIGH")
        d = self.doc([site("X")], [state_row("A", 1)])
        self.assertNotIn("longSpill", d["sites"][0])

    def test_wales_and_ni_never_green(self):
        d = self.doc([site("W", "Wales", 51.6, -4.0), site("N", "Northern Ireland", 54.6, -5.9)], [])
        for s in d["sites"]:
            self.assertEqual(s["level"], "UNKNOWN")
            self.assertFalse(s["live"])
            self.assertEqual(s["outlook"], ["UNKNOWN"] * 4)
            self.assertIn("No live overflow monitoring", s["reasons"][0])
        d = self.doc([site("W", "Wales", 51.6, -4.0)], [], rain=1.0)      # 24 mm a day
        self.assertEqual(d["sites"][0]["outlook"][1], "ELEVATED")         # rain alone still warns

    def test_offline_stale_and_missing_rain_are_unknown(self):
        s = self.doc([site("A")], [state_row("O1", -1)])["sites"][0]
        self.assertEqual(s["level"], "UNKNOWN")
        s = self.doc([site("A")], [state_row("O1", 1)],
                     runs=[{"run_at": "2026-12-24T06:00:00+00:00", "feeds_failed": ""}])["sites"][0]
        self.assertEqual(s["level"], "UNKNOWN")
        s = self.doc([site("A")], [state_row("O1", 0)], cache={})["sites"][0]
        self.assertEqual((s["level"], s["rain"], s["outlook"]), ("UNKNOWN", None, []))

    def test_grid_lookup_matches_plain_distance(self):
        # overflows scattered around a site at 59.9 N (lon degrees are short up there)
        state = [state_row(f"O{i}", 0, lat=59.9 + (i % 7 - 3) * 0.012, lon=-1.2 + (i // 7 - 3) * 0.02)
                 for i in range(49)]
        overflows = bb.bl.load_overflows(state)
        grid = bb.index_overflows(overflows)
        want = bb.sr.assess_spot("x", 59.9, -1.2, overflows, None, 3.0, NOW)["nearby"]
        got = bb.sr.assess_spot("x", 59.9, -1.2, bb.near(grid, 59.9, -1.2), None, 3.0, NOW)["nearby"]
        self.assertEqual({o["id"] for o in got}, {o["id"] for o in want})
        self.assertGreater(len(want), 5)

    def test_rain_shared_per_cell_batched_and_cached(self):
        sites = bb.load_sites([site("A"), site("B", lat=50.781, lon=-0.701),
                               *[site(f"S{i}", lat=50 + i * 0.2, lon=-1) for i in range(60)]])
        cells = {s["cell"] for s in sites}
        cache, calls = {}, []
        ok, bad = bb.refresh(cells, cache, NOW, fetch=fake_api(calls=calls), pause=0)
        self.assertEqual((ok, bad), (len(cells), 0))
        self.assertEqual(len(cells), 61)                    # A and B share a cell
        self.assertEqual(calls, [50, 11])
        calls.clear()
        later = NOW + dt.timedelta(hours=1)
        bb.refresh(cells, cache, later, fetch=fake_api(calls=calls), pause=0)
        self.assertEqual(calls, [])                         # cached: no calls within REFRESH_H
        bb.refresh(cells, cache, NOW + dt.timedelta(hours=3), fetch=fake_api(calls=calls), pause=0)
        self.assertEqual(sum(calls), 61)

    def test_failed_fetch_keeps_cache_then_expires(self):
        sites = bb.load_sites([site("A")])
        cache = {}
        bb.refresh({sites[0]["cell"]}, cache, NOW, fetch=fake_api(), pause=0)
        t = NOW + dt.timedelta(hours=4)
        ok, bad = bb.refresh({sites[0]["cell"]}, cache, t, fetch=fake_api(fail="HTTP Error 429"), pause=0,
                             log=lambda *_: None)
        self.assertEqual((ok, bad), (0, 1))
        self.assertIsNotNone(bb.cell_rain(cache[sites[0]["cell"]], t))    # 4 h old: still used
        t = NOW + dt.timedelta(hours=7)
        bb.refresh({sites[0]["cell"]}, cache, t, fetch=fake_api(fail="timed out"), pause=0, log=lambda *_: None)
        self.assertEqual(cache, {})                                       # over MAX_AGE_H: dropped

    def test_timeout_retried_once_rate_limit_not(self):
        cell = bb.load_sites([site("A")])[0]["cell"]
        for err, want in (("timed out", 2), ("HTTP Error 429: Too Many Requests", 1)):
            calls = []
            bb.refresh({cell}, {}, NOW, fetch=fake_api(calls=calls, fail=err), pause=0, log=lambda *_: None)
            self.assertEqual(len(calls), want)

    def test_write_one_site_per_line(self):
        d = self.doc([site("A"), site("B", "Scotland", 56, -3)], [])
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "bathing.json"
            bb.write(d, p)
            text = p.read_text()
            self.assertEqual(json.loads(text)["sites"][1]["nation"], "Scotland")
            self.assertEqual(text.count("\n"), 4)

    def test_real_site_list_loads(self):
        sites = bb.load_sites(bb.bl.read_csv(bb.SITES_CSV))
        self.assertGreater(len(sites), 600)
        self.assertLess(len({s["cell"] for s in sites}), 400)   # rain budget: ~2,500 calls a day


if __name__ == "__main__":
    unittest.main()
