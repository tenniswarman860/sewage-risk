#!/usr/bin/env python3
"""
Hourly logger for storm overflow activity across England and Scotland.

Each run:
  1. downloads the current state of every monitored storm overflow from the
     nine English water companies' live feeds (about 14,000 overflows) and
     Scottish Water's near real-time API
  2. compares it with the previous run (data/state.csv)
  3. appends anything that changed (a spill started, stopped, or a new
     overflow appeared) to data/events/YYYY-MM.csv
  4. appends one summary line to data/runs.csv
  5. logs rainfall at the spots in sewage_risk.py to data/rain/YYYY-MM.csv

Only changes are stored, so the history stays small enough to keep in git.
Historical rainfall at any overflow can be fetched afterwards from
Open-Meteo's archive, so it isn't logged here.

Usage:  python3 logger.py            (standard library only)
        python3 logger.py --dry-run  (fetch and print a summary plus sample
                                      rows per feed; writes nothing)
"""

import csv
import datetime as dt
import json
import sys
import time
from pathlib import Path

import sewage_risk as sr

DATA = Path(__file__).with_name("data")
STATE = DATA / "state.csv"
RUNS = DATA / "runs.csv"
STATE_FIELDS = ["company", "id", "status", "status_start", "event_start", "event_end",
                "lat", "lon", "water"]
EVENT_FIELDS = ["run_at", "change"] + STATE_FIELDS
RUN_FIELDS = ["run_at", "feeds_ok", "feeds_failed", "overflows", "spilling", "offline",
              "changes", "seconds"]
RAIN_FIELDS = ["run_at", "spot", "past48_mm", "next24_mm", "next48_mm"]


# A feed returning fewer than this share of its last known overflows is
# treated as a failed (partial) response for that hour.
SHRINK_LIMIT = 0.9
# An overflow missing from a working feed is kept as unknown (status -1) until it
# has been unknown this long, then dropped (most likely decommissioned).
MISSING_DROP_DAYS = 7


def _parse_time(text):
    try:
        d = dt.datetime.fromisoformat(text)
    except (TypeError, ValueError):
        return None
    return d.replace(tzinfo=dt.timezone.utc) if d.tzinfo is None else d


def iso(d):
    return d.isoformat(timespec="seconds") if d else ""


def fetch_company(company, layer_url):
    """All overflows from one feed, following the feed's page size."""
    meta = sr.fetch_json(layer_url, {"f": "json"})
    if "error" in meta:
        raise RuntimeError(meta["error"])
    oid = meta.get("objectIdField") or "OBJECTID"
    page = int(meta.get("maxRecordCount") or 1000)
    rows, offset = [], 0
    while True:
        data = sr.fetch_json(layer_url + "/query", {
            "f": "json", "where": "1=1", "outFields": "*", "returnGeometry": "false",
            "orderByFields": oid, "resultOffset": offset, "resultRecordCount": page,
        }, timeout=60)
        if "error" in data:
            raise RuntimeError(data["error"])
        feats = data.get("features", [])
        for f in feats:
            a = {k[:1].upper() + k[1:]: v for k, v in f["attributes"].items()}
            if not a.get("Id"):
                continue
            rows.append({
                "company": company,
                "id": str(a["Id"]),
                "status": "" if a.get("Status") is None else str(a["Status"]),
                "status_start": iso(sr.ms_to_dt(a.get("StatusStart"))),
                "event_start": iso(sr.ms_to_dt(a.get("LatestEventStart"))),
                "event_end": iso(sr.ms_to_dt(a.get("LatestEventEnd"))),
                "lat": "" if a.get("Latitude") is None else round(float(a["Latitude"]), 6),
                "lon": "" if a.get("Longitude") is None else round(float(a["Longitude"]), 6),
                "water": (a.get("ReceivingWaterCourse") or "").strip().title(),
            })
        # Keep paging until an empty page: some servers return fewer rows than
        # maxRecordCount per page without flagging exceededTransferLimit
        # (Yorkshire Water once returned exactly 1,000 of 2,177).
        if not feats:
            break
        offset += len(feats)
    return rows


# --------------------------------------------------------------------------
# Scottish Water (near real-time API, open licence, no key, times in UTC)
# https://www.scottishwater.co.uk/Help-and-Resources/Open-Data/Overflow-Map-Data
# --------------------------------------------------------------------------
SCOTTISH_WATER_URL = "https://api.scottish-water.co.uk/overflow-event-monitoring/v1/near-real-time"
# OVERFLOW_STATUS_ID -> our status ("1" spilling, "0" not, "-1" offline/unknown).
# The docs say 3 = overflowing, but the live data (Dec 2026) uses 13 ("OF - Overflowing").
SCOTTISH_STATUS = {"3": "1", "13": "1", "14": "0", "15": "0", "16": "-1"}


