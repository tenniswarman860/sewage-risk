#!/usr/bin/env python3
"""
Sewage risk checker for swim and surf spots (England).

Combines:
  * live storm overflow monitor data published by water companies
    (National Storm Overflow Hub feeds, ArcGIS FeatureServer)
  * rainfall for the last 48h and the next 48h (Open-Meteo, free, no key)

and gives each spot a risk level: HIGH / ELEVATED / WATCH / LOW.

Every run is also logged to a local SQLite file, so over time you build up
your own history of which overflows spill after how much rain. That history
is what a later version can use to make forecasts specific to each overflow.

IMPORTANT: monitor data shows when an overflow's sensor is triggered, not
measured water quality. This is a risk indicator, never a guarantee that
the water is safe.

Usage:
    python3 sewage_risk.py               # print the report
    python3 sewage_risk.py --html        # also write sewage_report.html
    python3 sewage_risk.py --radius 4    # look for overflows within 4 km
Only the Python 3.9+ standard library is needed.
"""

import argparse
import datetime as dt
import html
import json
import math
import sqlite3
import sys
import urllib.parse
import urllib.request
from pathlib import Path

# --------------------------------------------------------------------------
# Settings you will want to change
# --------------------------------------------------------------------------

# Spots to check: name -> (latitude, longitude). Approximate centre points.
SPOTS = {
    "Hayling Island (Beachlands)": (50.7830, -0.9750),
    "West Wittering": (50.7766, -0.8920),
    "East Wittering": (50.7676, -0.8730),
    "Bracklesham Bay": (50.7650, -0.8560),
    "Selsey (East Beach)": (50.7300, -0.7770),
    "Pagham": (50.7680, -0.7120),
    "Bognor Regis": (50.7810, -0.6760),
    "Littlehampton": (50.8000, -0.5420),
}

# Live overflow feeds, one per water company. Spots on the Sussex/Hampshire
# coast only need Southern Water; add others if you add spots elsewhere.
# Live overflow feeds, one per water company (National Storm Overflow Hub).
# Shared with logger.py.
FEEDS = {
    "Anglian Water": "https://services3.arcgis.com/VCOY1atHWVcDlvlJ/arcgis/rest/services/stream_service_outfall_locations_view/FeatureServer/0",
    "Northumbrian Water": "https://services-eu1.arcgis.com/MSNNjkZ51iVh8yBj/arcgis/rest/services/Northumbrian_Water_Storm_Overflow_Activity_2_view/FeatureServer/0",
    "Severn Trent Water": "https://services1.arcgis.com/NO7lTIlnxRMMG9Gw/arcgis/rest/services/Severn_Trent_Water_Storm_Overflow_Activity/FeatureServer/0",
    "South West Water": "https://services-eu1.arcgis.com/OMdMOtfhATJPcHe3/arcgis/rest/services/NEH_outlets_PROD/FeatureServer/0",
    "Southern Water": "https://services-eu1.arcgis.com/6qJmARkS2dt2IjVA/arcgis/rest/services/SouthernWater_StormOverflowActivity_PROD_view/FeatureServer/0",
    "Thames Water": "https://services2.arcgis.com/g6o32ZDQ33GpCIu3/arcgis/rest/services/Thames_Water_Storm_Overflow_Activity_(Production)_view/FeatureServer/0",
    "United Utilities": "https://services5.arcgis.com/5eoLvR0f8HKb7HWP/arcgis/rest/services/United_Utilities_Storm_Overflow_Activity/FeatureServer/0",
    "Wessex Water": "https://services.arcgis.com/3SZ6e0uCvPROr4mS/arcgis/rest/services/Wessex_Water_Storm_Overflow_Activity/FeatureServer/0",
    "Yorkshire Water": "https://services-eu1.arcgis.com/1WqkK5cDKUbF0CkH/arcgis/rest/services/Yorkshire_Water_Storm_Overflow_Activity/FeatureServer/0",
}
# The spot report only needs the company covering your spots.
REPORT_FEEDS = ["Southern Water"]

