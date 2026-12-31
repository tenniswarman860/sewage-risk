#!/usr/bin/env python3
"""
Write site/data/latest.json: the current risk picture for every spot, for the
website. Runs after each hourly logger run (.github/workflows/log.yml).

    python3 site/build_latest.py              # fetch rain, write the file
    python3 site/build_latest.py --no-fetch   # no network: rain from the last logger row only

Reads data/state.csv and data/runs.csv (written by logger.py) and fetches
spot rainfall (past 48 h, next 3 days) from Open-Meteo in one request.
Standard library only. A failure here never affects the logger itself.

Levels: HIGH / ELEVATED / WATCH / LOW from sewage_risk.assess_spot, plus
UNKNOWN: a spot is never shown as LOW (green) when a nearby monitor is
offline, its company's feed failed, the monitor data is stale, or rain
is unavailable.

The "outlook" per spot (today + next 3 days) is an experimental rain rule,
not yet the validated forecast model (roadmap item 2): rain that day of
10 mm or more -> WATCH, 20 mm or more -> ELEVATED, if an overflow within
3 km has spilled in the last 90 days. Today's outlook also includes the live
level. Every level stays a risk guide, not a water quality test.
"""

import csv
import datetime as dt
import json
import sys
import urllib.parse
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import sewage_risk as sr  # noqa: E402

try:
    from zoneinfo import ZoneInfo
    LOCAL = ZoneInfo("Europe/London")
except Exception:          # no tz database: fall back to UTC days
    LOCAL = dt.timezone.utc

DATA = ROOT / "data"
OUT = Path(__file__).resolve().parent / "data" / "latest.json"
FORECAST_API = "https://api.open-meteo.com/v1/forecast"
STALE_H = 3               # monitor data older than this: every spot UNKNOWN
AREA_KM = 10              # overflows this close to any spot go in "overflows" (for the map)
OUTLOOK_DAYS = 4          # today + 3 days
LEVELS = ["UNKNOWN"] + sr.LEVELS
SOURCES = [
    "Storm overflow status: water company feeds via the National Storm Overflow Hub (England) "
    "and Scottish Water (Open Government Licence).",
    "Rainfall: Open-Meteo (open-meteo.com), CC BY 4.0, non-commercial use.",
    "Rivers: OS Open Rivers, contains OS data © Crown copyright and database right (Open Government Licence).",
]
UPSTREAM_RULE = (f"Overflows within {sr.RADIUS_KM:g} km, plus overflows on rivers and harbour channels "
                 f"flowing to the spot (up to 20 km along the water; OS Open Rivers). An upstream spill "
                 f"counts as high within {sr.UPSTREAM_HIGH_KM:g} km, elevated further up.")
DISCLAIMER = ("A risk guide based on storm overflow monitors and rainfall, not a water quality test "
              "or a safety guarantee. Offline or missing monitors show as unknown.")


def utc(s):
    if not s:
        return None
    d = dt.datetime.fromisoformat(s)
    return d if d.tzinfo else d.replace(tzinfo=dt.timezone.utc)


