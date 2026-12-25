#!/usr/bin/env python3
"""
Build spots/bathing_waters.csv: every officially designated bathing water in
the UK (roadmap item 4), from each nation's own open data:

  England   Environment Agency Bathing Water Quality API (environment.data.gov.uk)
  Wales     Natural Resources Wales, DataMapWales WFS (geonode:nrw_bathing_waters)
  Scotland  SEPA open map service (Environmental_Monitoring, bathing water layers)
  N Ireland DAERA, Bathing Waters Directive protected areas (ArcGIS, via OpenDataNI)

All four are Open Government Licence. Columns:
  id, name, nation, lat, lon, type (coastal / inland), type_from, source

`type_from` says how the type is known: "data" (the source says so) or "name"
(guessed from words like river, lake, loch, llyn, reservoir in the name).

    python3 spots/bathing_waters.py            # fetch all, write the CSV
    python3 spots/bathing_waters.py --inspect  # print raw sample records, write nothing

Run as the manual "Bathing waters" GitHub workflow: build sessions can't reach
these sites. If a nation's source fails or looks short, its rows from the
existing CSV are kept, so a bad day never drops spots. Standard library only.
"""

import argparse
import csv
import json
import math
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE / "bathing_waters.csv"
FIELDS = ["id", "name", "nation", "lat", "lon", "type", "type_from", "source"]
UA = "sewage-risk-forecast/0.1 (github.com/tenniswarman860/sewage-risk)"

EA_URL = "https://environment.data.gov.uk/doc/bathing-water.json"
NRW_URL = ("https://datamap.gov.wales/geoserver/ows?service=WFS&version=1.0.0&request=GetFeature"
           "&typename=geonode%3Anrw_bathing_waters&outputFormat=json&srsName=EPSG%3A4326")
SEPA_URL = "https://map.sepa.org.uk/server/rest/services/Open/Environmental_Monitoring/MapServer"
# Fallback for England if the EA API refuses us (it rate-limits shared GitHub
# runner addresses): the EA's ArcGIS copy (designations as of its last update).
EA_ARCGIS_URL = ("https://services3.arcgis.com/Bb8lfThdhugyc4G3/ArcGIS/rest/services/"
                 "Current_Bathing_Water_Status_England/FeatureServer/0")
DAERA_URL = ("https://services-eu1.arcgis.com/kswen6BYexuc1SUk/arcgis/rest/services/"
             "BathingWatersDirectiveProtectedAreas/FeatureServer/0")

# Fewer than this many rows from a source means something went wrong: keep the
# previous rows for that nation instead. (Designated counts 2025: England ~450,
# Wales ~110, Scotland ~90, NI ~26.)
MIN_ROWS = {"England": 300, "Wales": 60, "Scotland": 50, "Northern Ireland": 15}
SOURCE_NAME = {
    "England": "Environment Agency",
    "Wales": "Natural Resources Wales",
    "Scotland": "SEPA",
    "Northern Ireland": "DAERA",
}

# Guessing coastal/inland from the name, where the source doesn't say.
# Strong words mean inland even with "bay"/"beach" in the name (lake shores
# have beaches too); weak words (lake, loch, lough, broad) can be sea names
# (sea lochs, Belfast Lough, Lake on the Isle of Wight), so they only count
# without a coastal word. Big freshwater lochs/loughs are listed by name.
STRONG_INLAND = re.compile(
    r"\b(river|reservoir|llyn|mere|water ?park|quarry|canal|mill stream|tarn|pond)\b", re.I)
WEAK_INLAND = re.compile(
    r"\b(lakes?|loch|broads|wharfe|swale|thames|avon|waveney|fowey|ouse|wye|severn|teme|"
    r"wear|tees|cam|dove|derwent|ribble|lune|eden|usk|taff|tywi|teifi|dee)\b", re.I)
FRESHWATER_LOCHS = re.compile(
    r"\b(loch (lomond|morlich|ness|tay|earn|insh|venachar|katrine|awe)|lochore|lough (neagh|erne)|"
    r"windermere|ullswater|coniston|derwentwater|buttermere|grasmere|bassenthwaite)\b", re.I)