RADIUS_KM = 3.0            # overflows this close to a spot count
RECENT_HOURS = 48          # a spill that ended this recently still counts
ACTIVE_LAST_DAYS = 90      # "has spilled recently" window for rain warnings
RAIN_WATCH_MM = 10.0       # forecast rain (next 24h) that triggers WATCH
RAIN_ELEVATED_MM = 20.0    # forecast rain (next 24h) that triggers ELEVATED
RAIN_RECENT_MM = 15.0      # rain in the last 48h that triggers WATCH
UPSTREAM_HIGH_KM = 10.0    # a spill this far up the river (or closer) counts as HIGH; further: ELEVATED
UPSTREAM_CSV = Path(__file__).with_name("spots") / "upstream.csv"   # from spots/rivers.py
LONG_SPILL_DAYS = 14       # "spilling" longer than this: flagged as a possible monitor fault
                           # (still counted as HIGH: the cautious choice)

DB_PATH = Path(__file__).with_name("sewage_history.sqlite")
HTML_PATH = Path(__file__).with_name("sewage_report.html")

LEVELS = ["LOW", "WATCH", "ELEVATED", "HIGH"]
STATUS_NAMES = {1: "spilling", 0: "not spilling", -1: "monitor offline"}

# --------------------------------------------------------------------------
# Data fetching
# --------------------------------------------------------------------------

def fetch_json(url, params=None, timeout=30):
    if params:
        url = url + "?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers={"User-Agent": "sewage-risk-checker/0.1"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def bounding_box(spots, pad_km):
    lats = [p[0] for p in spots.values()]
    lons = [p[1] for p in spots.values()]
    dlat = pad_km / 111.0
    dlon = pad_km / (111.0 * math.cos(math.radians(sum(lats) / len(lats))))
    return min(lons) - dlon, min(lats) - dlat, max(lons) + dlon, max(lats) + dlat


def ms_to_dt(ms):
    """Feed dates are usually epoch milliseconds; accept ISO strings too."""
    if ms in (None, ""):
        return None
    if isinstance(ms, str):
        try:
            d = dt.datetime.fromisoformat(ms.replace("Z", "+00:00"))
        except ValueError:
            return None
        return d if d.tzinfo else d.replace(tzinfo=dt.timezone.utc)
    return dt.datetime.fromtimestamp(ms / 1000, tz=dt.timezone.utc)


def fetch_overflows(feeds, spots, pad_km):
    """Return a list of overflow dicts inside the area around the spots."""
    xmin, ymin, xmax, ymax = bounding_box(spots, pad_km)
    out = []
    for company, layer_url in feeds.items():
        data = fetch_json(layer_url + "/query", {
            "f": "json",
            "where": "1=1",
            "outFields": "*",
            "returnGeometry": "false",
            "geometry": f"{xmin},{ymin},{xmax},{ymax}",
            "geometryType": "esriGeometryEnvelope",
            "inSR": 4326,
            "spatialRel": "esriSpatialRelIntersects",
        })
        if "error" in data:
            raise RuntimeError(f"{company} feed error: {data['error']}")
        for feat in data.get("features", []):
            a = {k[:1].upper() + k[1:]: v for k, v in feat["attributes"].items()}
            if a.get("Latitude") is None or a.get("Longitude") is None:
                continue
            out.append({
                "id": a.get("Id"),
                "company": a.get("Company") or company,
                "status": a.get("Status"),
                "status_start": ms_to_dt(a.get("StatusStart")),
                "last_updated": ms_to_dt(a.get("LastUpdated")),
                "event_start": ms_to_dt(a.get("LatestEventStart")),
                "event_end": ms_to_dt(a.get("LatestEventEnd")),
                "lat": a["Latitude"],
                "lon": a["Longitude"],
                "water": (a.get("ReceivingWaterCourse") or "").title(),
            })
    return out


