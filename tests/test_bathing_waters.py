"""Tests for spots/bathing_waters.py (mocked sources, no network)."""
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "spots"))
import bathing_waters as bw  # noqa: E402

# Shapes copied from the real sources (inspect run, 25 Dec 2026), trimmed.
EA_ITEM = {
    "_about": "http://environment.data.gov.uk/id/bathing-water/ukj3400-15300",
    "eubwidNotation": "ukj3400-15300",
    "name": {"_value": "West Wittering", "_lang": "en"},
    "country": {"_about": "http://data.ordnancesurvey.co.uk/id/country/england", "name": {"_value": "England"}},
    "samplingPoint": {"_about": "x", "lat": 50.7766, "long": -0.892},
}
EA_WELSH = dict(EA_ITEM, eubwidNotation="ukl1", name={"_value": "Rhossili"},
                country={"name": {"_value": "Wales"}})
EA_RIVER = dict(EA_ITEM, eubwidNotation="uke1", name={"_value": "River Wharfe at Cromwheel, Ilkley"},
                samplingPoint={"lat": 53.93, "long": -1.82})
NRW = {"features": [{"type": "Feature", "geometry": {"type": "Point", "coordinates": [-3.19, 51.53]},
                     "properties": {"bathing_water_id": 36040, "name": "Llanishen Reservoir"}},
                    {"type": "Feature", "geometry": {"type": "Point", "coordinates": [-4.29, 51.57]},
                     "properties": {"bathing_water_id": 35000, "name": "Rhossili"}}]}
SEPA_POINTS = [
    {"attributes": {"description": "St Andrews (East Sands)", "year": 2025}, "geometry": {"x": -2.0, "y": 56.0}},
    {"attributes": {"description": "St Andrews (East Sands)", "year": 2026}, "geometry": {"x": -2.78, "y": 56.33}},
    {"attributes": {"description": "Loch Lomond (Milarrochy Bay)", "year": 2026}, "geometry": {"x": -4.53, "y": 56.11}},
]
SEPA_POLYS = [
    {"attributes": {"bw_id": "UKS7616056", "description": "St Andrews (East Sands)"},
     "geometry": {"rings": [[[-2.79, 56.33], [-2.77, 56.33], [-2.77, 56.34], [-2.79, 56.34], [-2.79, 56.33]]]}},
    {"attributes": {"bw_id": "UKS9999999", "description": "Polygon Only Sands"},
     "geometry": {"rings": [[[-3.0, 57.0], [-2.98, 57.0], [-2.98, 57.02], [-3.0, 57.02], [-3.0, 57.0]]]}},
]
DAERA = [
    {"attributes": {"Name": "PORTRUSH WHITEROCKS", "PA_CD": "UKGBNIPA3_20023", "END_LIFESP": 4070908800000,
                    "centroidX": -6.61486797, "centroidY": 55.20804888}},
    {"attributes": {"Name": "OLD BEACH", "PA_CD": "UKGBNIPA3_1", "END_LIFESP": 1000,
                    "centroidX": -6.0, "centroidY": 54.5}},
]


