"""Tests for analysis/rain.py with a mocked Open-Meteo. Run: python3 -m unittest discover tests"""
import csv
import io
import datetime as dt
import sys
import tempfile
import unittest
import urllib.error
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "analysis"))
import rain  # noqa: E402

NOW = dt.datetime(2026, 12, 21, 19, 0, tzinfo=dt.timezone.utc)


def fake_api(rain_at=None, drop_var=None, fail_lats=()):
    """Mock fetch: hourly series for past_days + 1 day; 1.25 mm at the hours in
    rain_at (a set of 'YYYY-MM-DDTHH:00'), else 0. Records calls."""
    calls = []

    def fetch(url, params):
        calls.append(params)
        lats = params["latitude"].split(",")
        if any(l in fail_lats for l in lats):
            raise urllib.error.HTTPError(url, 400, "bad", {}, None)
        start = NOW.date() - dt.timedelta(days=params["past_days"])
        n = 24 * (params["past_days"] + params["forecast_days"])
        times = [(dt.datetime.combine(start, dt.time(0)) + dt.timedelta(hours=h))
                 .strftime("%Y-%m-%dT%H:%M") for h in range(n)]
        items = []
        for _ in lats:
            hourly = {"time": times}
            for name in params["hourly"].split(","):
                if name == drop_var:
                    continue
                hourly[name] = [1.25 if rain_at and t in rain_at else 0.0 for t in times]
            items.append({"hourly": hourly})
        return items if len(items) > 1 else items[0]

    fetch.calls = calls
    return fetch


def write_state(path, points):
    with path.open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=["company", "id", "lat", "lon"])
        w.writeheader()
        for i, (lat, lon) in enumerate(points):
            w.writerow({"company": "Co", "id": f"X{i}", "lat": lat, "lon": lon})


class Cells(unittest.TestCase):
    def test_nearby_overflows_share_a_cell(self):
        self.assertEqual(rain.cell_of(50.81, -0.80), rain.cell_of(50.79, -0.76))
        self.assertNotEqual(rain.cell_of(50.81, -0.80), rain.cell_of(50.95, -0.80))

    def test_build_cells_counts_skips_bad_and_keeps_old(self):
        rows = [{"lat": "50.81", "lon": "-0.80"}, {"lat": "50.80", "lon": "-0.79"},
                {"lat": "", "lon": "1"}, {"lat": "0", "lon": "0"}]
        cells = rain.build_cells(rows, [{"cell": "999_1"}])
        self.assertEqual({c["cell"]: c["overflows"] for c in cells},
                         {rain.cell_of(50.81, -0.8): 2, "999_1": 0})