COASTAL_HINTS = re.compile(
    r"\b(beach|bay|sands?|strand|harbour|links|point|head|marine|estuary|shore|foreshore|haven)\b", re.I)


def get_json(url, params=None, tries=4):
    if params:
        url += ("&" if "?" in url else "?") + urllib.parse.urlencode(params)
    last = None
    for attempt in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json"})
            with urllib.request.urlopen(req, timeout=60) as r:
                return json.loads(r.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            last = e
            wait = 5 * (attempt + 1)
            if e.code == 429:      # rate limited: honour Retry-After (capped), else back off longer
                try:
                    wait = min(90, max(wait, int(e.headers.get("Retry-After") or 0)))
                except ValueError:
                    wait = 30
                wait = max(wait, 20 * (attempt + 1))
            elif e.code < 500:
                break              # 4xx other than 429: retrying won't help
            time.sleep(wait)
        except Exception as e:     # network or bad JSON: retry, then give up
            last = e
            time.sleep(5 * (attempt + 1))
    raise RuntimeError(f"{url[:100]}: {last}")


# ---------- helpers ----------

def pick(d, *names):
    """First non-empty value among keys (case-insensitive) in dict d."""
    if not isinstance(d, dict):
        return None
    low = {k.lower(): v for k, v in d.items()}
    for n in names:
        v = low.get(n.lower())
        if v not in (None, "", []):
            return v
    return None


def text(v):
    """Linked-data values can be {'_value': 'x'} or lists of them."""
    if isinstance(v, list):
        v = v[0] if v else None
    if isinstance(v, dict):
        v = v.get("_value") or v.get("name") or v.get("label")
        return text(v)
    return str(v).strip() if v not in (None, "") else ""


def num(v):
    try:
        x = float(text(v))
        return x if math.isfinite(x) else None
    except (TypeError, ValueError):
        return None


def centroid(geom):
    """Representative lon/lat for a GeoJSON geometry (area-weighted for polygons)."""
    if not geom:
        return None
    t, c = geom.get("type"), geom.get("coordinates")
    if t == "Point":
        return c[0], c[1]
    if t == "MultiPoint":
        return sum(p[0] for p in c) / len(c), sum(p[1] for p in c) / len(c)
    polys = [c] if t == "Polygon" else c if t == "MultiPolygon" else None
    if t in ("LineString", "MultiLineString"):
        pts = c if t == "LineString" else [p for line in c for p in line]
        return sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts)
    if not polys:
        return None
    ax = ay = at = 0.0
    pts = []
    for poly in polys:
        ring = poly[0]
        pts += ring
        for (x1, y1), (x2, y2) in zip(ring, ring[1:] + ring[:1]):
            cross = x1 * y2 - x2 * y1
            at += cross
            ax += (x1 + x2) * cross
            ay += (y1 + y2) * cross
    if abs(at) < 1e-12:
        return sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts)
    return ax / (3 * at), ay / (3 * at)


def esri_centroid(geom):
    """Esri JSON geometry (x/y, rings or paths) -> lon, lat."""
    if not geom:
        return None
    if "x" in geom:
        return geom["x"], geom["y"]
    if "rings" in geom:
        return centroid({"type": "MultiPolygon", "coordinates": [[r] for r in geom["rings"]]})
    if "paths" in geom:
        return centroid({"type": "MultiLineString", "coordinates": geom["paths"]})
    return None


def water_type(name, data_hint=None):
    """(type, type_from). data_hint: a source field saying coastal/inland/river/lake, if any."""
    h = (data_hint or "").lower()
    if h:
        if any(w in h for w in ("coast", "marine", "transitional", "sea")):
            return "coastal", "data"
        if any(w in h for w in ("inland", "river", "lake", "freshwater", "loch", "fresh")):
            return "inland", "data"
    name = name or ""
    if re.search(r"\bestuary\b", name, re.I):
        return "coastal", "name"          # estuaries count as coastal (transitional) waters
    if STRONG_INLAND.search(name) or FRESHWATER_LOCHS.search(name):
        return "inland", "name"
    if WEAK_INLAND.search(name) and not COASTAL_HINTS.search(name):
        return "inland", "name"
    return "coastal", "name"