def scottish_status(status_id, description):
    if status_id in SCOTTISH_STATUS:
        return SCOTTISH_STATUS[status_id]
    d = str(description or "").lower()   # unknown code: fall back on the wording
    if "no data" in d:
        return "-1"
    if "recent" in d or "no overflow" in d:
        return "0"
    if "overflowing" in d:
        return "1"
    return "-1"
_DT_FORMATS = ("%Y-%m-%dT%H:%M:%S", "%Y-%m-%dT%H:%M", "%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M",
               "%d/%m/%Y %H:%M:%S", "%d/%m/%Y %H:%M", "%Y-%m-%d")


def parse_utc(value):
    """Datetime from an ISO-ish string or epoch number (UTC); None if blank or unreadable."""
    if value in (None, "", 0):
        return None
    if isinstance(value, (int, float)):
        return sr.ms_to_dt(value if value > 1e11 else value * 1000)
    text = str(value).strip()
    if not text or text.lower() in ("null", "none"):
        return None
    try:
        d = dt.datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        d = None
        core = text.split(".")[0].rstrip("Z")
        for fmt in _DT_FORMATS:
            try:
                d = dt.datetime.strptime(core, fmt)
                break
            except ValueError:
                pass
        if d is None:
            return None
    if d.tzinfo is None:
        d = d.replace(tzinfo=dt.timezone.utc)
    return d.astimezone(dt.timezone.utc).replace(microsecond=0)


def _records(data):
    """The list of overflow records, whatever wrapper the API uses."""
    if isinstance(data, list):
        return data
    if isinstance(data, dict):
        for key in ("results", "data", "items", "value", "features"):
            if key in data:
                inner = data[key]
                if isinstance(inner, dict):
                    return _records(inner) if any(k in inner for k in ("results", "data", "items")) else [inner]
                return _records(inner)
        if "ASSET_ID" in data:
            return [data]
    raise RuntimeError(f"unexpected Scottish Water response: {str(data)[:200]}")


def _num(value):
    try:
        return round(float(value), 6)
    except (TypeError, ValueError):
        return ""


# Staleness (found 20 Dec 2026: the ArcGIS copy stopped updating on 18 Dec 21:00
# and kept serving the same statuses). A stale status is unknown, never green.
SCOTTISH_FEED_STALE_H = 6     # newest publish time across the whole feed
SCOTTISH_DEVICE_STALE_H = 48  # one monitor's last transmission


def scottish_freshness(recs):
    """Newest feed publish time (LAST_TRANSMITTED_DATETIME) across records, or None."""
    times = [parse_utc(r.get("LAST_TRANSMITTED_DATETIME")) for r in recs]
    times = [t for t in times if t]
    return max(times) if times else None


def parse_scottish(data, company="Scottish Water", now=None):
    now = now or dt.datetime.now(dt.timezone.utc)
    recs = []
    for rec in _records(data):
        if isinstance(rec, dict) and "attributes" in rec:   # just in case it is ever GeoJSON-ish
            rec = rec["attributes"]
        if not isinstance(rec, dict):
            continue
        a = {str(k).upper(): v for k, v in rec.items()}
        if a.get("ASSET_ID") in (None, ""):
            continue
        recs.append(a)
    # an asset can in principle have more than one monitored outlet
    counts = {}
    for a in recs:
        counts[str(a["ASSET_ID"])] = counts.get(str(a["ASSET_ID"]), 0) + 1
    published = scottish_freshness(recs)
    feed_stale = published is not None and (now - published).total_seconds() > SCOTTISH_FEED_STALE_H * 3600
    if feed_stale:
        print(f"WARNING: {company} feed last published {iso(published)}; "
              "treating every status as unknown", file=sys.stderr)
    rows = []
    for a in recs:
        rid = str(a["ASSET_ID"]).strip()
        if counts[rid] > 1:
            point = str(a.get("SW_UNIQUE_MEASUREMENT_POINT_DESCRIPTION") or a.get("LICENCE_NUMBER") or "").strip()
            rid = f"{rid}|{point}"
        status_id = a.get("OVERFLOW_STATUS_ID")
        status_id = "" if status_id is None else str(status_id).split(".")[0]
        start = parse_utc(a.get("OVERFLOW_START_DATETIME"))
        end = parse_utc(a.get("OVERFLOW_END_DATETIME"))
        status = scottish_status(status_id, a.get("OVERFLOW_STATUS_DESCRIPTION"))
        seen = parse_utc(a.get("DEVICE_LAST_TRANSMITTED_DATETIME")) or parse_utc(a.get("LAST_TRANSMITTED_DATETIME"))
        device_stale = seen is not None and (now - seen).total_seconds() > SCOTTISH_DEVICE_STALE_H * 3600
        # no explicit "status since"; best available is the spill start/end
        status_start = start if status == "1" else end
        event_end = iso(end) if status != "1" else ""   # spill times follow the raw status
        if feed_stale or device_stale:
            status = "-1"
            status_start = seen or published   # "unknown since" = last time we heard from it
        rows.append({
            "company": company,
            "id": rid,
            "status": status,
            "status_start": iso(status_start),
            "event_start": iso(start),
            "event_end": event_end,
            "lat": _num(a.get("DISCHARGE_OVERFLOW_LOCATION_LATITUDE")),
            "lon": _num(a.get("DISCHARGE_OVERFLOW_LOCATION_LONGITUDE")),
            "water": str(a.get("RECEIVING_WATER") or "").strip().title(),
        })
    return rows


