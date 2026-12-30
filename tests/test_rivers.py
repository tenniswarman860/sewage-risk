"""Tests for spots/rivers.py (upstream mapping) on a tiny made-up river network."""
import math
import sqlite3
import struct
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "spots"))
import rivers  # noqa: E402


def gp_line(pts, z=False):
    """GeoPackage blob: header (little-endian, no envelope, srs 27700) + WKB LineString."""
    head = b"GP" + bytes([0, 0x01]) + struct.pack("<i", 27700)
    t = 1002 if z else 2
    body = struct.pack("<BII", 1, t, len(pts))
    for p in pts:
        body += struct.pack("<ddd", p[0], p[1], 0.0) if z else struct.pack("<dd", *p)
    return head + body


# River Alpha:  n0 (0,40000) -L0-> n1 (0,10000) -L1-> n2 (0,5000) -L2-> n3 (0,0) = sea
# tributary:    n4 (3000,5000) -L3-> n2
# River Beta:   n5 (8000,6000) -L4-> n6 (8000,1000) = sea, 8 km east
LINKS = [
    ("L0", "n0", "n1", [(0, 40000), (0, 10000)], "River Alpha"),
    ("L1", "n1", "n2", [(0, 10000), (0, 5000)], "River Alpha"),
    ("L2", "n2", "n3", [(0, 5000), (0, 2500), (0, 0)], "River Alpha"),
    ("L3", "n4", "n2", [(3000, 5000), (0, 5000)], "Gamma Brook"),
    ("L4", "n5", "n6", [(8000, 6000), (8000, 1000)], "River Beta"),
]


def make_gpkg(path, z=False):
    db = sqlite3.connect(str(path))
    db.execute("CREATE TABLE gpkg_contents (table_name TEXT)")
    db.execute("CREATE TABLE gpkg_geometry_columns (table_name TEXT, column_name TEXT)")
    db.execute("INSERT INTO gpkg_contents VALUES ('watercourse_link'), ('hydro_node')")
    db.execute("INSERT INTO gpkg_geometry_columns VALUES ('watercourse_link', 'geometry')")
    db.execute("CREATE TABLE watercourse_link (fid INTEGER, geometry BLOB, id TEXT, length REAL,"
               " start_node TEXT, end_node TEXT, form TEXT, watercourse_name TEXT)")
    db.execute("CREATE TABLE hydro_node (fid INTEGER, geometry BLOB, id TEXT)")
    for k, (lid, a, b, pts, name) in enumerate(LINKS):
        ln = sum(math.dist(pts[i], pts[i + 1]) for i in range(len(pts) - 1))
        db.execute("INSERT INTO watercourse_link VALUES (?,?,?,?,?,?,?,?)",
                   (k, gp_line(pts, z), lid, ln, a, b, "inlandRiver", name))
    db.commit()
    db.close()


def ov(oid, x, y, water=""):
    return {"id": oid, "company": "Test Water", "water": water, "x": x, "y": y}


OVERFLOWS = [
    ov("o1", 100, 7000),                       # on L1, 3 km below n1
    ov("o2", 8050, 4000),                      # River Beta: another river
    ov("o3", 1000, -1000),                     # at sea: near only
    ov("o4", 50, 30000),                       # on L0, ~25 km upstream: too far
    ov("o5", 0, 9500),                         # on L1 near its top
    ov("o6", 0, 12000),                        # on L0 just above n1
    ov("o7", 450, 2500, "River Alpha"),        # 450 m off, but the name matches
    ov("o8", 450, 2400, "Some Other Stream"),  # 450 m off, no name match
    ov("o9", 1500, 5100),                      # on the tributary
]


class RiversTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        p = Path(cls.tmp.name) / "t.gpkg"
        make_gpkg(p)
        cls.links = rivers.load_network(p)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def mapping(self, spot):
        rows, snapped = rivers.build(self.links, [spot], OVERFLOWS)
        return {r["overflow_id"]: r for r in rows}, snapped

    def test_bng_matches_os_worked_example(self):
        e, n = rivers.latlon_to_tm(math.radians(52 + 39 / 60 + 27.2531 / 3600),
                                   math.radians(1 + 43 / 60 + 4.5177 / 3600))
        self.assertAlmostEqual(e, 651409.903, places=1)
        self.assertAlmostEqual(n, 313177.270, places=1)
        # Full WGS84 chain (checked against pyproj's Helmert transform)
        e, n = rivers.wgs84_to_bng(50.7766, -0.892)
        self.assertLess(math.dist((e, n), (478218, 98032)), 2)

    def test_reads_links_and_3d_geometry(self):
        self.assertEqual(set(self.links), {"L0", "L1", "L2", "L3", "L4"})
        self.assertEqual(self.links["L2"]["pts"][1], (0, 2500))
        with tempfile.TemporaryDirectory() as d:
            make_gpkg(Path(d) / "z.gpkg", z=True)
            z = rivers.load_network(Path(d) / "z.gpkg")
        self.assertEqual(z["L2"]["pts"], self.links["L2"]["pts"])

    def test_snapping_uses_names_for_a_wider_reach(self):
        _, snapped = self.mapping({"id": "s", "type": "coastal", "x": 500, "y": -500})
        self.assertEqual(snapped["o7"][0], "L2")
        self.assertNotIn("o8", snapped)
        self.assertNotIn("o3", snapped)
        self.assertEqual(snapped["o1"][0], "L1")
        self.assertAlmostEqual(snapped["o1"][1], 3000, delta=1)

    def test_coastal_spot_takes_in_its_river_mouth(self):
        m, _ = self.mapping({"id": "s", "type": "coastal", "x": 500, "y": -500})
        self.assertEqual(m["o1"]["how"], "river")
        # 2 km down L1 + 5 km of L2 + 0.7 km from the mouth to the spot
        self.assertAlmostEqual(m["o1"]["river_km"], 7.71, delta=0.02)
        self.assertEqual(m["o9"]["how"], "river")           # tributary counts
        self.assertEqual(m["o6"]["how"], "river")
        self.assertNotIn("o4", m)                           # beyond 20 km of river
        self.assertNotIn("o2", m)                           # another river, 8 km away
        self.assertEqual(m["o3"]["how"], "near")            # sea outfall: plain radius
        self.assertEqual(m["o8"]["how"], "near")

    def test_inland_spot_only_counts_water_above_it(self):
        m, _ = self.mapping({"id": "s", "type": "inland", "x": 20, "y": 8000})
        self.assertEqual(m["o5"]["how"], "river")
        self.assertAlmostEqual(m["o5"]["river_km"], 1.5, delta=0.05)
        self.assertAlmostEqual(m["o6"]["river_km"], 4.0, delta=0.05)
        self.assertNotIn("o9", m)                           # joins below the spot
        self.assertNotIn("o7", m)
        self.assertEqual(m["o1"]["how"], "near")            # downstream: only the radius

    def test_far_river_mouth_is_ignored(self):
        m, _ = self.mapping({"id": "s", "type": "coastal", "x": 8000, "y": 500})
        self.assertEqual(m["o2"]["how"], "river")
        self.assertNotIn("o1", m)

    def test_outputs(self):
        spot = {"id": "custom-1", "name": "Test Beach", "nation": "England",
                "type": "coastal", "x": 500, "y": -500}
        rows, snapped = rivers.build(self.links, [spot], OVERFLOWS)
        with tempfile.TemporaryDirectory() as d:
            rivers.write_csv(rows, Path(d) / "u.csv")
            text = (Path(d) / "u.csv").read_text().splitlines()
            self.assertEqual(text[0], ",".join(rivers.FIELDS))
            self.assertTrue(text[1].startswith("custom-1,"))
            rivers.summary(rows, [spot], OVERFLOWS, snapped, Path(d) / "U.md")
            md = (Path(d) / "U.md").read_text()
        self.assertIn("| Test Beach |", md)
        self.assertIn("River Alpha", md)


if __name__ == "__main__":
    unittest.main()