def read_csv(path):
    if not path.exists():
        return []
    with path.open(newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def load_overflows(state_rows):
    """data/state.csv rows -> the overflow dicts sewage_risk.assess_spot expects."""
    out = []
    for r in state_rows:
        try:
            lat, lon = float(r["lat"]), float(r["lon"])
            status = int(r["status"])
        except (TypeError, ValueError):
            continue
        out.append({"id": r["id"], "company": r["company"], "status": status,
                    "status_start": utc(r.get("status_start")), "event_start": utc(r.get("event_start")),
                    "event_end": utc(r.get("event_end")), "lat": lat, "lon": lon,
                    "water": (r.get("water") or "").strip()})
    return out


def last_run(runs_rows):
    """(time of the last logger run, set of companies whose feed failed in it)."""
    if not runs_rows:
        return None, set()
    r = runs_rows[-1]
    return utc(r["run_at"]), {c for c in (r.get("feeds_failed") or "").split(";") if c}


# --------------------------------------------------------------------------
# Rain
# --------------------------------------------------------------------------

def fetch_rain_all(spots, now, fetch=sr.fetch_json):
    """{spot: {"past48", "next24", "next48", "hourly": [96], "days": [(date, mm)]}}
    from one Open-Meteo request for all spots. Raises on failure."""
    names = list(spots)
    data = fetch(FORECAST_API, {
        "latitude": ",".join(f"{spots[n][0]:.4f}" for n in names),
        "longitude": ",".join(f"{spots[n][1]:.4f}" for n in names),
        "hourly": "precipitation", "past_days": 2, "forecast_days": OUTLOOK_DAYS + 1,
        "timezone": "UTC"})
    if isinstance(data, dict):
        data = [data]
    if len(data) != len(names):
        raise RuntimeError(f"rain for {len(data)} locations, expected {len(names)}")
    return {n: rain_summary(d["hourly"]["time"], d["hourly"]["precipitation"], now)
            for n, d in zip(names, data)}


def num(v):
    """Round to 0.1 mm; whole numbers as ints (keeps the file small)."""
    v = round(v, 1)
    return int(v) if v == int(v) else v


def rain_summary(times, values, now):
    hour0 = now.replace(minute=0, second=0, microsecond=0)
    series = {}
    for t, v in zip(times, values):
        series[dt.datetime.fromisoformat(t).replace(tzinfo=dt.timezone.utc)] = v
    hourly = [series.get(hour0 + dt.timedelta(hours=h)) for h in range(-48, 48)]
    if any(v is None for v in hourly):
        raise RuntimeError("rain series has gaps")
    hourly = [num(v) for v in hourly]
    total = lambda a, b: num(sum(hourly[48 + a:48 + b]))
    today = now.astimezone(LOCAL).date()
    days = []
    for k in range(OUTLOOK_DAYS):
        d = today + dt.timedelta(days=k)
        vals = [v for t, v in series.items() if t.astimezone(LOCAL).date() == d]
        days.append((d, num(sum(v for v in vals if v is not None))
                     if len(vals) >= 23 and None not in vals else None))
    return {"past48": total(-48, 0), "next24": total(0, 24), "next48": total(0, 48),
            "hourly": hourly, "days": days}


def logged_rain(rain_rows, now, max_age_h=2):
    """Fallback: rain totals from the logger's last row per spot (no hourly)."""
    out = {}
    for r in rain_rows:
        when = utc(r["run_at"])
        if when and (now - when).total_seconds() <= max_age_h * 3600:
            out[r["spot"]] = {"past48": float(r["past48_mm"]), "next24": float(r["next24_mm"]),
                              "next48": float(r["next48_mm"]), "hourly": None, "days": None}
    return out


def reuse_days(rains, prev_doc, now, max_age_h=6):
    """When the live fetch failed, the logger's rain rows have no daily split, so the
    4-day outlook would vanish. Reuse the previous file's daily forecast rain (today
    onwards) if that file is under max_age_h old. Returns the reused file's time or None."""
    if not prev_doc or not rains:
        return None
    when = utc(prev_doc.get("rain_days_from") or prev_doc.get("generated"))   # never chain past max_age_h
    if not when or not 0 <= (now - when).total_seconds() <= max_age_h * 3600:
        return None
    today = now.astimezone(LOCAL).date().isoformat()
    used = False
    for spot in prev_doc.get("spots", []):
        r = rains.get(spot.get("name"))
        if not r or r.get("days"):
            continue
        days = [(dt.date.fromisoformat(o["date"]), o.get("rain_mm")) for o in spot.get("outlook", [])
                if o.get("date", "") >= today]
        if days and days[0][0].isoformat() == today:
            r["days"] = days
            used = True
    return when if used else None


# --------------------------------------------------------------------------
# Spill history (the "Spill history" chart per spot)
# --------------------------------------------------------------------------

HISTORY_DAYS = 30         # days shown in the chart (today included)


def load_spill_inputs(spots, state_rows, now, data=DATA, days=HISTORY_DAYS, links=None):
    """(runs, events, state) for analysis/spills.build, cut down to the overflows
    within RADIUS_KM of any spot (or upstream of one, per links) and the monthly
    event files the window needs."""
    linked = {i for e in (links or {}).values() for i in e}
    near = {(r["company"], r["id"]) for r in state_rows
            if r["id"] in linked or _near_any(r, spots)}
    first_month = (now - dt.timedelta(days=days + 31)).strftime("%Y-%m")
    events = []
    for f in sorted((data / "events").glob("*.csv")):
        if f.stem >= first_month:
            events.extend(r for r in read_csv(f) if (r["company"], r["id"]) in near)
    events.sort(key=lambda r: r["run_at"])
    state = [r for r in state_rows if (r["company"], r["id"]) in near]
    return read_csv(data / "runs.csv"), events, state


def _near_any(r, spots):
    try:
        lat, lon = float(r["lat"]), float(r["lon"])
    except (TypeError, ValueError):
        return False
    return any(sr.distance_km(a, b, lat, lon) <= sr.RADIUS_KM for a, b in spots.values())


def _merge(iv):
    out = []
    for a, b in sorted(iv):
        if out and a <= out[-1][1]:
            out[-1][1] = max(out[-1][1], b)
        else:
            out.append([a, b])
    return out


def history_rain(spots, bounds, data=DATA, max_km=15):
    """{spot: [observed rain mm per day, or None]} from data/rain_history (analysis/rain.py):
    the spot's ~10 km cell, or the nearest saved cell within max_km. None = no saved
    rain for that day yet (or the fetch failed): unknown, never dry."""
    folder = data / "rain_history"
    cells = {}
    for r in read_csv(folder / "cells.csv"):
        try:
            cells[r["cell"]] = (float(r["lat"]), float(r["lon"]))
        except (KeyError, TypeError, ValueError):
            pass
    pick = {}
    for name, (lat, lon) in spots.items():
        near = min(((sr.distance_km(lat, lon, a, b), c) for c, (a, b) in cells.items()), default=None)
        pick[name] = near[1] if near and near[0] <= max_km else None
    want = {c for c in pick.values() if c}
    hours = {}            # (cell, utc hour) -> mm, or None when the fetch failed
    have = set()          # UTC dates with a saved file
    first = bounds[0][0].date() - dt.timedelta(days=1) if bounds else None
    for f in sorted(folder.glob("????-??-??.csv")):
        try:
            day = dt.date.fromisoformat(f.stem)
        except ValueError:
            continue
        if first and day < first:
            continue
        have.add(day)
        for r in read_csv(f):
            if r.get("var") != "obs" or r.get("cell") not in want:
                continue
            for h in range(24):
                v = r.get(f"h{h:02d}", "")
                t0 = dt.datetime(day.year, day.month, day.day, h, tzinfo=dt.timezone.utc)
                hours[(r["cell"], t0)] = int(v) / 10 if v not in ("", None) else None
    out = {}
    for name in spots:
        c, row = pick[name], []
        for a, b in bounds:
            ts = [a + dt.timedelta(hours=k) for k in range(int((b - a).total_seconds() // 3600))]
            if not c or not ts or len(ts) < 23 or any(t.date() not in have for t in ts):
                row.append(None)
                continue
            vals = [hours.get((c, t), 0.0) for t in ts]    # missing row in a saved day = dry
            row.append(None if None in vals else num(sum(vals)))
        out[name] = row
    return out


def spill_history(spots, runs_rows, events, state_rows, now, days=HISTORY_DAYS, data=DATA, links=None):
    """{"days": [date, ...], "spots": {name: {"days": [[n, h, off] or None], "rain": [mm or None],
    "long": bool}}}

    Per local (UK) day: n = overflows within RADIUS_KM (or upstream, per links) that spilled that day,
    h = hours with at least one of them spilling (0-24), off = 1 if a nearby
    monitor was offline at some point that day. None = before logging began.
    rain = observed rain that day from the rain history (None = not saved yet).
    Spill times are the water companies' own (via analysis/spills.py)."""
    sys.path.insert(0, str(ROOT / "analysis"))
    import spills as sp
    spills, offline = sp.build(runs_rows, events, state_rows)
    first_run = utc(runs_rows[0]["run_at"]) if runs_rows else None
    last = utc(runs_rows[-1]["run_at"]) if runs_rows else now
    today = now.astimezone(LOCAL).date()
    dates = [today - dt.timedelta(days=k) for k in range(days - 1, -1, -1)]
    bounds = []
    for d in dates:
        a = dt.datetime(d.year, d.month, d.day, tzinfo=LOCAL).astimezone(dt.timezone.utc)
        b = (dt.datetime(d.year, d.month, d.day, tzinfo=LOCAL) + dt.timedelta(days=1)).astimezone(dt.timezone.utc)
        bounds.append((a, min(b, now)))
    try:
        rain = history_rain(spots, bounds, data)
    except Exception as e:      # rain is context only; spills still shown
        print(f"WARNING: rain history not read ({e})", file=sys.stderr)
        rain = {}

    def span(s, end_keys):
        """(start, end); a lost end counts up to the last poll that saw it spilling."""
        a = utc(s["start"])
        b = next((utc(s[k]) for k in end_keys if s.get(k)), None)
        if b is None and s.get("status") == "ongoing":
            b = max(last, now)
        return (a, b) if a and b and b >= a else None

    out = {}
    for name, (lat, lon) in spots.items():
        up = (links or {}).get(name) or {}
        ids = {(r["company"], r["id"]) for r in state_rows if r["id"] in up or _near_any(r, {name: (lat, lon)})}
        sp_iv = []
        for s in spills:
            key = (s["company"], s["id"])
            iv = span(s, ("end", "end_min")) if key in ids else None
            if iv:
                sp_iv.append((iv, s["flag"] == "long", key))
        off_iv = [(utc(o["start"]), utc(o["end"]) or now) for o in offline
                  if (o["company"], o["id"]) in ids and o["start"]]
        row, long_used = [], False
        for (a, b) in bounds:
            if first_run is None or b <= first_run:
                row.append(None)
                continue
            hit = [(max(x, a), min(y, b), oid, lg) for (x, y), lg, oid in sp_iv if x < b and y > a]
            secs = sum((y - x).total_seconds() for x, y in _merge([(x, y) for x, y, _, _ in hit]))
            off = int(any(x < b and y > a for x, y in off_iv))
            long_used = long_used or any(lg for *_, lg in hit)
            row.append([len({oid for _, _, oid, _ in hit}), num(secs / 3600), off])
        out[name] = {"days": row, "rain": rain.get(name) or [None] * len(bounds), "long": long_used}
    return {"days": [d.isoformat() for d in dates], "spots": out}


# --------------------------------------------------------------------------
# Spots
# --------------------------------------------------------------------------

def outlook(level_now, rain, spilled_lately):
    """[{date, rain_mm, level}] for today + 3 days (experimental rain rule)."""
    if not rain or not rain.get("days"):
        return []
    out = []
    for k, (d, mm) in enumerate(rain["days"]):
        if mm is None:
            lvl = "UNKNOWN"
        elif spilled_lately and mm >= sr.RAIN_ELEVATED_MM:
            lvl = "ELEVATED"
        elif spilled_lately and mm >= sr.RAIN_WATCH_MM:
            lvl = "WATCH"
        else:
            lvl = "LOW"
        if k == 0 and (LEVELS.index(level_now) > LEVELS.index(lvl)
                       or (level_now == "UNKNOWN" and lvl == "LOW")):
            lvl = level_now       # today is at least the live level; never green if live is unknown
        out.append({"date": d.isoformat(), "rain_mm": mm, "level": lvl})
    return out


def spot_links(spots, path=None, custom=ROOT / "spots" / "custom.csv"):
    """{spot name: {overflow_id: (river_km, river)}} for Will's spots, via spots/custom.csv ids.
    None (plain 3 km circle) if the river mapping or the id list is missing."""
    up = sr.load_upstream(path) if path else sr.load_upstream()
    ids = {r["name"]: r["id"] for r in read_csv(custom)}
    if up is None or not ids:
        return None
    return {n: up.get(ids.get(n), {}) for n in spots}


def spot_entry(name, lat, lon, overflows, rain, now, failed, stale_h, links=None):
    rain_core = {k: rain[k] for k in ("past48", "next24", "next48")} if rain else None
    r = sr.assess_spot(name, lat, lon, overflows, rain_core, sr.RADIUS_KM, now, links=links)
    level, reasons = r["level"], list(r["reasons"])
    nearby = r["nearby"]
    unknown_why = []
    if stale_h is not None:
        unknown_why.append(f"Monitor data is {stale_h:.0f} h old, so the current picture is unknown")
    feed_down = sorted({o["company"] for o in nearby if o["company"] in failed})
    if feed_down:
        unknown_why.append(f"{', '.join(feed_down)} data didn't update in the last hour")
    if r["offline"]:
        unknown_why.append("")    # counts, but assess_spot already gives the reason
    if not rain:
        unknown_why.append("Rain data is unavailable right now")
    if stale_h is not None:
        level = "UNKNOWN"
    elif unknown_why and level == "LOW":
        level = "UNKNOWN"
    reasons = [w for w in unknown_why if w] + [w for w in reasons if not (level == "UNKNOWN"
                                                                        and "none spilling" in w)]
    spilled_lately = any(o["event_end"] and sr.hours_ago(o["event_end"], now) <= sr.ACTIVE_LAST_DAYS * 24
                         for o in nearby)
    return {
        "name": name, "lat": round(lat, 5), "lon": round(lon, 5), "level": level, "reasons": reasons,
        "rain": rain_core, "hourly": rain.get("hourly") if rain else None,
        "outlook": outlook(level, rain, spilled_lately),
        "nearby": [compact(o, now, dist=o["dist"]) for o in nearby],
        "upstream_mapped": links is not None,
    }


def ended_h(o, now):
    h = sr.hours_ago(o["event_end"], now)
    return None if h is None or h < 0 else round(h)


def compact(o, now, dist=None):
    c = {"id": o["id"], "company": o["company"], "water": o["water"].title(), "status": o["status"],
         "endedH": ended_h(o, now)}
    if dist is not None:
        c["dist"] = dist
        if o.get("river_km") is not None:
            c["river"], c["riverKm"] = o["river"], o["river_km"]
        if o.get("up"):
            c["up"] = True        # beyond 3 km, but upstream on a river flowing to the spot
    else:
        c["lat"], c["lon"] = round(o["lat"], 5), round(o["lon"], 5)
    if o["status"] == 1 and o["status_start"]:
        c["sinceH"] = round(sr.hours_ago(o["status_start"], now), 1)
        if sr.is_long_spill(o, now):
            c["long"] = True      # "spilling" for weeks: possibly a monitor fault
    return c


def build(now, state_rows, runs_rows, rains, spots=None, history=None, links=None):
    """links: {spot name: {overflow_id: (river_km, river)}} (spot_links); None = 3 km circle only."""
    spots = spots or sr.SPOTS
    overflows = load_overflows(state_rows)
    run_at, failed = last_run(runs_rows)
    age_h = (now - run_at).total_seconds() / 3600 if run_at else 999
    stale_h = age_h if age_h > STALE_H else None
    entries = [spot_entry(n, lat, lon, overflows, rains.get(n), now, failed, stale_h,
                          links=None if links is None else links.get(n, {}))
               for n, (lat, lon) in spots.items()]
    linked = {i for e in (links or {}).values() for i in e}
    area = [o for o in overflows if o["id"] in linked
            or any(sr.distance_km(lat, lon, o["lat"], o["lon"]) <= AREA_KM for lat, lon in spots.values())]
    return {
        "generated": now.isoformat(timespec="seconds"),
        "data_as_of": run_at.isoformat(timespec="seconds") if run_at else None,
        "feeds_failed": sorted(failed),
        "radius_km": sr.RADIUS_KM,
        "upstream_rule": UPSTREAM_RULE if links is not None else None,
        "outlook_method": "experimental rain rule (10 mm/day: watch, 20 mm/day: elevated, "
                          "where a nearby overflow spilled in the last 90 days); not yet validated",
        "disclaimer": DISCLAIMER,
        "sources": SOURCES,
        "spots": entries,
        "history": history,
        "overflows": [compact(o, now) for o in sorted(area, key=lambda o: o["id"])],
    }


def write(doc, path=OUT):
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(doc, separators=(",", ":"), ensure_ascii=False)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(text + "\n", encoding="utf-8")
    tmp.replace(path)
    return len(text)


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    now = dt.datetime.now(dt.timezone.utc).replace(microsecond=0)
    state = read_csv(DATA / "state.csv")
    if not state:
        print("No data/state.csv yet; nothing written.", file=sys.stderr)
        return 1
    runs = read_csv(DATA / "runs.csv")
    rains = {}
    if "--no-fetch" not in argv:
        try:
            rains = fetch_rain_all(sr.SPOTS, now)
        except Exception as e:
            print(f"WARNING: rain fetch failed ({e}); using the logger's last rain row", file=sys.stderr)
    reused = None
    if not rains:
        rain_rows = read_csv(DATA / "rain" / f"{now:%Y-%m}.csv")
        rains = logged_rain(rain_rows, now)
        try:
            reused = reuse_days(rains, json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else None, now)
        except Exception as e:
            print(f"WARNING: previous daily rain not reused ({e})", file=sys.stderr)
    links = None
    try:          # river mapping is optional: without it, the 3 km circle only
        links = spot_links(sr.SPOTS)
    except Exception as e:
        print(f"WARNING: upstream mapping not used ({e})", file=sys.stderr)
    history = None
    try:          # the chart is optional: a failure here never stops the file
        history = spill_history(sr.SPOTS, *load_spill_inputs(sr.SPOTS, state, now, links=links), now,
                                links=links)
        history["upstream"] = links is not None
    except Exception as e:
        print(f"WARNING: spill history not built ({e})", file=sys.stderr)
    doc = build(now, state, runs, rains, history=history, links=links)
    if reused:
        doc["rain_days_from"] = reused.isoformat(timespec="seconds")   # daily rain from an earlier fetch
    size = write(doc)
    levels = [s["level"] for s in doc["spots"]]
    print(f"wrote {OUT.relative_to(ROOT)} ({size:,} bytes): "
          + ", ".join(f"{levels.count(l)} {l}" for l in LEVELS if l in levels))
    return 0


if __name__ == "__main__":
    sys.exit(main())
