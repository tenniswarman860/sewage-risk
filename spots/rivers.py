#!/usr/bin/env python3
"""
Upstream and harbour mapping (roadmap item 6): work out which storm overflows
can affect each spot by following rivers, instead of a plain 3 km circle.

Uses OS Open Rivers (Ordnance Survey, Open Government Licence; contains OS data
(c) Crown copyright and database right): every river, stream, canal and tidal
channel in Great Britain as a network of links digitised in the direction of
flow, joined at nodes.

    python3 spots/rivers.py --inspect   # download, print the file's layout, write nothing
    python3 spots/rivers.py             # write spots/upstream.csv and spots/UPSTREAM.md

Run as the manual "River mapping" GitHub workflow: build sessions can't reach
api.os.uk. Standard library only. The network changes rarely, so this only
needs re-running when the spot list or the overflow list changes much.
"""

import argparse
import io
import json
import sqlite3
import sys
import time
import urllib.request
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
CACHE = ROOT / "site" / ".cache"
UA = "sewage-risk-forecast/0.1 (github.com/tenniswarman860/sewage-risk)"
DOWNLOADS = "https://api.os.uk/downloads/v1/products/OpenRivers/downloads"


def log(*a):
    print(*a, flush=True)


# --- download -----------------------------------------------------------------

def download_gpkg(cache_dir=CACHE):
    """Fetch the GB GeoPackage (once; cached), return its path."""
    cache_dir.mkdir(parents=True, exist_ok=True)
    out = cache_dir / "oprvrs_gb.gpkg"
    if out.exists() and out.stat().st_size > 1_000_000:
        return out
    req = urllib.request.Request(DOWNLOADS, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=60) as r:
        items = json.load(r)
    pick = [i for i in items if str(i.get("format", "")).lower() == "geopackage"
            and str(i.get("area", "")).upper() == "GB"]
    if not pick:
        raise RuntimeError("No GB GeoPackage in OS downloads list: %s" % items)
    url = pick[0]["url"]
    log("Downloading", url, pick[0].get("size"), "bytes")
    t = time.time()
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=600) as r:
        blob = r.read()
    log("Downloaded %.1f MB in %.0f s" % (len(blob) / 1e6, time.time() - t))
    with zipfile.ZipFile(io.BytesIO(blob)) as z:
        names = [n for n in z.namelist() if n.lower().endswith(".gpkg")]
        if not names:
            raise RuntimeError("No .gpkg in zip: %s" % z.namelist())
        with z.open(names[0]) as src, open(out, "wb") as dst:
            dst.write(src.read())
    return out


def inspect(path):
    db = sqlite3.connect(str(path))
    tables = [r[0] for r in db.execute("SELECT table_name FROM gpkg_contents")]
    log("Tables:", tables)
    for r in db.execute("SELECT * FROM gpkg_geometry_columns"):
        log("Geometry column:", r)
    for r in db.execute("SELECT srs_id, organization, organization_coordsys_id FROM gpkg_spatial_ref_sys"):
        log("SRS:", r)
    for t in tables:
        cols = [r[1] + ":" + r[2] for r in db.execute('PRAGMA table_info("%s")' % t)]
        n = db.execute('SELECT COUNT(*) FROM "%s"' % t).fetchone()[0]
        log("\n== %s (%d rows)\n  columns: %s" % (t, n, cols))
        cur = db.execute('SELECT * FROM "%s" LIMIT 3' % t)
        names = [d[0] for d in cur.description]
        for row in cur:
            d = {}
            for k, v in zip(names, row):
                if isinstance(v, bytes):
                    v = "<%d bytes: %s>" % (len(v), v[:48].hex())
                d[k] = v
            log("  ", d)
        for c in names:
            lc = c.lower()
            if any(w in lc for w in ("category", "form", "flow", "fictitious")):
                vals = db.execute('SELECT "%s", COUNT(*) FROM "%s" GROUP BY 1 ORDER BY 2 DESC LIMIT 12' % (c, t)).fetchall()
                log("  values of %s: %s" % (c, vals))


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--inspect", action="store_true")
    ap.add_argument("--gpkg", help="use this GeoPackage instead of downloading")
    a = ap.parse_args(argv)
    path = Path(a.gpkg) if a.gpkg else download_gpkg()
    if a.inspect:
        inspect(path)
        return 0
    raise SystemExit("mapping not written yet")


if __name__ == "__main__":
    sys.exit(main())
