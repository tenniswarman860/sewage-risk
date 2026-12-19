#!/usr/bin/env python3
"""
Hourly logger for storm overflow activity across England.

Each run:
  1. downloads the current state of every monitored storm overflow from the
     nine English water companies' live feeds (about 14,000 overflows)
  2. compares it with the previous run (data/state.csv)
  3. appends anything that changed (a spill started, stopped, or a new
     overflow appeared) to data/events/YYYY-MM.csv
  4. appends one summary line to data/runs.csv
  5. logs rainfall at the spots in sewage_risk.py to data/rain/YYYY-MM.csv

Only changes are stored, so the history stays small enough to keep in git.
Historical rainfall at any overflow can be fetched afterwards from
Open-Meteo's archive, so it isn't logged here.

Usage:  python3 logger.py            (standard library only)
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
        if len(feats) < page and not data.get("exceededTransferLimit"):
            break
        offset += len(feats)
        if not feats:
            break
    return rows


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
        return {"1": "spill_start", "0": "spill_stop", "-1": "offline"}.get(new["status"], "status")
    if (old["event_start"], old["event_end"]) != (new["event_start"], new["event_end"]):
        return "event_update"   # a whole spill happened between two runs
    return None


def main():
    t0 = time.time()
    now = dt.datetime.now(dt.timezone.utc).replace(microsecond=0)
    stamp = iso(now)
    old = {(r["company"], r["id"]): r for r in read_csv(STATE)}

    current, ok, failed = {}, [], []
    for company, url in sr.FEEDS.items():
        try:
            for r in fetch_company(company, url):
                current[(company, r["id"])] = {k: str(v) for k, v in r.items()}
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
    for key, r in current.items():
        if key[0] not in ok:
            continue
        change = classify(old.get(key), r)
        if change and not (change == "new" and not old):   # first run: no flood of "new"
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