class Parsing(unittest.TestCase):
    def test_ea(self):
        rows = bw.parse_ea([EA_ITEM, EA_WELSH, EA_RIVER])
        self.assertEqual([r["id"] for r in rows], ["ukj3400-15300", "uke1"])   # Welsh row left to NRW
        self.assertEqual(rows[0]["name"], "West Wittering")
        self.assertEqual((rows[0]["lat"], rows[0]["lon"]), ("50.77660", "-0.89200"))
        self.assertEqual(rows[0]["type"], "coastal")
        self.assertEqual((rows[1]["type"], rows[1]["type_from"]), ("inland", "name"))

    def test_ea_paging(self):
        pages = {0: [EA_ITEM] * 2, 1: [EA_RIVER]}
        calls = []

        def fetch(url, params):
            calls.append(params["_page"])
            return {"result": {"items": pages.get(params["_page"], [])}}
        self.assertEqual(len(bw.ea_items(fetch, page_size=2)), 3)
        self.assertEqual(calls, [0, 1])

    def test_england_falls_back_to_arcgis(self):
        def fetch(url, params=None):
            if "doc/bathing-water" in url:
                raise RuntimeError("HTTP Error 429")
            # real field names from the EA ArcGIS copy (inspect run, 25 Dec 2026)
            return {"features": [
                {"attributes": {"name": "Bognor Regis East", "eubwid_notation": "ukj2200-14300",
                                "country": "England", "type": None,
                                "sampling_point___lat": 50.78234, "sampling_point___long": -0.6694},
                 "geometry": {"x": 0, "y": 0}},
                {"attributes": {"name": "Somewhere Welsh", "eubwid_notation": "ukl1", "country": "Wales",
                                "sampling_point___lat": 51.6, "sampling_point___long": -4.0}}]}
        rows = bw.fetch_nation("England", fetch)
        self.assertEqual(len(rows), 1)
        self.assertEqual((rows[0]["id"], rows[0]["lat"]), ("ukj2200-14300", "50.78234"))
        self.assertEqual(rows[0]["name"], "Bognor Regis East")
        self.assertIn("ArcGIS", rows[0]["source"])

    def test_nrw(self):
        rows = bw.parse_nrw(NRW)
        self.assertEqual(rows[0]["id"], "36040")
        self.assertEqual(rows[0]["type"], "inland")       # reservoir
        self.assertEqual(rows[1]["type"], "coastal")
        self.assertEqual(rows[1]["nation"], "Wales")

    def test_sepa_latest_year_and_ids(self):
        rows = {r["name"]: r for r in bw.parse_sepa(SEPA_POINTS, SEPA_POLYS)}
        self.assertEqual(rows["St Andrews (East Sands)"]["id"], "UKS7616056")
        self.assertEqual(rows["St Andrews (East Sands)"]["lat"], "56.33000")   # 2026 point, not 2025
        self.assertEqual(rows["Loch Lomond (Milarrochy Bay)"]["type"], "inland")
        self.assertTrue(rows["Loch Lomond (Milarrochy Bay)"]["id"].startswith("SEPA-"))
        self.assertAlmostEqual(float(rows["Polygon Only Sands"]["lat"]), 57.01, places=3)

    def test_daera(self):
        rows = bw.parse_daera(DAERA, now_ms=1.8e12)
        self.assertEqual(len(rows), 1)                    # de-designated one dropped
        self.assertEqual(rows[0]["name"], "Portrush Whiterocks")
        self.assertEqual(rows[0]["id"], "UKGBNIPA3_20023")
        self.assertEqual(rows[0]["nation"], "Northern Ireland")

    def test_bad_coordinates_dropped(self):
        self.assertIsNone(bw.row("x", "Somewhere", "England", 0.0, 0.0))
        self.assertIsNone(bw.row("x", "Somewhere", "England", None, 50.0))

    def test_centroid_polygon(self):
        sq = {"type": "Polygon", "coordinates": [[[0, 0], [2, 0], [2, 2], [0, 2], [0, 0]]]}
        x, y = bw.centroid(sq)
        self.assertAlmostEqual(x, 1)
        self.assertAlmostEqual(y, 1)

    def test_water_type(self):
        self.assertEqual(bw.water_type("Windermere Tarn")[0], "inland")
        self.assertEqual(bw.water_type("Ullswater, Glenridding Beach")[0], "inland")
        self.assertEqual(bw.water_type("Helens Bay, Belfast Lough")[0], "coastal")
        self.assertEqual(bw.water_type("Lake Bay Beach")[0], "coastal")
        for n in ["Porlock Weir", "Broad Haven (Central)", "Marine Lake, Rhyl", "Avon Beach",
                  "River Deben Estuary, Waldringfield", "Peterhead (Lido)"]:
            self.assertEqual(bw.water_type(n)[0], "coastal", n)
        for n in ["Wharfe at Cromwheel, Ilkley", "Hay On Wye", "Frensham Great Pond", "Loch Morlich"]:
            self.assertEqual(bw.water_type(n)[0], "inland", n)
        self.assertEqual(bw.water_type("x", "Inland bathing water"), ("inland", "data"))


class Merging(unittest.TestCase):
    def test_short_or_failed_source_keeps_old_rows(self):
        old = [bw.row(f"w{i}", f"Old Welsh {i}", "Wales", -4.0, 51.6) for i in range(80)]
        eng = [bw.row(f"e{i}", f"Beach {i}", "England", -1.0, 50.8) for i in range(400)]
        new = {"England": eng, "Wales": eng[:3], "Scotland": "failed: timeout", "Northern Ireland": []}
        rows, notes = bw.merge(new, old)
        self.assertEqual(sum(r["nation"] == "England" for r in rows), 400)
        self.assertEqual(sum(r["nation"] == "Wales" for r in rows), 80)
        self.assertTrue(any("Scotland: KEPT 0" in n and "timeout" in n for n in notes))
        self.assertTrue(any("Wales: KEPT 80" in n for n in notes))

    def test_dedupe_and_roundtrip(self):
        r = bw.row("a", "A", "England", -1.0, 50.8)
        rows = bw.dedupe([r, dict(r), bw.row("a", "A", "Wales", -4.0, 51.6)])
        self.assertEqual(len(rows), 2)
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "bw.csv"
            bw.write_csv(rows, p)
            back = bw.read_existing(p)
        self.assertEqual(back[0]["name"], "A")
        self.assertEqual(list(back[0]), bw.FIELDS)


if __name__ == "__main__":
    unittest.main()
