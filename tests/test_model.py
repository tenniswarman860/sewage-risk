"""Tests for analysis/model.py on synthetic data. Run: python3 -m unittest discover tests"""
import datetime as dt
import sys
import unittest
from pathlib import Path

try:
    import numpy as np
except ImportError:      # the logger needs only the standard library; skip if absent
    np = None

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "analysis"))

UTC = dt.timezone.utc
T0 = dt.datetime(2026, 12, 15, tzinfo=UTC)
H = dt.timedelta(hours=1)


@unittest.skipIf(np is None, "numpy not installed")
class Model(unittest.TestCase):
    def setUp(self):
        import model
        self.m = model
        n = 24 * 10
        # obs = 1 mm every hour; d1 = 2, d2 = 3, d3 = 4: lets us see which was used
        self.rains = {"obs": {"c": np.ones(n)}, "d1": {"c": np.full(n, 2.0)},
                      "d2": {"c": np.full(n, 3.0)}, "d3": {"c": np.full(n, 4.0)}}
        self.first = dt.datetime(2026, 12, 17, 0, 30, tzinfo=UTC)
        self.last = dt.datetime(2026, 12, 18, 0, 30, tzinfo=UTC)
        spill = (dt.datetime(2026, 12, 17, 13, tzinfo=UTC), dt.datetime(2026, 12, 17, 14, tzinfo=UTC))
        self.ofl = {("Co", "A"): {"cell": "c", "spills": [spill], "offline": []}}

    def rows(self, lead):
        return self.m.build_rows(self.ofl, self.rains, T0, self.first, self.last, lead)

    def test_blocks_labels_and_persistence(self):
        r = {x["block"].hour: x for x in self.rows(0)}
        self.assertEqual(sorted(r), [6, 12, 18])          # 00:00 block starts before logging
        self.assertEqual((r[6]["y"], r[12]["y"], r[18]["y"]), (0, 1, 0))
        self.assertEqual((r[12]["persist"], r[18]["persist"]), (0, 1))   # stopped 4 h before 18:00
        self.assertEqual(r[6]["before"], 24.0)
        self.assertEqual(r[6]["ahead"], 6 * 2.0)            # same-day forecast: d1

    def test_lead_uses_only_forecasts_made_before_issue(self):
        self.first = dt.datetime(2026, 12, 16, 0, 30, tzinfo=UTC)
        r = self.rows(24)[0]
        # issue 24 h before block: 24 h of d1 then 6 h of d2
        self.assertEqual(r["ahead"], 24 * 2.0 + 6 * 3.0)
        self.assertEqual(r["actual"], 30.0)

    def test_offline_and_missing_rain_rows_dropped(self):
        self.ofl[("Co", "A")]["offline"] = [(dt.datetime(2026, 12, 17, 7, tzinfo=UTC),
                                            dt.datetime(2026, 12, 17, 8, tzinfo=UTC))]
        self.rains["d1"]["c"][int((dt.datetime(2026, 12, 17, 20, tzinfo=UTC) - T0) / H)] = np.nan
        self.assertEqual([x["block"].hour for x in self.rows(0)], [12])

    def test_scores(self):
        s = self.m.scores([1, 1, 0, 0], [1, 0, 1, 0])
        self.assertEqual((s["hits"], s["misses"], s["false_alarms"], s["csi"]), (1, 1, 1, 0.333))

    def test_logistic_learns_rain_signal(self):
        rng = np.random.default_rng(0)
        rain = rng.exponential(3, 2000)
        y = (rain + rng.normal(0, 1, 2000) > 6).astype(float)
        X = np.column_stack([np.ones(2000), np.log1p(rain)])
        w = self.m.fit_logistic(X, y)
        self.assertGreater(w[1], 1)

    def test_rows_carry_kind_and_groups_split_scores(self):
        self.ofl[("Co", "A")]["water"] = "River Tyne Estuary"
        self.ofl[("Co2", "B")] = {"cell": "c", "spills": [], "offline": [], "water": "North Sea"}
        rows = self.rows(0)
        self.assertEqual({r["kind"] for r in rows}, {"estuary", "sea"})
        alerts = {"persistence": np.array([r["persist"] for r in rows], bool)}
        g = self.m.group_scores(rows, alerts)
        self.assertEqual(g[("kind", "estuary")]["persistence"]["spill_blocks"], 1)
        self.assertEqual(g[("kind", "sea")]["persistence"]["spill_blocks"], 0)
        self.assertEqual(g[("company", "Co")]["persistence"]["rows"], 3)
        self.assertEqual(g[("nation", "England")]["persistence"]["rows"], 6)

    def test_clean_from_skips_early_calls(self):
        self.ofl[("Scottish Water", "S")] = {"cell": "c", "spills": [], "offline": []}
        old = dict(self.m.CLEAN_FROM)
        try:
            self.m.CLEAN_FROM["Scottish Water"] = dt.datetime(2026, 12, 16, 12, tzinfo=UTC)
            rows = [r for r in self.rows(0) if r["key"][0] == "Scottish Water"]
            # clean from 16 Dec 12:00 -> calls only from 17 Dec 12:00
            self.assertEqual([r["block"].hour for r in rows], [12, 18])
            self.assertEqual({r["nation"] for r in rows}, {"Scotland"})
        finally:
            self.m.CLEAN_FROM.clear()
            self.m.CLEAN_FROM.update(old)

    def test_split_days_per_nation(self):
        d = lambda day: dt.datetime(2026, 12, day, 6, tzinfo=UTC)
        rows = ([{"nation": "England", "block": d(k)} for k in (17, 18, 19, 20)]
                + [{"nation": "Scotland", "block": d(k)} for k in (19, 20)]
                + [{"nation": "Wales", "block": d(20)}])
        kept, test, info = self.m.split_days(rows)
        self.assertNotIn("Wales", info)                       # one day only: dropped
        self.assertEqual(len(kept), 6)
        self.assertEqual(info["England"]["test_days"], ["2026-12-20"])
        self.assertEqual(info["Scotland"]["test_days"], ["2026-12-20"])
        self.assertFalse(self.m.is_test({"nation": "Scotland", "block": d(19)}, test))
        self.assertTrue(self.m.is_test({"nation": "England", "block": d(20)}, test))
        self.assertFalse(self.m.is_test({"nation": "England", "block": d(19)}, test))


    def test_own_thresholds(self):
        k = ("Co", "A")
        rows = [{"key": k, "before": b, "ahead": a, "y": y}
                for b, a, y in ((0, 1, 0), (2, 2, 0), (5, 5, 1), (6, 8, 1), (3, 4, 0), (9, 9, 1), (4, 1, 0))]
        rows += [{"key": ("Co", "rare"), "before": 9, "ahead": 9, "y": 1},
                 {"key": ("Co", "rare"), "before": 0, "ahead": 0, "y": 0}]
        th = self.m.own_thresholds(rows)
        self.assertEqual(th[k], 10)                 # lowest wet total; every dry total is below it
        self.assertNotIn(("Co", "rare"), th)         # one training spill: falls back to the rain model
        # two dry blocks above the lowest wet one: a higher threshold scores better
        rows += [{"key": k, "before": 10, "ahead": 1, "y": 0}, {"key": k, "before": 10, "ahead": 2, "y": 0}]
        self.assertEqual(self.m.own_thresholds(rows)[k], 14)

    def test_daily_trains_only_on_earlier_days(self):
        seen = []
        real = self.m.fit_methods

        def spy(train, test):
            seen.append((max(r["block"] for r in train).date(), {r["block"].date() for r in test}))
            return real(train, test)
        rows = []
        for day in range(17, 23):
            for h, y in ((0, 0), (6, 1), (12, 0), (18, 1)):
                for key in (("Co", "A"), ("Co", "B")):
                    b = dt.datetime(2026, 12, day, h, tzinfo=UTC)
                    rows.append({"key": key, "block": b, "nation": "England", "kind": "river", "y": y,
                                 "persist": 0, "before": 5.0 * y, "ahead": 5.0 * y + 1,
                                 "actual": 5.0 * y, "block_rain": 4.0 * y})
        self.m.fit_methods = spy
        try:
            daily = self.m.evaluate_daily(rows, min_train_days=3)
        finally:
            self.m.fit_methods = real
        self.assertEqual([str(d) for d, *_ in daily], ["2026-12-20", "2026-12-21", "2026-12-22"])
        for last_train, test_days in seen:
            self.assertTrue(all(last_train < d for d in test_days))
        self.assertEqual(daily[0][2], 8.0)            # 2 wet blocks x 4 mm, averaged over overflows
        p = self.m.pooled(daily, "own threshold")
        self.assertEqual((p["spill_blocks"], p["hits"], p["false_alarms"]), (12, 12, 0))
        self.assertEqual(self.m.pooled(daily, "persistence")["hits"], 0)