class Run(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.state = self.dir / "state.csv"
        write_state(self.state, [(50.81, -0.80), (50.80, -0.79), (53.5, -2.2)])
        self.out = self.dir / "rain_history"

    def tearDown(self):
        self.tmp.cleanup()

    def go(self, fetch, **kw):
        return rain.run(now=NOW, fetch=fetch, sleep=lambda s: None, out=self.out,
                        state=self.state, **kw)

    def test_writes_complete_days_and_skips_dry_rows(self):
        fetch = fake_api(rain_at={"2026-12-20T05:00", "2026-12-20T06:00"})
        self.assertEqual(self.go(fetch, days=3), 0)
        files = sorted(p.name for p in self.out.glob("2026-*.csv"))
        self.assertEqual(files, ["2026-12-18.csv", "2026-12-19.csv", "2026-12-20.csv"])
        self.assertEqual(rain.read_csv(self.out / "2026-12-18.csv"), [])   # dry day
        rows = rain.read_csv(self.out / "2026-12-20.csv")
        self.assertEqual(len(rows), 2 * 4)            # 2 cells x 4 variables, all wet
        self.assertEqual((rows[0]["h05"], rows[0]["h06"], rows[0]["h07"]), ("12", "12", "0"))
        self.assertEqual(fetch.calls[0]["past_days"], 3)
        self.assertEqual(len(rain.read_csv(self.out / "fetch_log.csv")), 1)

    def test_load_gives_zero_for_dry_and_values_for_wet(self):
        self.go(fake_api(rain_at={"2026-12-20T05:00"}), days=2)
        s = rain.load(out=self.out)
        c = rain.cell_of(50.81, -0.80)
        self.assertEqual(s[c][dt.datetime(2026, 12, 20, 5, tzinfo=dt.timezone.utc)], 1.2)
        self.assertEqual(s[c][dt.datetime(2026, 12, 19, 5, tzinfo=dt.timezone.utc)], 0.0)
        self.assertEqual(len(s[c]), 48)

    def test_existing_days_are_not_refetched_unless_forced(self):
        self.go(fake_api(), days=2)
        fetch = fake_api()
        self.assertEqual(self.go(fetch, days=3), 0)
        self.assertEqual(fetch.calls[0]["past_days"], 3)       # only 18 Dec was missing
        fetch2 = fake_api()
        self.go(fetch2, days=3)
        self.assertEqual(fetch2.calls, [])
        self.go(fetch2, days=1, force=True)
        self.assertEqual(fetch2.calls[0]["past_days"], 1)

    def test_failed_batch_is_written_as_unknown_not_dry(self):
        old = rain.BATCH
        rain.BATCH = 1
        try:
            lat = str(rain.cell_centre(rain.cell_of(53.5, -2.2))[0])
            self.assertEqual(self.go(fake_api(fail_lats={lat}), days=1), 0)
        finally:
            rain.BATCH = old
        rows = rain.read_csv(self.out / "2026-12-20.csv")
        self.assertEqual(len(rows), 4)
        self.assertTrue(all(r["h00"] == "" for r in rows))
        s = rain.load(out=self.out)
        self.assertIsNone(s[rain.cell_of(53.5, -2.2)][dt.datetime(2026, 12, 20, tzinfo=dt.timezone.utc)])
        log = rain.read_csv(self.out / "fetch_log.csv")[0]
        self.assertEqual((log["cells_ok"], log["cells_failed"]), ("1", "1"))

    def test_missing_variable_is_unknown(self):
        self.go(fake_api(drop_var="precipitation_previous_day3"), days=1)
        rows = rain.read_csv(self.out / "2026-12-20.csv")
        self.assertEqual(sorted({r["var"] for r in rows}), ["d3"])

    def test_all_failed_writes_nothing(self):
        def boom(url, params):
            raise urllib.error.HTTPError(url, 400, "bad", {}, None)
        self.assertEqual(self.go(boom, days=1), 1)
        self.assertFalse(self.out.exists())

    def test_retries_rate_limit_then_succeeds(self):
        good = fake_api()
        n = {"i": 0}

        def flaky(url, params):
            n["i"] += 1
            if n["i"] == 1:
                raise urllib.error.HTTPError(url, 429, "slow down", {}, None)
            return good(url, params)
        self.assertEqual(self.go(flaky, days=1), 0)
        log = rain.read_csv(self.out / "fetch_log.csv")[0]
        self.assertEqual(log["cells_failed"], "0")

    def daily_limit(self, url, params):
        fp = io.BytesIO(b'{"reason":"Daily API request limit exceeded","error":true}')
        raise urllib.error.HTTPError(url, 429, "limit", {}, fp)

    def test_failed_cells_are_retried_and_merged(self):
        old = rain.BATCH
        rain.BATCH = 1
        try:
            lat = str(rain.cell_centre(rain.cell_of(53.5, -2.2))[0])
            self.go(fake_api(rain_at={"2026-12-20T05:00"}, fail_lats={lat}), days=1)
            fetch = fake_api(rain_at={"2026-12-20T05:00"})
            self.assertEqual(self.go(fetch, days=1), 0)
        finally:
            rain.BATCH = old
        self.assertEqual([c["latitude"] for c in fetch.calls], [lat])   # only the failed cell
        rows = rain.read_csv(self.out / "2026-12-20.csv")
        self.assertEqual(len(rows), 8)
        self.assertTrue(all(r["h05"] == "12" for r in rows))
        self.assertEqual(rain.failed_cells(self.out / "2026-12-20.csv"), set())
        fetch2 = fake_api()
        self.go(fetch2, days=1)
        self.assertEqual(fetch2.calls, [])                              # now complete

    def test_single_missing_variable_is_not_retried(self):
        self.go(fake_api(drop_var="precipitation_previous_day3"), days=1)
        fetch = fake_api()
        self.go(fetch, days=1)
        self.assertEqual(fetch.calls, [])

    def test_daily_limit_with_recent_history_is_a_soft_skip(self):
        self.go(fake_api(), days=3)                    # 18-20 Dec saved
        later = NOW + dt.timedelta(days=1)             # 21 Dec missing
        r = rain.run(now=later, fetch=self.daily_limit, sleep=lambda s: None, out=self.out,
                     state=self.state, days=7)
        self.assertEqual(r, 0)
        self.assertFalse((self.out / "2026-12-21.csv").exists())

    def test_daily_limit_when_falling_behind_fails(self):
        self.go(fake_api(), days=3)                    # latest saved: 20 Dec
        later = NOW + dt.timedelta(days=3)             # 21-23 Dec missing
        r = rain.run(now=later, fetch=self.daily_limit, sleep=lambda s: None, out=self.out,
                     state=self.state, days=7)
        self.assertEqual(r, 1)

    def test_default_looks_back_a_week_and_fills_gaps(self):
        self.go(fake_api(), days=1)                    # 20 Dec only
        fetch = fake_api()
        self.go(fetch)
        self.assertEqual(fetch.calls[0]["past_days"], 7)
        files = sorted(p.stem for p in self.out.glob("2026-*.csv"))
        self.assertEqual(files[0], "2026-12-14")
        self.assertEqual(len(files), 7)

    def test_hourly_limit_stops_at_once_and_network_failures_stop_after_three(self):
        old = rain.BATCH
        rain.BATCH = 1
        try:
            n = {"i": 0}

            def hourly(url, params):
                n["i"] += 1
                fp = io.BytesIO(b'{"reason":"Hourly API request limit exceeded"}')
                raise urllib.error.HTTPError(url, 429, "limit", {}, fp)
            self.go(hourly, days=1)
            self.assertEqual(n["i"], 1)
            m = {"i": 0}

            def down(url, params):
                m["i"] += 1
                raise urllib.error.URLError("unreachable")
            write_state(self.state, [(50 + i * 0.3, -1.0) for i in range(6)])
            self.go(down, days=1)
            self.assertEqual(m["i"], 3 * 4)            # 3 batches x 4 attempts, then stop
        finally:
            rain.BATCH = old

    def test_bad_request_fails_even_with_recent_history(self):
        self.go(fake_api(), days=3)
        def bad(url, params):
            raise urllib.error.HTTPError(url, 400, "bad", {}, None)
        r = rain.run(now=NOW + dt.timedelta(days=1), fetch=bad, sleep=lambda s: None,
                     out=self.out, state=self.state, days=7)
        self.assertEqual(r, 1)


if __name__ == "__main__":
    unittest.main()
