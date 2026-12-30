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



# --- coordinates: WGS84 lat/lon -> British National Grid (EPSG:27700) --------
# Helmert transform WGS84 -> OSGB36 then Transverse Mercator (OS guide,
# "A guide to coordinate systems in Great Britain"). Good to ~5 m, plenty here.

import math

def wgs84_to_bng(lat, lon):
    a1, b1 = 6378137.000, 6356752.3142          # WGS84
    a2, b2 = 6377563.396, 6356256.909           # Airy 1830
    phi, lam = math.radians(lat), math.radians(lon)
    e2 = 1 - (b1 * b1) / (a1 * a1)
    nu = a1 / math.sqrt(1 - e2 * math.sin(phi) ** 2)
    x = nu * math.cos(phi) * math.cos(lam)
    y = nu * math.cos(phi) * math.sin(lam)
    z = (1 - e2) * nu * math.sin(phi)
    tx, ty, tz = -446.448, 125.157, -542.060
    s = 20.4894e-6
    rx, ry, rz = [math.radians(v / 3600) for v in (-0.1502, -0.2470, -0.8421)]
    x2 = tx + (1 + s) * x - rz * y + ry * z
    y2 = ty + rz * x + (1 + s) * y - rx * z
    z2 = tz - ry * x + rx * y + (1 + s) * z
    e2 = 1 - (b2 * b2) / (a2 * a2)
    p = math.hypot(x2, y2)
    phi = math.atan2(z2, p * (1 - e2))
    for _ in range(10):
        nu = a2 / math.sqrt(1 - e2 * math.sin(phi) ** 2)
        phi = math.atan2(z2 + e2 * nu * math.sin(phi), p)
    lam = math.atan2(y2, x2)
    return latlon_to_tm(phi, lam, a2, b2)


def latlon_to_tm(phi, lam, a=6377563.396, b=6356256.909):
    """OSGB36 lat/lon (radians) -> easting, northing (National Grid)."""
    f0, phi0, lam0 = 0.9996012717, math.radians(49), math.radians(-2)
    n0, e0 = -100000.0, 400000.0
    e2 = 1 - (b * b) / (a * a)
    n = (a - b) / (a + b)
    sp, cp = math.sin(phi), math.cos(phi)
    nu = a * f0 / math.sqrt(1 - e2 * sp * sp)
    rho = a * f0 * (1 - e2) / (1 - e2 * sp * sp) ** 1.5
    eta2 = nu / rho - 1
    dp, sp_ = phi - phi0, phi + phi0
    m = b * f0 * ((1 + n + 1.25 * n * n + 1.25 * n ** 3) * dp
                  - (3 * n + 3 * n * n + 21 / 8 * n ** 3) * math.sin(dp) * math.cos(sp_)
                  + (15 / 8 * n * n + 15 / 8 * n ** 3) * math.sin(2 * dp) * math.cos(2 * sp_)
                  - 35 / 24 * n ** 3 * math.sin(3 * dp) * math.cos(3 * sp_))
    t2 = math.tan(phi) ** 2
    i = m + n0
    ii = nu / 2 * sp * cp
    iii = nu / 24 * sp * cp ** 3 * (5 - t2 + 9 * eta2)
    iiia = nu / 720 * sp * cp ** 5 * (61 - 58 * t2 + t2 * t2)
    iv = nu * cp
    v = nu / 6 * cp ** 3 * (nu / rho - t2)
    vi = nu / 120 * cp ** 5 * (5 - 18 * t2 + t2 * t2 + 14 * eta2 - 58 * t2 * eta2)
    dl = lam - lam0
    north = i + ii * dl ** 2 + iii * dl ** 4 + iiia * dl ** 6
    east = e0 + iv * dl + v * dl ** 3 + vi * dl ** 5
    return east, north


# --- reading the GeoPackage -------------------------------------------------

import struct

def gpkg_points(blob):
    """GeoPackage geometry blob -> list of (x, y) (lines flattened, parts joined)."""
    if blob is None or len(blob) < 8 or blob[:2] != b"GP":
        return []
    flags = blob[3]
    env = (flags >> 1) & 7
    off = 8 + {0: 0, 1: 32, 2: 48, 3: 48, 4: 64}.get(env, 0)
    pts = []
    _wkb(memoryview(blob), off, pts)
    return pts