def fetch_rain(lat, lon):
    """Rain (mm) for the past 48h and next 24h/48h at a point."""
    data = fetch_json("https://api.open-meteo.com/v1/forecast", {
        "latitude": lat, "longitude": lon,
        "hourly": "precipitation",
        "past_days": 2, "forecast_days": 3,
        "timezone": "UTC",
    })
    times = [dt.datetime.fromisoformat(t).replace(tzinfo=dt.timezone.utc)
             for t in data["hourly"]["time"]]
    rain = [r or 0.0 for r in data["hourly"]["precipitation"]]
    now = dt.datetime.now(dt.timezone.utc)

    def total(start_h, end_h):
        lo, hi = now + dt.timedelta(hours=start_h), now + dt.timedelta(hours=end_h)
        return round(sum(r for t, r in zip(times, rain) if lo <= t < hi), 1)

    return {"past48": total(-48, 0), "next24": total(0, 24), "next48": total(0, 48)}

# --------------------------------------------------------------------------
# Scoring
# --------------------------------------------------------------------------

def distance_km(lat1, lon1, lat2, lon2):
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def hours_ago(when, now):
    return None if when is None else (now - when).total_seconds() / 3600


def is_long_spill(o, now):
    """True when an overflow has reported "spilling" for over LONG_SPILL_DAYS days."""
    h = hours_ago(o.get("status_start"), now) if o.get("status") == 1 else None
    return h is not None and h > LONG_SPILL_DAYS * 24


