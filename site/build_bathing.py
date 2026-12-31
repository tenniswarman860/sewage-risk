#!/usr/bin/env python3
"""
Write site/data/bathing.json: the current risk picture for every official
bathing water in spots/bathing_waters.csv (~660 sites, all four UK nations).
Runs after each hourly logger run (.github/workflows/log.yml), after
build_latest.py (which keeps covering Will's 8 Sussex spots in detail).

    python3 site/build_bathing.py              # refresh rain if due, write the file
    python3 site/build_bathing.py --no-fetch   # no network: cached rain only

Same rules as build_latest.py: HIGH / ELEVATED / WATCH / LOW from
sewage_risk.assess_spot (overflows within 3 km + rain), never LOW (green)
when a nearby monitor is offline, a feed failed, monitor data is stale or
rain is unavailable. The 4-day outlook is the same experimental rain rule.

Coverage: live overflow monitoring exists for England (9 water companies)
and Scotland only. Welsh and Northern Irish sites have no live data yet, so
they are never shown green: their level is UNKNOWN unless heavy rain (or a
monitored English overflow nearby) raises it.

Rain budget: sites share rain by grid cell (the same ~11 x 10 km cells as
analysis/rain.py: ~310 cells for 660 sites). Each cell is fetched at most
every REFRESH_H hours (~2,500 Open-Meteo calls a day, ~75k a month) and kept
in an uncommitted cache (site/.cache/) between hourly runs; cached rain older
than MAX_AGE_H hours is not used. Standard library only. A failure here never
affects the logger or latest.json.
"""

import datetime as dt
import json
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT / "analysis"))
import sewage_risk as sr  # noqa: E402
import build_latest as bl  # noqa: E402
from rain import cell_of, cell_centre  # noqa: E402

SITES_CSV = ROOT / "spots" / "bathing_waters.csv"
OUT = HERE / "data" / "bathing.json"
CACHE = HERE / ".cache" / "bathing_rain.json"
REFRESH_H = 3          # refetch a cell's rain once it is this old
MAX_AGE_H = 6          # never use cached rain older than this
BATCH = 50             # locations per Open-Meteo request
PAUSE_S = 3            # between requests (free tier: 600 calls a minute)
LIVE_NATIONS = {"England", "Scotland"}
NO_LIVE = {
    "Wales": "Welsh Water and Hafren Dyfrdwy",
    "Northern Ireland": "NI Water",
}
SOURCES = bl.SOURCES + [
    "Bathing water list: Environment Agency, Natural Resources Wales, SEPA and DAERA "
    "(Open Government Licence)."]


# --------------------------------------------------------------------------
# Sites and overflows
# --------------------------------------------------------------------------

def load_sites(rows):
    out = []
    for r in rows:
        try:
            lat, lon = float(r["lat"]), float(r["lon"])
        except (TypeError, ValueError, KeyError):
            continue
        out.append({"id": r["id"], "name": r["name"], "nation": r["nation"], "type": r.get("type") or "",
                    "lat": lat, "lon": lon, "cell": cell_of(lat, lon)})
    return out