def _wkb(buf, off, pts):
    le = buf[off] == 1
    e = "<" if le else ">"
    t = struct.unpack_from(e + "I", buf, off + 1)[0]
    off += 5
    if t & 0x80000000 or t & 0x40000000:          # EWKB flags
        dims = 2 + bool(t & 0x80000000) + bool(t & 0x40000000)
        if t & 0x20000000:
            off += 4
        base = t & 0xFFFF
    else:
        base, extra = t % 1000, t // 1000
        dims = 2 + (extra in (1, 2)) + 2 * (extra == 3)
    if base == 1:
        x, y = struct.unpack_from(e + "dd", buf, off)
        pts.append((x, y))
        return off + 8 * dims
    if base == 2:
        n = struct.unpack_from(e + "I", buf, off)[0]
        off += 4
        for k in range(n):
            x, y = struct.unpack_from(e + "dd", buf, off + k * 8 * dims)
            pts.append((x, y))
        return off + n * 8 * dims
    if base in (4, 5, 6, 7):
        n = struct.unpack_from(e + "I", buf, off)[0]
        off += 4
        for _ in range(n):
            off = _wkb(buf, off, pts)
        return off
    if base == 3:
        n = struct.unpack_from(e + "I", buf, off)[0]
        off += 4
        for _ in range(n):
            m = struct.unpack_from(e + "I", buf, off)[0]
            off += 4 + m * 8 * dims
        return off
    raise ValueError("unsupported WKB type %d" % t)


def _col(cols, *want, avoid=()):
    for w in want:
        for c in cols:
            lc = c.lower()
            if all(p in lc for p in w.split("+")) and not any(a in lc for a in avoid):
                return c
    return None


def load_network(path):
    """Read watercourse links: {id: dict(a=start node, b=end node, pts, len, name, form)}."""
    db = sqlite3.connect(str(path))
    tables = [r[0] for r in db.execute("SELECT table_name FROM gpkg_contents")]
    lt = next((t for t in tables if "link" in t.lower()), None)
    if lt is None:
        raise RuntimeError("no link table in %s" % tables)
    cols = [r[1] for r in db.execute('PRAGMA table_info("%s")' % lt)]
    geom = db.execute("SELECT column_name FROM gpkg_geometry_columns WHERE table_name=?", (lt,)).fetchone()[0]
    c_id = _col(cols, "identifier", "id", avoid=("node", "fid"))
    c_a = _col(cols, "start+node", "startnode")
    c_b = _col(cols, "end+node", "endnode")
    c_len = _col(cols, "length")
    c_name = _col(cols, "watercourse_name", "name1", "name")
    c_form = _col(cols, "form")
    if not (c_a and c_b):
        raise RuntimeError("no start/end node columns in %s" % cols)
    sel = [c_id or "fid", c_a, c_b, geom, c_len or "NULL", c_name or "NULL", c_form or "NULL"]
    links = {}
    for lid, a, b, g, ln, name, form in db.execute(
            "SELECT %s FROM \"%s\"" % (", ".join('"%s"' % c if c != "NULL" else c for c in sel), lt)):
        pts = gpkg_points(g)
        if len(pts) < 2:
            continue
        if not ln:
            ln = sum(math.dist(pts[k], pts[k + 1]) for k in range(len(pts) - 1))
        links[str(lid)] = {"a": str(a), "b": str(b), "pts": pts, "len": float(ln),
                           "name": name or "", "form": form or ""}
    log("Read %d links from %s (columns: id=%s start=%s end=%s name=%s form=%s)"
        % (len(links), lt, c_id, c_a, c_b, c_name, c_form))
    return links


# --- geometry helpers -------------------------------------------------------

CELL = 1000.0   # spatial index cell (m)


