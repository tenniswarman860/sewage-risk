"""Upstream overflows (spots/upstream.csv) in the risk levels. Mocked data, no network.
Run: python3 -m unittest discover tests"""
import datetime as dt
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "site")]
import sewage_risk as sr  # noqa: E402
import build_latest as bl  # noqa: E402
import build_bathing as bb  # noqa: E402
from test_latest import NOW, SPOTS, state_row, runs, fake_api  # noqa: E402

FAR = dict(lat=50.85, lon=-0.70)          # ~7.8 km north of the spot: outside the 3 km circle


class Upstream(unittest.TestCase):
    def doc(self, state, links, rain=0.0):
        rains = bl.fetch_rain_all(SPOTS, NOW, fetch=fake_api(rain))
        return bl.build(NOW, state, runs(), rains, SPOTS, links=links)

    def test_load_upstream_keeps_river_rows_only(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "upstream.csv"
            p.write_text("spot_id,overflow_id,how,river_km,km,river\n"
                         "s1,A,river,4.2,3.1,River Arun\ns1,B,near,,2.0,\ns1,C,river,,1,\ns2,D,river,12,8,\n")
            self.assertEqual(sr.load_upstream(p), {"s1": {"A": (4.2, "River Arun")}, "s2": {"D": (12.0, "")}})
            self.assertIsNone(sr.load_upstream(Path(d) / "missing.csv"))

    def test_far_overflow_ignored_without_link(self):
        s = self.doc([state_row("U", 1, **FAR)], links={"Beach": {}})["spots"][0]
        self.assertEqual((s["level"], s["nearby"]), ("LOW", []))
        self.assertIn("No monitored overflows within 3.0 km or upstream", s["reasons"][-1])

    def test_upstream_spill_counts_weighted_by_river_distance(self):
        s = self.doc([state_row("U", 1, **FAR)], links={"Beach": {"U": (6.5, "River Arun")}})["spots"][0]
        self.assertEqual(s["level"], "HIGH")
        self.assertIn("6.5 km upstream on River Arun", s["reasons"][0])
        self.assertEqual({k: s["nearby"][0][k] for k in ("up", "riverKm", "river")},
                         {"up": True, "riverKm": 6.5, "river": "River Arun"})
        s = self.doc([state_row("U", 1, **FAR)], links={"Beach": {"U": (15.0, "")}})["spots"][0]
        self.assertEqual(s["level"], "ELEVATED")                     # far up the river: diluted, hours away
        self.assertIn("unnamed watercourse", s["reasons"][0])

    def test_upstream_recent_spill_and_offline(self):
        ended = "2026-12-24T00:00:00+00:00"                         # 12 h ago
        s = self.doc([state_row("U", 0, ended=ended, **FAR)], links={"Beach": {"U": (5.0, "R")}})["spots"][0]
        self.assertEqual(s["level"], "ELEVATED")
        s = self.doc([state_row("U", 0, ended=ended, **FAR)], links={"Beach": {"U": (18.0, "R")}})["spots"][0]
        self.assertEqual(s["level"], "WATCH")
        s = self.doc([state_row("U", -1, **FAR)], links={"Beach": {"U": (18.0, "R")}})["spots"][0]
        self.assertEqual(s["level"], "UNKNOWN")                     # offline upstream: never green

    def test_link_inside_circle_is_not_marked_upstream(self):
        s = self.doc([state_row("A", 1)], links={"Beach": {"A": (19.0, "R")}})["spots"][0]
        self.assertEqual(s["level"], "HIGH")                        # within 3 km: high whatever the river says
        self.assertNotIn("up", s["nearby"][0])
        self.assertEqual(s["nearby"][0]["river"], "R")

    def test_without_mapping_unchanged_and_flagged(self):
        d = self.doc([state_row("U", 1, **FAR)], links=None)
        self.assertEqual(d["spots"][0]["level"], "LOW")
        self.assertIsNone(d["upstream_rule"])
        d = self.doc([state_row("U", 1, **FAR)], links={"Beach": {"U": (6.5, "R")}})
        self.assertIn("20 km", d["upstream_rule"])
        self.assertIn("U", [o["id"] for o in d["overflows"]])      # linked overflow drawn on the map

    def test_real_mapping_links_will_spots(self):
        links = bl.spot_links(sr.SPOTS)
        self.assertEqual(set(links), set(sr.SPOTS))
        self.assertIn("SWS00023", links["Littlehampton"])          # River Arun at Arundel

    def test_bathing_sites_pick_up_far_upstream_overflows(self):
        sites = bb.load_sites([{"id": "S1", "name": "Beach", "nation": "England", "lat": "50.78",
                                "lon": "-0.70", "type": "coastal"}])
        cache = {}
        bb.refresh({s["cell"] for s in sites}, cache, NOW, fetch=fake_api(0.0, 1), pause=0)
        state = [state_row("U", 1, lat=50.95, lon=-0.70)]          # ~19 km away: outside the grid neighbourhood
        d = bb.build(NOW, sites, state, runs(), cache, upstream={"S1": {"U": (8.0, "River Arun")}})
        s = d["sites"][0]
        self.assertEqual((s["level"], s["spilling"], s["upstream"], s["overflows"]), ("HIGH", ["U"], 1, 1))
        s = bb.build(NOW, sites, state, runs(), cache)["sites"][0]
        self.assertEqual((s["level"], s["overflows"]), ("LOW", 0))
        self.assertNotIn("upstream", s)


if __name__ == "__main__":
    unittest.main()