def load_upstream(path=UPSTREAM_CSV):
    """{spot_id: {overflow_id: (river_km, river name)}} from spots/upstream.csv (how=river rows:
    overflows that discharge into a watercourse flowing to the spot). None if the file is missing."""
    import csv
    path = Path(path)
    if not path.exists():
        return None
    out = {}
    with path.open(newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r.get("how") != "river":
                continue
            try:
                km = float(r["river_km"])
            except (TypeError, ValueError, KeyError):
                continue
            out.setdefault(r["spot_id"], {})[r["overflow_id"]] = (km, (r.get("river") or "").strip())
    return out


def _where(o):
    if o.get("up"):
        return f"{o['river_km']:g} km upstream on {o['river'] or 'an unnamed watercourse'}"
    return f"{o['dist']} km away"


def assess_spot(name, lat, lon, overflows, rain, radius_km, now, links=None):
    """links: {overflow_id: (river_km, river)} for overflows upstream of the spot (spots/upstream.csv).
    Those beyond radius_km count too: a spill up to UPSTREAM_HIGH_KM along the river is HIGH,
    further up ELEVATED (diluted and hours away); a recent one ELEVATED / WATCH."""
    nearby = []
    for o in overflows:
        d = distance_km(lat, lon, o["lat"], o["lon"])
        link = links.get(o["id"]) if links else None
        if d <= radius_km or link:
            e = dict(o, dist=round(d, 1))
            if link:
                e["river_km"], e["river"] = round(link[0], 1), link[1]
                if d > radius_km:
                    e["up"] = True
            nearby.append(e)
    nearby.sort(key=lambda o: (o.get("up", False), o.get("river_km", 0) if o.get("up") else o["dist"]))
    far = lambda o: o.get("up") and o["river_km"] > UPSTREAM_HIGH_KM   # noqa: E731
    scope = f"within {radius_km} km" + (" or upstream" if links is not None else "")

    level = "LOW"
    reasons = []

    def raise_to(new, why):
        nonlocal level
        if LEVELS.index(new) > LEVELS.index(level):
            level = new
        reasons.append(why)

    active = [o for o in nearby if o["status"] == 1]
    offline = [o for o in nearby if o["status"] == -1]
    recent = []
    for o in nearby:
        if o["status"] == 1:
            continue
        h = hours_ago(o["event_end"], now)
        if h is not None and 0 <= h <= RECENT_HOURS:
            recent.append((o, h))
    spilled_lately = [o for o in nearby
                      if o["event_end"] and hours_ago(o["event_end"], now) <= ACTIVE_LAST_DAYS * 24]

    for o in active:
        h = hours_ago(o["status_start"], now)
        since = f", for {fmt_hours(h)}" if h is not None else ""
        if is_long_spill(o, now):
            since += (". That is unusually long: it may be a monitor fault or a long-running "
                      "groundwater spill, so we still treat it as spilling")
        into = "" if o.get("up") else f" into {o['water'] or 'unknown water'}"
        raise_to("ELEVATED" if far(o) else "HIGH",
                 f"Overflow {o['id']} is spilling now, {_where(o)}{into}{since}")
    for o, h in recent:
        raise_to("WATCH" if far(o) else "ELEVATED",
                 f"Overflow {o['id']} stopped spilling {fmt_hours(h)} ago, {_where(o)}")
    if rain:
        if rain["next24"] >= RAIN_ELEVATED_MM and spilled_lately:
            raise_to("ELEVATED", f"{rain['next24']} mm of rain forecast in 24h, and {len(spilled_lately)} nearby overflow(s) spilled in the last {ACTIVE_LAST_DAYS} days")
        elif rain["next24"] >= RAIN_WATCH_MM and spilled_lately:
            raise_to("WATCH", f"{rain['next24']} mm of rain forecast in 24h, so spills are possible")
        if rain["past48"] >= RAIN_RECENT_MM and not active:
            raise_to("WATCH", f"{rain['past48']} mm of rain in the last 48h")
    if offline:
        reasons.append(f"{len(offline)} nearby monitor(s) offline, so the picture may be incomplete")
    if not nearby:
        reasons.append(f"No monitored overflows {scope}")
    elif level == "LOW":
        reasons.append(f"{len(nearby)} overflow(s) {scope}, none spilling or recently spilled")

    return {"spot": name, "level": level, "reasons": reasons, "rain": rain,
            "nearby": nearby, "active": len(active), "offline": len(offline)}


def fmt_hours(h):
    if h is None:
        return "?"
    if h < 1:
        return f"{int(h * 60)} min"
    if h < 48:
        return f"{h:.0f} h"
    return f"{h / 24:.0f} days"

# --------------------------------------------------------------------------
# History log (the raw material for smarter forecasts later)
# --------------------------------------------------------------------------

def log_run(db_path, overflows, rains, now):
    con = sqlite3.connect(db_path)
    con.executescript("""
        CREATE TABLE IF NOT EXISTS overflow_obs (
            run_at TEXT, id TEXT, company TEXT, status INTEGER,
            status_start TEXT, event_start TEXT, event_end TEXT,
            lat REAL, lon REAL, water TEXT,
            PRIMARY KEY (run_at, id));
        CREATE TABLE IF NOT EXISTS rain_obs (
            run_at TEXT, spot TEXT, past48 REAL, next24 REAL, next48 REAL,
            PRIMARY KEY (run_at, spot));
    """)
    iso = lambda d: d.isoformat() if d else None
    stamp = now.isoformat(timespec="seconds")
    con.executemany("INSERT OR REPLACE INTO overflow_obs VALUES (?,?,?,?,?,?,?,?,?,?)", [
        (stamp, o["id"], o["company"], o["status"], iso(o["status_start"]),
         iso(o["event_start"]), iso(o["event_end"]), o["lat"], o["lon"], o["water"])
        for o in overflows])
    con.executemany("INSERT OR REPLACE INTO rain_obs VALUES (?,?,?,?,?)", [
        (stamp, spot, r["past48"], r["next24"], r["next48"])
        for spot, r in rains.items() if r])
    con.commit()
    runs = con.execute("SELECT COUNT(DISTINCT run_at) FROM overflow_obs").fetchone()[0]
    con.close()
    return runs

# --------------------------------------------------------------------------
# Output
# --------------------------------------------------------------------------

ICONS = {"HIGH": "🔴", "ELEVATED": "🟠", "WATCH": "🟡", "LOW": "🟢"}


def print_report(results, now):
    print(f"\nSewage risk report: {now.astimezone().strftime('%a %d %b %Y, %H:%M')}")
    print("Based on overflow monitors and rainfall. A risk guide, not a water quality test.\n")
    for r in results:
        rain = r["rain"]
        rain_txt = (f"rain: {rain['past48']} mm last 48h, {rain['next24']} mm next 24h"
                    if rain else "rain: unavailable")
        print(f"{ICONS[r['level']]} {r['level']:<9} {r['spot']}   ({rain_txt})")
        for why in r["reasons"]:
            print(f"      - {why}")
    print()


def write_html(results, now, path):
    colours = {"HIGH": "#d64545", "ELEVATED": "#e8873a", "WATCH": "#e3c13b", "LOW": "#3a9d5d"}
    cards = []
    for r in results:
        rain = r["rain"] or {}
        reasons = "".join(f"<li>{html.escape(w)}</li>" for w in r["reasons"])
        cards.append(f"""
        <div class="card">
          <div class="badge" style="background:{colours[r['level']]}">{r['level']}</div>
          <h2>{html.escape(r['spot'])}</h2>
          <p class="rain">Rain: {rain.get('past48','?')} mm last 48h · {rain.get('next24','?')} mm next 24h</p>
          <ul>{reasons}</ul>
        </div>""")
    path.write_text(f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Sewage risk report</title>
<style>
 body{{font-family:-apple-system,Helvetica,Arial,sans-serif;margin:0;padding:32px;background:#f4f2ee;color:#1d1d1d}}
 h1{{font-weight:600;margin:0 0 4px}} .sub{{color:#666;margin:0 0 24px}}
 .grid{{display:grid;grid-template-columns:repeat(auto-fill,minmax(300px,1fr));gap:16px}}
 .card{{background:#fff;border-radius:10px;padding:18px 20px;box-shadow:0 1px 3px rgba(0,0,0,.08)}}
 .badge{{display:inline-block;color:#fff;font-size:12px;font-weight:700;letter-spacing:.06em;padding:3px 9px;border-radius:99px}}
 h2{{font-size:18px;margin:10px 0 4px}} .rain{{color:#666;font-size:13px;margin:0 0 8px}}
 ul{{margin:0;padding-left:18px;font-size:14px;line-height:1.45}}
 footer{{margin-top:28px;color:#888;font-size:12px}}
</style></head><body>
<h1>Sewage risk report</h1>
<p class="sub">{now.astimezone().strftime('%A %d %B %Y, %H:%M')}</p>
<div class="grid">{''.join(cards)}</div>
<footer>Overflow data: water company feeds via the National Storm Overflow Hub. Rain: Open-Meteo.
Monitor data shows when overflows are triggered, not measured water quality. Use as a risk guide only.</footer>
</body></html>""", encoding="utf-8")

# --------------------------------------------------------------------------

def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--radius", type=float, default=RADIUS_KM, help="km around each spot (default 3)")
    ap.add_argument("--html", action="store_true", help="also write sewage_report.html")
    ap.add_argument("--no-log", action="store_true", help="don't write to the history database")
    args = ap.parse_args(argv)

    now = dt.datetime.now(dt.timezone.utc)
    try:
        overflows = fetch_overflows({k: FEEDS[k] for k in REPORT_FEEDS}, SPOTS, args.radius + 1)
    except Exception as e:
        sys.exit(f"Couldn't fetch overflow data: {e}")

    rains = {}
    for name, (lat, lon) in SPOTS.items():
        try:
            rains[name] = fetch_rain(lat, lon)
        except Exception as e:
            print(f"(rain data unavailable for {name}: {e})", file=sys.stderr)
            rains[name] = None

    results = [assess_spot(n, lat, lon, overflows, rains[n], args.radius, now)
               for n, (lat, lon) in SPOTS.items()]
    results.sort(key=lambda r: -LEVELS.index(r["level"]))
    print_report(results, now)

    if args.html:
        write_html(results, now, HTML_PATH)
        print(f"HTML report written to {HTML_PATH}")
    if not args.no_log:
        runs = log_run(DB_PATH, overflows, rains, now)
        print(f"Logged to {DB_PATH.name} ({runs} run(s) recorded so far)")


if __name__ == "__main__":
    main()