# Fallback: the same data as an ArcGIS feature service, listed on data.gov.uk
# ("Scottish Water Overflow Map Data", Open Government Licence).
SCOTTISH_WATER_ARCGIS = ("https://services3.arcgis.com/SClJFeTjrkPbtMzT/arcgis/rest/services/"
                         "Scottish_Water_Overflow_Map_Data/FeatureServer")


def arcgis_attributes(service_url):
    """Every feature's attributes from the first layer of an ArcGIS feature service."""
    svc = sr.fetch_json(service_url, {"f": "json"})
    if "error" in svc:
        raise RuntimeError(svc["error"])
    layers = svc.get("layers") or [{"id": 0}]
    layer_url = f"{service_url}/{layers[0]['id']}"
    meta = sr.fetch_json(layer_url, {"f": "json"})
    if "error" in meta:
        raise RuntimeError(meta["error"])
    oid = meta.get("objectIdField") or "OBJECTID"
    page = int(meta.get("maxRecordCount") or 1000)
    out, offset = [], 0
    while True:
        data = sr.fetch_json(layer_url + "/query", {
            "f": "json", "where": "1=1", "outFields": "*", "returnGeometry": "false",
            "orderByFields": oid, "resultOffset": offset, "resultRecordCount": page,
        }, timeout=60)
        if "error" in data:
            raise RuntimeError(data["error"])
        feats = data.get("features", [])
        out.extend(f.get("attributes", {}) for f in feats)
        if not feats:   # page until empty (see fetch_company)
            break
        offset += len(feats)
    return out


def _checked(rows, data, source):
    if not rows:
        recs = _records(data) if not isinstance(data, list) else data
        keys = sorted(recs[0].keys())[:40] if recs and isinstance(recs[0], dict) else []
        raise RuntimeError(f"{source}: no usable overflows; fields seen: {keys}")
    return rows


def fetch_scottish(company="Scottish Water"):
    try:
        data = sr.fetch_json(SCOTTISH_WATER_URL, timeout=90)
        return _checked(parse_scottish(data, company), data, "API")
    except Exception as e:
        print(f"WARNING: Scottish Water API failed ({e}); trying ArcGIS service", file=sys.stderr)
    attrs = arcgis_attributes(SCOTTISH_WATER_ARCGIS)
    return _checked(parse_scottish(attrs, company), attrs, "ArcGIS")


# England's feeds (ArcGIS) plus adapters for feeds with their own format.
def all_feeds():
    feeds = {c: (lambda c=c, u=u: fetch_company(c, u)) for c, u in sr.FEEDS.items()}
    feeds["Scottish Water"] = fetch_scottish
    return feeds