@unittest.skipIf(np is None, "numpy not installed")
class SpotLevel(unittest.TestCase):
    """Scores per bathing water: any linked overflow spilling / alerted."""

    def test_links_from_mapping(self):
        import csv
        import tempfile
        import model
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "upstream.csv"
            with p.open("w", newline="") as fh:
                w = csv.writer(fh)
                w.writerow(["spot_id", "overflow_id", "how", "river_km", "km", "river"])
                w.writerow(["B1", "O1", "near", "", "2.5", ""])
                w.writerow(["B1", "O2", "river", "1.2", "1.0", "Arun"])      # upstream but inside 3 km
                w.writerow(["B1", "O3", "river", "12.0", "8.0", "Arun"])     # upstream only
                w.writerow(["B2", "O1", "near", "", "2.9", ""])
            links = model.load_spot_links(p)
            self.assertEqual(links["O1"], {"3 km": {"B1", "B2"}, "3 km + upstream": {"B1", "B2"}})
            self.assertEqual(links["O2"]["3 km"], {"B1"})
            self.assertEqual(links["O3"], {"3 km": set(), "3 km + upstream": {"B1"}})
            self.assertEqual(model.load_spot_links(Path(d) / "missing.csv"), {})

    def test_any_overflow_counts_once_per_spot_block(self):
        import model
        b1, b2 = T0, T0 + 6 * H
        links = {"O1": {"3 km": {"S"}, "3 km + upstream": {"S"}},
                 "O2": {"3 km": set(), "3 km + upstream": {"S"}}}
        test = [{"key": ("Co", "O1"), "block": b1, "y": 0}, {"key": ("Co", "O2"), "block": b1, "y": 1},
                {"key": ("Co", "O1"), "block": b2, "y": 1}, {"key": ("Co", "O2"), "block": b2, "y": 1},
                {"key": ("Co", "X9"), "block": b2, "y": 1}]                      # not linked to any spot
        alerts = {"rain model": np.array([1, 0, 1, 1, 0], bool), "persistence": np.array([0, 0, 0, 1, 1], bool)}
        out = model.spot_scores(test, alerts, links)
        near, up = out["3 km"], out["3 km + upstream"]
        # 3 km: block 1 no spill but alerted (false alarm), block 2 spill + alert (hit)
        self.assertEqual((near["rain model"]["rows"], near["rain model"]["hits"], near["rain model"]["false_alarms"]), (2, 1, 1))
        self.assertEqual((near["persistence"]["hits"], near["persistence"]["misses"]), (0, 1))
        # with upstream: O2's spill makes block 1 a spill too; persistence catches block 2 via O2
        self.assertEqual((up["rain model"]["spill_blocks"], up["rain model"]["hits"], up["rain model"]["false_alarms"]), (2, 2, 0))
        self.assertEqual((up["persistence"]["hits"], up["persistence"]["misses"], up["persistence"]["spots"]), (1, 1, 1))

    def test_pooled_spots(self):
        import model
        day = {"3 km": {"m": {"spots": 3, "rows": 4, "spill_blocks": 2, "alerts": 2, "hits": 1, "misses": 1,
                              "false_alarms": 1}}}
        p = model.pooled_spots([(None, day), (None, day)], "3 km", "m")
        self.assertEqual((p["rows"], p["hits"], p["csi"], p["spots"]), (8, 2, 0.333, 3))


class WaterKind(unittest.TestCase):
    def test_kinds(self):
        if np is None:
            self.skipTest("numpy not installed")
        import model
        cases = {"North Sea": "sea", "English Channel(C)": "sea", "Atlantic Ocean(T)": "sea",
                 "Solent": "sea", "Morecambe Bay": "sea", "River Tyne Estuary": "estuary",
                 "River Exe (Estuarine)": "estuary", "Stonehouse Creek Via Sws (Est)": "estuary",
                 "Tidal River Orwell": "estuary", "Portsmouth Harbour": "estuary",
                 "Tributary Of Saltmill Creek(S)": "river", "River Ise": "river",
                 "Hockley Brook": "river", "Bridgewater Canal": "lake or canal",
                 "Lake Windermere": "lake or canal", "": "unknown", None: "unknown",
                 "Drainage Channel": "river", "Bayswater Brook": "river"}
        for name, kind in cases.items():
            self.assertEqual(model.water_kind(name), kind, name)


if __name__ == "__main__":
    unittest.main()