def row(id_, name, nation, lon, lat, type_hint=None):
    if lat is None or lon is None or not (49 < lat < 61.5 and -9 < lon < 2.5):
        return None
    t, tf = water_type(name, type_hint)
    return {"id": str(id_).strip(), "name": " ".join(str(name).split()), "nation": nation,
            "lat": f"{lat:.5f}", "lon": f"{lon:.5f}", "type": t, "type_from": tf,
            "source": SOURCE_NAME[nation]}


# ---------- England (EA linked-data API) ----------

def ea_items(fetch=get_json, page_size=500):
    items, page = [], 0
    while page < 20:
        data = fetch(EA_URL, {"_pageSize": page_size, "_page": page})
        batch = (data.get("result") or {}).get("items") or []
        items += batch
        if len(batch) < page_size:
            break
        page += 1
    return items


def parse_ea(items):
    out = []
    for it in items:
        country = text(pick(it, "country")).lower()
        about = pick(it, "_about") or ""
        id_ = text(pick(it, "eubwidNotation", "notation")) or about.rsplit("/", 1)[-1]
        name = text(pick(it, "name", "label"))
        sp = pick(it, "samplingPoint") or {}
        lat, lon = num(pick(sp, "lat")), num(pick(sp, "long", "lon"))
        if lat is None:
            lat, lon = num(pick(it, "lat")), num(pick(it, "long", "lon"))
        hint = " ".join(text(t) if not isinstance(t, str) else t.rsplit("/", 1)[-1]
                        for t in (pick(it, "type") or []) if t) if isinstance(pick(it, "type"), list) else ""
        hint = hint if re.search(r"coast|inland|river|lake", hint, re.I) else text(
            pick(it, "bathingWaterType", "waterType", "waterBodyType"))
        if country and "england" not in country:
            continue            # Welsh sites come from NRW directly
        r = row(id_, name, "England", lon, lat, hint)
        if r and r["id"] and r["name"]:
            out.append(r)
    return out


def parse_ea_arcgis(features):
    out = []
    for f in features:
        a = f.get("attributes") or {}
        country = text(pick(a, "country")).lower()
        if country and "england" not in country:
            continue
        name = text(pick(a, "name", "BW_NAME", "bathing_water_name", "SITE_NAME", "LABEL"))
        id_ = text(pick(a, "eubwid_notation", "EUBWID", "eubwidNotation", "BW_ID"))
        c = None
        lon, lat = num(pick(a, "sampling_point___long")), num(pick(a, "sampling_point___lat"))
        if lon is not None and lat is not None:
            c = lon, lat                       # the official sampling point
        c = c or esri_centroid(f.get("geometry"))
        if c and name:
            r = row(id_ or name, name, "England", c[0], c[1],
                    text(pick(a, "type", "BW_TYPE", "WATER_TYPE")))
            if r:
                r["source"] = "Environment Agency (ArcGIS copy)"
                out.append(r)
    return out


# ---------- Wales (NRW WFS GeoJSON) ----------

def parse_geojson(data, nation, id_keys, name_keys, type_keys=()):
    out = []
    for f in data.get("features") or []:
        p = f.get("properties") or {}
        c = centroid(f.get("geometry"))
        if not c:
            continue
        name = text(pick(p, *name_keys))
        id_ = text(pick(p, *id_keys)) or name
        hint = text(pick(p, *type_keys)) if type_keys else ""
        r = row(id_, name, nation, c[0], c[1], hint)
        if r and r["name"]:
            out.append(r)
    return out


NAME_KEYS = ("bw_name", "bathing_water_name", "bathingwatername", "name", "site_name",
             "sitename", "description", "bwname", "bw_name_en", "name_en", "label")
ID_KEYS = ("bathing_water_id", "eubwid", "bw_id", "bwid", "eu_bw_id", "eubwidnotation", "site_id", "siteid",
           "bathing_water_id", "id_code", "code", "id")
TYPE_KEYS = ("bw_type", "type", "water_type", "watertype", "category", "bathingwatertype")