def build_index(links):
    """Grid cell -> list of (link id, segment index)."""
    idx = {}
    for lid, L in links.items():
        p = L["pts"]
        for k in range(len(p) - 1):
            (x1, y1), (x2, y2) = p[k], p[k + 1]
            for cx in range(int(min(x1, x2) // CELL), int(max(x1, x2) // CELL) + 1):
                for cy in range(int(min(y1, y2) // CELL), int(max(y1, y2) // CELL) + 1):
                    idx.setdefault((cx, cy), []).append((lid, k))
    return idx


def seg_dist(px, py, x1, y1, x2, y2):
    """Distance from P to segment, and the fraction t along it."""
    dx, dy = x2 - x1, y2 - y1
    L2 = dx * dx + dy * dy
    t = 0.0 if L2 == 0 else max(0.0, min(1.0, ((px - x1) * dx + (py - y1) * dy) / L2))
    return math.hypot(px - x1 - t * dx, py - y1 - t * dy), t


def nearby_links(idx, links, x, y, r):
    """{link id: (distance m, metres along the link from its start)} within r."""
    out = {}
    n = int(r // CELL) + 1
    cx, cy = int(x // CELL), int(y // CELL)
    seen = set()
    for i in range(cx - n, cx + n + 1):
        for j in range(cy - n, cy + n + 1):
            for lid, k in idx.get((i, j), ()):
                if (lid, k) in seen:
                    continue
                seen.add((lid, k))
                p = links[lid]["pts"]
                d, t = seg_dist(x, y, *p[k], *p[k + 1])
                if d <= r and (lid not in out or d < out[lid][0]):
                    along = sum(math.dist(p[m], p[m + 1]) for m in range(k)) + t * math.dist(p[k], p[k + 1])
                    out[lid] = (d, along)
    return out


# --- the mapping ------------------------------------------------------------

SNAP_M = 250          # an overflow this close to a watercourse discharges into it
SNAP_NAMED_M = 600    # ...or this close if the watercourse's name matches the receiving water
MOUTH_M = 3000        # a coastal spot takes in rivers reaching the sea this close to it
INLAND_M = 300        # an inland spot sits on watercourses this close to it
INLAND_LAKE_M = 1500  # ...and on the nearest one up to this far (lake centrelines)
MAX_RIVER_KM = 20.0   # follow rivers this far upstream (along the channel)
NEAR_KM = 3.0         # the plain radius, still used for outfalls straight to sea / lakes


def _words(s):
    s = (s or "").lower()
    for w in ("river", "afon", "the", "of", "brook", "stream", "burn", "un-named", "unnamed",
              "tributary", "trib", "to", "tidal", "estuary"):
        s = s.replace(w, " ")
    return {w for w in "".join(ch if ch.isalpha() else " " for ch in s).split() if len(w) > 2}


def snap_overflows(overflows, links, idx):
    """overflow id -> (link id, metres along link from its start, distance)."""
    out = {}
    for o in overflows:
        near = nearby_links(idx, links, o["x"], o["y"], SNAP_NAMED_M)
        if not near:
            continue
        ow = _words(o.get("water"))
        best = None
        for lid, (d, along) in near.items():
            named = bool(ow & _words(links[lid]["name"]))
            if d > SNAP_M and not named:
                continue
            key = (d - (300 if named else 0), d)
            if best is None or key < best[0]:
                best = (key, lid, along, d)
        if best:
            out[o["id"]] = (best[1], best[2], best[3])
    return out


def upstream_of(links, entries, max_m):
    """Walk upstream from entry points.

    entries: {link id: metres along that link where the spot's water starts
    (water above this point flows to the spot), extra metres to add}.
    Links are digitised in the direction of flow, so `along` grows downstream.
    Returns {link id: (river metres from the link's END to the spot, limit)};
    an overflow at `along` <= limit on link L is dist + (len - along) away.
    """
    into = {}
    for lid, L in links.items():
        into.setdefault(L["b"], []).append(lid)
    best = {}
    stack = []
    for lid, (along, extra) in entries.items():
        L = links[lid]
        # distance from the link's end to the entry point is negative (entry is
        # partway up the link): only overflows above `along` count.
        d_end = extra - (L["len"] - along)
        if lid not in best or d_end < best[lid][0]:
            best[lid] = (d_end, along)      # only overflows at or above `along` count
            stack.append(lid)
    while stack:
        lid = stack.pop()
        d_end, _ = best[lid]
        d_start = d_end + links[lid]["len"]
        if d_start > max_m:
            continue
        for up in into.get(links[lid]["a"], ()):
            if up not in best or d_start < best[up][0]:
                best[up] = (d_start, links[up]["len"])
                stack.append(up)
    return best


def map_spot(spot, links, idx, outlets, snapped, overflows_by_id, grid):
    """Rows for one spot: overflows upstream (river) plus the plain radius (near)."""
    rows = {}
    x, y = spot["x"], spot["y"]
    entries = {}
    if spot["type"] == "inland":
        near = nearby_links(idx, links, x, y, INLAND_LAKE_M)
        if near:   # the nearest watercourse (lake centrelines can be far from the shore), plus any close ones
            first = min(near, key=lambda k: near[k][0])
            for lid, (d, along) in near.items():
                if d <= INLAND_M or lid == first:
                    entries[lid] = (along, d)
    else:
        for node, (nx, ny, lids) in outlets.items():
            d = math.hypot(nx - x, ny - y)
            if d <= MOUTH_M:
                for lid in lids:
                    entries[lid] = (links[lid]["len"], d)
    reach = upstream_of(links, entries, MAX_RIVER_KM * 1000) if entries else {}
    for oid, (lid, along, snapd) in snapped.items():
        if lid not in reach:
            continue
        d_end, limit = reach[lid]
        if along > limit + 1e-6:
            continue   # downstream of the spot on the same link
        river_m = d_end + (links[lid]["len"] - along)
        if river_m > MAX_RIVER_KM * 1000:
            continue
        o = overflows_by_id[oid]
        rows[oid] = {"how": "river", "river_km": round(max(river_m, 0) / 1000, 2),
                     "km": round(math.hypot(o["x"] - x, o["y"] - y) / 1000, 2),
                     "river": links[lid]["name"]}
    for oid in grid_near(grid, x, y, NEAR_KM * 1000):
        if oid in rows:
            continue
        o = overflows_by_id[oid]
        rows[oid] = {"how": "near", "river_km": "", "river": "",
                     "km": round(math.hypot(o["x"] - x, o["y"] - y) / 1000, 2)}
    return rows


def grid_near(grid, x, y, r, step=5000.0):
    cx, cy = int(x // step), int(y // step)
    n = int(r // step) + 1
    for i in range(cx - n, cx + n + 1):
        for j in range(cy - n, cy + n + 1):
            for oid, ox, oy in grid.get((i, j), ()):
                if math.hypot(ox - x, oy - y) <= r:
                    yield oid


def find_outlets(links):
    """Nodes where water leaves the network (no link flows out of them): river mouths."""
    starts = {L["a"] for L in links.values()}
    out = {}
    for lid, L in links.items():
        if L["b"] not in starts:
            px, py = L["pts"][-1]
            out.setdefault(L["b"], [px, py, []])[2].append(lid)
    return {k: tuple(v) for k, v in out.items()}


# --- inputs and outputs -----------------------------------------------------

import csv

def load_spots():
    spots = []
    for f in ("bathing_waters.csv", "custom.csv"):
        with open(HERE / f, newline="") as fh:
            for r in csv.DictReader(fh):
                if r["nation"] == "Northern Ireland":
                    continue   # OS Open Rivers covers Great Britain only
                lat, lon = float(r["lat"]), float(r["lon"])
                x, y = wgs84_to_bng(lat, lon)
                spots.append({"id": r["id"], "name": r["name"], "nation": r["nation"],
                              "type": r.get("type") or "coastal", "x": x, "y": y})
    return spots


def load_overflows(path=ROOT / "data" / "state.csv"):
    out = []
    with open(path, newline="") as fh:
        for r in csv.DictReader(fh):
            try:
                lat, lon = float(r["lat"]), float(r["lon"])
            except (TypeError, ValueError):
                continue
            if not (49 < lat < 61.5 and -9 < lon < 2.5):
                continue
            x, y = wgs84_to_bng(lat, lon)
            out.append({"id": r["id"], "company": r["company"], "water": r.get("water", ""),
                        "x": x, "y": y})
    return out


FIELDS = ["spot_id", "overflow_id", "how", "river_km", "km", "river"]


def build(links, spots, overflows):
    t = time.time()
    idx = build_index(links)
    outlets = find_outlets(links)
    snapped = snap_overflows(overflows, links, idx)
    log("Indexed in %.0f s; %d outlets; %d of %d overflows snapped to a watercourse"
        % (time.time() - t, len(outlets), len(snapped), len(overflows)))
    by_id = {o["id"]: o for o in overflows}
    grid = {}
    for o in overflows:
        grid.setdefault((int(o["x"] // 5000), int(o["y"] // 5000)), []).append((o["id"], o["x"], o["y"]))
    rows = []
    for s in spots:
        m = map_spot(s, links, idx, outlets, snapped, by_id, grid)
        for oid, r in sorted(m.items(), key=lambda kv: (kv[1]["how"] != "river", kv[1]["km"])):
            rows.append(dict(r, spot_id=s["id"], overflow_id=oid))
    return rows, snapped


def write_csv(rows, path=HERE / "upstream.csv"):
    with open(path, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=FIELDS, lineterminator="\n")
        w.writeheader()
        for r in rows:
            w.writerow({k: r.get(k, "") for k in FIELDS})


def summary(rows, spots, overflows, snapped, path=HERE / "UPSTREAM.md"):
    per = {}
    for r in rows:
        p = per.setdefault(r["spot_id"], {"river": 0, "near": 0, "far": 0, "rivers": {}})
        p[r["how"]] += 1
        if r["how"] == "river":
            if r["km"] > NEAR_KM:
                p["far"] += 1
            if r["river"]:
                p["rivers"][r["river"]] = p["rivers"].get(r["river"], 0) + 1
    by_nation = {}
    for s in spots:
        p = per.get(s["id"], {"river": 0, "near": 0, "far": 0})
        b = by_nation.setdefault(s["nation"], [0, 0, 0, 0])
        b[0] += 1
        b[1] += p["river"] > 0
        b[2] += p["far"] > 0
        b[3] += p["river"] + p["near"]
    L = ["# Which overflows can affect each spot", "",
         "Written by `spots/rivers.py` (River mapping workflow). Data: OS Open Rivers "
         "(contains OS data © Crown copyright and database right) and the overflow "
         "locations in `data/state.csv`.", "",
         "How: an overflow counts for a spot if it discharges into a watercourse (within %d m, "
         "or %d m when the names match) that flows to the spot within %g km along the channel: "
         "coastal spots take in every river reaching the sea within %g km, inland spots the "
         "watercourses within %d m. Tidal channels are part of the network, so overflows "
         "inside a harbour or estuary count for beaches at its mouth. The plain %g km circle "
         "is kept as well (`how=near`), for outfalls straight to sea or into lakes."
         % (SNAP_M, SNAP_NAMED_M, MAX_RIVER_KM, MOUTH_M / 1000, INLAND_M, NEAR_KM), "",
         "%d of %d overflows sit on a mapped watercourse. Northern Ireland isn't covered "
         "(OS Open Rivers is Great Britain only)." % (len(snapped), len(overflows)), "",
         "| Nation | Spots | With upstream overflows | ...of which beyond %g km | Overflows linked (total) |" % NEAR_KM,
         "|---|---:|---:|---:|---:|"]
    for n, b in sorted(by_nation.items()):
        L.append("| %s | %d | %d | %d | %d |" % (n, *b))
    L += ["", "## Will's Sussex spots", "",
          "| Spot | Upstream (river) | ...beyond %g km | Near only | Main rivers |" % NEAR_KM,
          "|---|---:|---:|---:|---|"]
    for s in spots:
        if not s["id"].startswith("custom-"):
            continue
        p = per.get(s["id"], {"river": 0, "near": 0, "far": 0, "rivers": {}})
        rv = ", ".join("%s (%d)" % kv for kv in sorted(p["rivers"].items(), key=lambda kv: -kv[1])[:4])
        L.append("| %s | %d | %d | %d | %s |" % (s["name"], p["river"], p["far"], p["near"], rv or "–"))
    top = sorted(spots, key=lambda s: -per.get(s["id"], {"far": 0})["far"])[:15]
    L += ["", "## Spots with the most upstream overflows beyond %g km" % NEAR_KM, "",
          "| Spot | Nation | Beyond %g km | Upstream total |" % NEAR_KM, "|---|---|---:|---:|"]
    for s in top:
        p = per.get(s["id"], {"river": 0, "far": 0})
        L.append("| %s | %s | %d | %d |" % (s["name"], s["nation"], p["far"], p["river"]))
    path.write_text("\n".join(L) + "\n")
    return by_nation


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--inspect", action="store_true")
    ap.add_argument("--gpkg", help="use this GeoPackage instead of downloading")
    a = ap.parse_args(argv)
    path = Path(a.gpkg) if a.gpkg else download_gpkg()
    if a.inspect:
        inspect(path)
        return 0
    inspect(path)   # layout in the log, in case the format ever changes
    t = time.time()
    links = load_network(path)
    spots, overflows = load_spots(), load_overflows()
    rows, snapped = build(links, spots, overflows)
    if len(rows) < len(spots):
        raise SystemExit("Too few rows (%d), not writing" % len(rows))
    write_csv(rows)
    by_nation = summary(rows, spots, overflows, snapped)
    log("Wrote %d rows for %d spots in %.0f s: %s" % (len(rows), len(spots), time.time() - t, by_nation))
    return 0


if __name__ == "__main__":
    sys.exit(main())