def index_overflows(overflows, step=0.1):
    """{(lat_i, lon_i): [overflow]} on a 0.1 deg grid; 3 x 3 neighbours cover > 3 km."""
    grid = {}
    for o in overflows:
        grid.setdefault((int(o["lat"] // step), int(o["lon"] // step)), []).append(o)
    return grid


def near(grid, lat, lon, step=0.1):
    i, j = int(lat // step), int(lon // step)
    return [o for a in (i - 1, i, i + 1) for b in (j - 1, j, j + 1) for o in grid.get((a, b), [])]


# --------------------------------------------------------------------------
# Rain (shared per cell, cached between hourly runs)
# --------------------------------------------------------------------------

def load_cache(path=CACHE):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}


def save_cache(cache, path=CACHE):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(cache, separators=(",", ":")), encoding="utf-8")
    tmp.replace(path)


def age_h(entry, now):
    try:
        return (now - bl.utc(entry["at"])).total_seconds() / 3600
    except Exception:
        return 999


def refresh(cells, cache, now, fetch=sr.fetch_json, pause=PAUSE_S, log=print):
    """Fetch rain for cells that are missing or older than REFRESH_H, in batches.
    Updates cache in place; a failed batch keeps the old entries, and a rate-limit
    error stops fetching for this hour. Returns (cells fetched, cells failed)."""
    due = sorted(c for c in cells if age_h(cache.get(c, {}), now) >= REFRESH_H)
    ok = failed = 0
    for k in range(0, len(due), BATCH):
        batch = due[k:k + BATCH]
        centres = [cell_centre(c) for c in batch]
        params = {"latitude": ",".join(f"{a:.4f}" for a, _ in centres),
                  "longitude": ",".join(f"{b:.4f}" for _, b in centres),
                  "hourly": "precipitation", "past_days": 2, "forecast_days": bl.OUTLOOK_DAYS + 1,
                  "timezone": "UTC"}
        try:
            try:
                data = fetch(bl.FORECAST_API, params)
            except Exception as e:          # one retry for timeouts and the like, not rate limits
                if "429" in str(e) or "limit" in str(e).lower():
                    raise
                if pause:
                    time.sleep(pause * 3)
                data = fetch(bl.FORECAST_API, params)
            if isinstance(data, dict):
                data = [data]
            if len(data) != len(batch):
                raise RuntimeError(f"rain for {len(data)} locations, expected {len(batch)}")
            for c, d in zip(batch, data):
                h = d["hourly"]
                cache[c] = {"at": now.isoformat(timespec="seconds"), "t0": h["time"][0],
                            "p": h["precipitation"]}
            ok += len(batch)
        except Exception as e:
            log(f"WARNING: rain batch {k // BATCH + 1} failed ({e}); keeping cached rain")
            if "429" in str(e) or "limit" in str(e).lower():
                failed += len(due) - k      # this batch and every later one
                break
            failed += len(batch)
        if k + BATCH < len(due) and pause:
            time.sleep(pause)
    for c in [c for c in cache if age_h(cache[c], now) > MAX_AGE_H or c not in cells]:
        del cache[c]
    return ok, failed


def cell_rain(entry, now):
    """Cache entry -> build_latest.rain_summary dict, or None if unusable."""
    if not entry or age_h(entry, now) > MAX_AGE_H:
        return None
    try:
        t0 = dt.datetime.fromisoformat(entry["t0"])
        times = [(t0 + dt.timedelta(hours=h)).isoformat() for h in range(len(entry["p"]))]
        return bl.rain_summary(times, entry["p"], now)
    except Exception:
        return None


# --------------------------------------------------------------------------
# Sites
# --------------------------------------------------------------------------

def site_entry(s, grid, rain, now, failed, stale_h, links=None, by_id=None):
    live = s["nation"] in LIVE_NATIONS
    cand = near(grid, s["lat"], s["lon"])
    if links and by_id:          # upstream overflows beyond the grid neighbourhood
        seen = {o["id"] for o in cand}
        cand += [by_id[i] for i in links if i in by_id and i not in seen]
    e = bl.spot_entry(s["name"], s["lat"], s["lon"], cand, rain, now, failed, stale_h, links=links)
    level, reasons, outlook = e["level"], e["reasons"], e["outlook"]
    if not live:
        who = NO_LIVE.get(s["nation"], "the local water company")
        reasons = [f"No live overflow monitoring in {s['nation']} yet ({who} data not available)"] + \
                  [r for r in reasons if not r.startswith("No monitored overflows")]
        if level == "LOW":
            level = "UNKNOWN"
        # Overflows may be nearby but unmonitored: let rain alone raise the outlook, never show green.
        outlook = [dict(o, level="UNKNOWN") if o["level"] == "LOW" else o
                   for o in bl.outlook(level, rain, True)]
    nearby = e["nearby"]
    out = {"id": s["id"], "name": s["name"], "nation": s["nation"], "type": s["type"],
           "lat": round(s["lat"], 4), "lon": round(s["lon"], 4), "live": live, "level": level,
           "outlook": [o["level"] for o in outlook],
           "rainDays": [o["rain_mm"] for o in outlook],
           "rain": [e["rain"][k] for k in ("past48", "next24", "next48")] if e["rain"] else None,
           "overflows": len(nearby),
           "upstream": sum(1 for o in nearby if o.get("up")),
           "spilling": [o["id"] for o in nearby if o["status"] == 1],
           "longSpill": [o["id"] for o in nearby if o.get("long")],
           "offline": sum(1 for o in nearby if o["status"] == -1)}
    if not out["longSpill"]:
        del out["longSpill"]
    if not out["upstream"]:
        del out["upstream"]
    if level != "LOW":
        out["reasons"] = reasons
    return out


def build(now, sites, state_rows, runs_rows, cache, upstream=None):
    """upstream: {site id: {overflow_id: (river_km, river)}} (sr.load_upstream); None = 3 km only."""
    overflows = bl.load_overflows(state_rows)
    grid = index_overflows(overflows)
    by_id = {o["id"]: o for o in overflows}
    run_at, failed = bl.last_run(runs_rows)
    age = (now - run_at).total_seconds() / 3600 if run_at else 999
    stale_h = age if age > bl.STALE_H else None
    rains = {}
    entries = []
    for s in sites:
        if s["cell"] not in rains:
            rains[s["cell"]] = cell_rain(cache.get(s["cell"]), now)
        links = None if upstream is None else upstream.get(s["id"], {})
        entries.append(site_entry(s, grid, rains[s["cell"]], now, failed, stale_h, links, by_id))
    today = now.astimezone(bl.LOCAL).date()
    return {
        "generated": now.isoformat(timespec="seconds"),
        "data_as_of": run_at.isoformat(timespec="seconds") if run_at else None,
        "feeds_failed": sorted(failed),
        "radius_km": sr.RADIUS_KM,
        "upstream_rule": bl.UPSTREAM_RULE if upstream is not None else None,
        "days": [(today + dt.timedelta(days=k)).isoformat() for k in range(bl.OUTLOOK_DAYS)],
        "rain_fields": "rain = [past 48 h, next 24 h, next 48 h] mm; rainDays = mm per outlook day "
                       "(shared ~10 km grid cell)",
        "live_nations": sorted(LIVE_NATIONS),
        "outlook_method": (
            "experimental rain rule (10 mm/day: watch, 20 mm/day: elevated, where a nearby overflow "
            "spilled in the last 90 days, or anywhere without live monitoring); not yet validated"),
        "disclaimer": bl.DISCLAIMER,
        "sources": SOURCES,
        "sites": entries,
    }


def write(doc, path=OUT):
    """JSON with one site per line (small git diffs from hour to hour)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    head = {k: v for k, v in doc.items() if k != "sites"}
    dump = lambda x: json.dumps(x, separators=(",", ":"), ensure_ascii=False)
    lines = [dump(s) for s in doc["sites"]]
    text = dump(head)[:-1] + ',"sites":[\n' + ",\n".join(lines) + "\n]}\n"
    tmp = path.with_suffix(".tmp")
    tmp.write_text(text, encoding="utf-8")
    tmp.replace(path)
    return len(text)


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    now = dt.datetime.now(dt.timezone.utc).replace(microsecond=0)
    state = bl.read_csv(bl.DATA / "state.csv")
    sites = load_sites(bl.read_csv(SITES_CSV))
    if not state or not sites:
        print("No data/state.csv or bathing water list; nothing written.", file=sys.stderr)
        return 1
    cache = load_cache()
    if "--no-fetch" not in argv:
        t = time.time()
        ok, bad = refresh({s["cell"] for s in sites}, cache, now)
        print(f"rain: {ok} cells fetched, {bad} failed, {len(cache)} cached ({time.time() - t:.0f} s)")
        save_cache(cache)
    upstream = None
    try:          # river mapping is optional: without it, the 3 km circle only
        upstream = sr.load_upstream()
    except Exception as e:
        print(f"WARNING: upstream mapping not used ({e})", file=sys.stderr)
    doc = build(now, sites, state, bl.read_csv(bl.DATA / "runs.csv"), cache, upstream)
    size = write(doc)
    levels = [s["level"] for s in doc["sites"]]
    print(f"wrote {OUT.relative_to(ROOT)} ({size:,} bytes, {len(levels)} sites): "
          + ", ".join(f"{levels.count(l)} {l}" for l in bl.LEVELS if l in levels))
    return 0


if __name__ == "__main__":
    sys.exit(main())