def parse_nrw(data):
    return parse_geojson(data, "Wales", ID_KEYS, NAME_KEYS, TYPE_KEYS)


# ---------- ArcGIS (Scotland, NI) ----------

def arcgis_features(layer_url, fetch=get_json):
    feats, offset = [], 0
    while offset < 10000:
        data = fetch(layer_url + "/query", {
            "where": "1=1", "outFields": "*", "outSR": 4326, "f": "json",
            "resultOffset": offset, "resultRecordCount": 1000})
        if "error" in data:
            raise RuntimeError(f"ArcGIS error: {data['error']}")
        batch = data.get("features") or []
        feats += batch
        if not batch or not data.get("exceededTransferLimit"):
            break
        offset += len(batch)
    return feats


def norm(s):
    return re.sub(r"[^a-z0-9]", "", (s or "").lower())


def parse_sepa(points, polygons):
    """Points carry the best location (one per year: keep the latest); polygons
    carry the official bw_id. Match by name; fall back to polygon centroids."""
    poly_by_name = {}
    for f in polygons:
        a = f.get("attributes") or {}
        poly_by_name[norm(text(pick(a, "description", "name")))] = f
    latest = {}
    for f in points:
        a = f.get("attributes") or {}
        name = text(pick(a, "description", "name"))
        year = num(pick(a, "year")) or 0
        k = norm(name)
        if k and (k not in latest or year >= latest[k][0]):
            latest[k] = (year, name, f)
    out, used = [], set()
    for k, (_, name, f) in latest.items():
        c = esri_centroid(f.get("geometry"))
        poly = poly_by_name.get(k)
        id_ = text(pick((poly or {}).get("attributes") or {}, "bw_id")) or f"SEPA-{k}"
        if not c and poly:
            c = esri_centroid(poly.get("geometry"))
        if c:
            r = row(id_, name, "Scotland", c[0], c[1])
            if r:
                out.append(r)
                used.add(k)
    for k, f in poly_by_name.items():
        if k and k not in used:
            a = f.get("attributes") or {}
            c = esri_centroid(f.get("geometry"))
            if c:
                r = row(text(pick(a, "bw_id")) or f"SEPA-{k}", text(pick(a, "description")), "Scotland", c[0], c[1])
                if r:
                    out.append(r)
    return out


def nice_name(name):
    """DAERA names are upper case: 'PORTRUSH WHITEROCKS' -> 'Portrush Whiterocks'."""
    if name and name.isupper():
        name = re.sub(r"[A-Za-z]+('[A-Za-z]+)?", lambda m: m.group(0).capitalize(), name.lower())
    return name


def parse_daera(features, now_ms=None):
    now_ms = now_ms if now_ms is not None else time.time() * 1000
    out = []
    for f in features:
        a = f.get("attributes") or {}
        end = num(pick(a, "END_LIFESP", "END_LIFE"))
        if end is not None and end < now_ms:
            continue                # de-designated
        name = nice_name(text(pick(a, "Name", *NAME_KEYS)))
        id_ = text(pick(a, "PA_CD", "MS_CD", *ID_KEYS)) or name
        c = None
        if num(pick(a, "centroidX")) is not None and num(pick(a, "centroidY")) is not None:
            c = num(pick(a, "centroidX")), num(pick(a, "centroidY"))
        c = c or esri_centroid(f.get("geometry"))
        if c and name:
            r = row(id_, name, "Northern Ireland", c[0], c[1], text(pick(a, *TYPE_KEYS)))
            if r:
                out.append(r)
    return out


# ---------- assemble ----------

def fetch_nation(nation, fetch=get_json):
    if nation == "England":
        try:
            return parse_ea(ea_items(fetch))
        except Exception as e:
            print(f"England: EA API failed ({e}); trying the EA ArcGIS copy", file=sys.stderr)
            return parse_ea_arcgis(arcgis_features(EA_ARCGIS_URL, fetch))
    if nation == "Wales":
        return parse_nrw(fetch(NRW_URL))
    if nation == "Scotland":
        return parse_sepa(arcgis_features(SEPA_URL + "/1", fetch), arcgis_features(SEPA_URL + "/2", fetch))
    if nation == "Northern Ireland":
        return parse_daera(arcgis_features(DAERA_URL, fetch))
    raise ValueError(nation)