def read_csv(path):
    if not path.exists():
        return []
    with path.open(newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def append_csv(path, fields, rows):
    if not rows:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    new = not path.exists()
    with path.open("a", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=fields)
        if new:
            w.writeheader()
        w.writerows(rows)


def classify(old, new):
    if old is None:
        return "new"
    if old["status"] != new["status"]:
        if old["status"] == "-1" and new["status"] == "0":
            return "back_online"   # before 20 Dec 2026 these were logged as spill_stop
        return {"1": "spill_start", "0": "spill_stop", "-1": "offline"}.get(new["status"], "status")
    if (old["event_start"], old["event_end"]) != (new["event_start"], new["event_end"]):
        return "event_update"   # a whole spill happened between two runs
    return None


def dry_run():
    """Fetch every feed and print what would be logged, without writing anything."""
    for name, get in (("API", lambda: _records(sr.fetch_json(SCOTTISH_WATER_URL, timeout=90))),
                      ("ArcGIS", lambda: arcgis_attributes(SCOTTISH_WATER_ARCGIS))):
        try:
            recs = get()
            codes = {}
            for r in recs:
                k = f"{r.get('OVERFLOW_STATUS_ID')} {r.get('OVERFLOW_STATUS_DESCRIPTION')}"
                codes[k] = codes.get(k, 0) + 1
            print(f"Scottish Water {name} raw: {len(recs)} records; status codes: {codes}; "
                  f"last published {iso(scottish_freshness([{str(k).upper(): v for k, v in r.items()} for r in recs]))}")
            print("   first:", json.dumps(recs[0], default=str)[:1500] if recs else None)
        except Exception as e:
            print(f"Scottish Water {name} raw: FAILED {type(e).__name__}: {e}")
    for company, fetch in all_feeds().items():
        try:
            rows = fetch()
            st = [r["status"] for r in rows]
            print(f"{company}: {len(rows)} overflows, {st.count('1')} spilling, "
                  f"{st.count('-1')} offline, {sum(1 for r in rows if r['lat'] == '')} without location")
            for r in rows[:3]:
                print("   ", json.dumps(r))
        except Exception as e:
            print(f"{company}: FAILED {type(e).__name__}: {e}")


def main():
    if "--dry-run" in sys.argv:
        return dry_run()
    t0 = time.time()
    now = dt.datetime.now(dt.timezone.utc).replace(microsecond=0)
    stamp = iso(now)
    old = {(r["company"], r["id"]): r for r in read_csv(STATE)}

    known_counts = {}
    for key in old:
        known_counts[key[0]] = known_counts.get(key[0], 0) + 1

    current, ok, failed = {}, [], []
    for company, fetch in all_feeds().items():
        try:
            rows = fetch()
            if len({r["id"] for r in rows}) < len(rows):
                # Repeated ids: the feed changed while we paged through it, so some
                # overflows came twice and others were skipped. Try once more.
                print(f"WARNING: {company} returned repeated overflow ids; fetching again", file=sys.stderr)
                rows = fetch()
            rows = list({r["id"]: r for r in rows}.values())     # one row per overflow
            before = known_counts.get(company, 0)
            if before and len(rows) < SHRINK_LIMIT * before:
                raise RuntimeError(f"returned only {len(rows)} of {before} known overflows "
                                   "(partial or inconsistent response?)")
            for r in rows:
                current[(company, r["id"])] = {k: str(v) for k, v in r.items()}
            # Overflows the feed reported before but left out this hour (United
            # Utilities, 1 Jan 2027: 176 of ~2,300): keep them as unknown rather than
            # dropping them, which made them reappear as "new" the next hour.
            for key, r in old.items():
                if key[0] == company and key not in current:
                    since = _parse_time(r["status_start"]) if r["status"] == "-1" else None
                    if since and now - since > dt.timedelta(days=MISSING_DROP_DAYS):
                        continue      # unknown for a week and gone from the feed: decommissioned
                    current[key] = {**r, "status": "-1", "status_start": r["status_start"] if since else stamp}
            ok.append(company)
        except Exception as e:
            failed.append(company)
            print(f"WARNING: {company} feed failed: {e}", file=sys.stderr)
            # keep last known state so a bad hour doesn't look like changes
            for key, r in old.items():
                if key[0] == company:
                    current[key] = r

    if not ok:
        sys.exit("All feeds failed; nothing logged.")

    events = []
    known = {key[0] for key in old}   # companies seen before
    for key, r in current.items():
        if key[0] not in ok:
            continue
        change = classify(old.get(key), r)
        # a company's first run (or the very first run): no flood of "new"
        if change and not (change == "new" and key[0] not in known):
            events.append({"run_at": stamp, "change": change, **r})
    append_csv(DATA / "events" / f"{now:%Y-%m}.csv", EVENT_FIELDS, events)

    DATA.mkdir(exist_ok=True)
    with STATE.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=STATE_FIELDS)
        w.writeheader()
        for key in sorted(current):
            w.writerow({k: current[key].get(k, "") for k in STATE_FIELDS})

    rain_rows = []
    for spot, (lat, lon) in sr.SPOTS.items():
        try:
            r = sr.fetch_rain(lat, lon)
            rain_rows.append({"run_at": stamp, "spot": spot, "past48_mm": r["past48"],
                              "next24_mm": r["next24"], "next48_mm": r["next48"]})
        except Exception as e:
            print(f"WARNING: rain for {spot} failed: {e}", file=sys.stderr)
    append_csv(DATA / "rain" / f"{now:%Y-%m}.csv", RAIN_FIELDS, rain_rows)

    statuses = [r["status"] for r in current.values()]
    summary = {"run_at": stamp, "feeds_ok": len(ok), "feeds_failed": ";".join(failed),
               "overflows": len(current), "spilling": statuses.count("1"),
               "offline": statuses.count("-1"), "changes": len(events),
               "seconds": round(time.time() - t0)}
    append_csv(RUNS, RUN_FIELDS, [summary])
    print(json.dumps(summary))


if __name__ == "__main__":
    main()
