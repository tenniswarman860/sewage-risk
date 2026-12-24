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