def dedupe(rows):
    seen, out = set(), []
    for r in rows:
        k = (r["nation"], r["id"])
        if k in seen:
            continue
        seen.add(k)
        out.append(r)
    return out


def read_existing(path=OUT):
    try:
        with open(path, newline="", encoding="utf-8") as f:
            return list(csv.DictReader(f))
    except FileNotFoundError:
        return []


def merge(new_by_nation, existing):
    """Per nation: use the new rows if there are enough, else keep the old ones."""
    out, notes = [], []
    for nation in MIN_ROWS:
        new = new_by_nation.get(nation)
        old = [r for r in existing if r.get("nation") == nation]
        if isinstance(new, list) and len(new) >= MIN_ROWS[nation]:
            out += new
            notes.append(f"{nation}: {len(new)} bathing waters")
        else:
            why = new if isinstance(new, str) else f"only {len(new or [])} rows"
            out += old
            notes.append(f"{nation}: KEPT {len(old)} previous rows ({why})")
    out.sort(key=lambda r: (list(MIN_ROWS).index(r["nation"]), r["name"].lower()))
    return out, notes


def write_csv(rows, path=OUT):
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        for r in rows:
            w.writerow({k: r.get(k, "") for k in FIELDS})


def inspect():
    def show(label, obj):
        print(f"--- {label} ---")
        print(json.dumps(obj, indent=1, ensure_ascii=False)[:3000])
    for label, fn in [
        ("England (EA) first item", lambda: get_json(EA_URL, {"_pageSize": 2})["result"]["items"][0]),
        ("Wales (NRW) first feature", lambda: get_json(NRW_URL + "&maxFeatures=2")["features"][0]),
        ("Scotland points first", lambda: get_json(SEPA_URL + "/1/query", {"where": "1=1", "outFields": "*", "outSR": 4326, "f": "json", "resultRecordCount": 2})["features"][:2]),
        ("Scotland polygons first (no geometry)", lambda: get_json(SEPA_URL + "/2/query", {"where": "1=1", "outFields": "*", "returnGeometry": "false", "f": "json", "resultRecordCount": 2})["features"]),
        ("NI (DAERA) layer info", lambda: {k: v for k, v in get_json(DAERA_URL, {"f": "json"}).items() if k in ("name", "fields", "geometryType", "copyrightText", "maxRecordCount")}),
        ("NI (DAERA) first (no geometry)", lambda: get_json(DAERA_URL + "/query", {"where": "1=1", "outFields": "*", "returnGeometry": "false", "f": "json", "resultRecordCount": 2})["features"]),
        ("England ArcGIS copy (fallback) first", lambda: get_json(EA_ARCGIS_URL + "/query", {"where": "1=1", "outFields": "*", "outSR": 4326, "f": "json", "resultRecordCount": 1})["features"]),
    ]:
        try:
            show(label, fn())
        except Exception as e:
            print(f"--- {label} --- FAILED: {e}")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[1])
    ap.add_argument("--inspect", action="store_true", help="print raw sample records only")
    ap.add_argument("--out", default=str(OUT))
    args = ap.parse_args(argv)
    if args.inspect:
        inspect()
        return 0
    new = {}
    for nation in MIN_ROWS:
        try:
            new[nation] = dedupe(fetch_nation(nation))
        except Exception as e:
            new[nation] = f"failed: {e}"
            print(f"{nation} FAILED: {e}", file=sys.stderr)
    rows, notes = merge(new, read_existing(Path(args.out)))
    for n in notes:
        print(n)
    inland = sum(r["type"] == "inland" for r in rows)
    print(f"Total {len(rows)} ({inland} inland). Inland: " +
          "; ".join(f"{r['name']} ({r['nation']}, {r['type_from']})" for r in rows if r["type"] == "inland"))
    if not rows:
        print("Nothing to write", file=sys.stderr)
        return 1
    write_csv(rows, Path(args.out))
    return 0


if __name__ == "__main__":
    sys.exit(main())
