#!/usr/bin/env python3
"""
Past hourly rain at every logged storm overflow, for the forecast model.

    python3 analysis/rain.py                 # fill in the last 3 complete days
    python3 analysis/rain.py --days 14       # backfill up to 14 days (max 90)
    python3 analysis/rain.py --days 3 --force   # refetch days already saved
    python3 analysis/rain.py --dry-run       # fetch 2 cells, print, write nothing

Runs daily on GitHub ("Rain history" workflow), because build sessions can't
reach Open-Meteo. Standard library only.

Grid cells
    Overflows are grouped into cells of 0.1 deg latitude x 0.15 deg longitude
    (about 11 x 10 km in England). Each cell's rain is fetched once, at the cell
    centre, and shared by every overflow in it: ~1,500 cells instead of ~16,000
    overflows. Use cell_of(lat, lon) to find an overflow's cell.

What is fetched (Open-Meteo Previous Runs API, "best match" models)
    obs  the best estimate of rain that actually fell each hour: the latest
         model run for that hour (Open-Meteo's precipitation). Model rain, not a
         rain gauge, but it is what a live service would know a few hours on.
    d1   the rain that was forecast for that hour 24 hours earlier
    d2   ... 48 hours earlier
    d3   ... 72 hours earlier
    d1-d3 let the model be scored on forecast rain (how far ahead it works).

Files (data/rain_history/)
    cells.csv          cell, lat, lon (cell centre), overflows (count)
    YYYY-MM-DD.csv     one complete UTC day. Columns: cell, var, h00 ... h23,
                       rain in tenths of a millimetre (integers). To keep files
                       small, rows that are zero all day are left out: a cell
                       missing from a day file had no rain. A row with all 24
                       values blank means the fetch failed (unknown, not dry).
    fetch_log.csv      one row per run: when, days written, cells ok/failed, calls

Budget: ~1 Open-Meteo call per cell per new day (<= 10 variables, <= 2 weeks), so
about 1,500 calls a day and 45,000 a month, inside PLAN.md's 300k cap and the
free tier's 10,000/day and 600/minute limits (requests are paced).
"""

import argparse
import csv
import datetime as dt
import json
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
OUT = DATA / "rain_history"
API = "https://previous-runs-api.open-meteo.com/v1/forecast"

CELL_LAT = 0.1
CELL_LON = 0.15
VARS = {"obs": "precipitation", "d1": "precipitation_previous_day1",
        "d2": "precipitation_previous_day2", "d3": "precipitation_previous_day3"}
HOURS = [f"h{h:02d}" for h in range(24)]
DAY_FIELDS = ["cell", "var"] + HOURS
CELL_FIELDS = ["cell", "lat", "lon", "overflows"]
LOG_FIELDS = ["run_at", "days", "cells", "cells_ok", "cells_failed", "calls", "seconds"]
BATCH = 50            # locations per request (each counts as one call)
PAUSE = 6.0           # seconds between requests: <= 500 calls/minute
MAX_DAYS = 90
DEFAULT_DAYS = 7      # look back a week, so missed runs heal themselves
MAX_BEHIND = 2        # days missing before a blocked run counts as failed
MAX_SECONDS = 40 * 60  # stop fetching and save what we have (job timeout is 60 min)
MAX_FAILED_BATCHES = 3  # batches failing in a row before giving up for this run


# --------------------------------------------------------------------------
# Cells
# --------------------------------------------------------------------------

def cell_of(lat, lon):
    """Grid cell id for a point, e.g. '508_-5' (lat index _ lon index)."""
    return f"{round(float(lat) / CELL_LAT)}_{round(float(lon) / CELL_LON)}"


def cell_centre(cell):
    a, b = cell.split("_")
    return round(int(a) * CELL_LAT, 4), round(int(b) * CELL_LON, 4)


def read_csv(path):
    if not path.exists():
        return []
    with path.open(newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def write_csv(path, fields, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    with tmp.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)
    tmp.replace(path)


def build_cells(state_rows, old_cells=()):
    """Cells from every overflow with coordinates. Cells seen before are kept
    (with 0 overflows if their overflows disappeared) so ids stay stable."""
    counts = {}
    for r in state_rows:
        try:
            lat, lon = float(r["lat"]), float(r["lon"])
        except (KeyError, TypeError, ValueError):
            continue
        if not (49 <= lat <= 61.5 and -9 <= lon <= 2.5):   # UK, roughly
            continue
        c = cell_of(lat, lon)
        counts[c] = counts.get(c, 0) + 1
    for row in old_cells:
        counts.setdefault(row["cell"], 0)
    out = []
    for c in sorted(counts):
        lat, lon = cell_centre(c)
        out.append({"cell": c, "lat": lat, "lon": lon, "overflows": counts[c]})
    return out


# --------------------------------------------------------------------------
# Fetching
# --------------------------------------------------------------------------

def fetch_json(url, params, timeout=60):
    req = urllib.request.Request(url + "?" + urllib.parse.urlencode(params),
                                 headers={"User-Agent": "sewage-risk-research/0.1"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def fetch_batch(cells, past_days, fetch=fetch_json, sleep=time.sleep):
    """Hourly rain for a batch of cells. Returns {cell: {var: {datetime: mm}}}.
    Retries on rate limiting (HTTP 429) and network errors."""
    params = {
        "latitude": ",".join(str(c["lat"]) for c in cells),
        "longitude": ",".join(str(c["lon"]) for c in cells),
        "hourly": ",".join(VARS.values()),
        "past_days": past_days, "forecast_days": 1,
        "timezone": "UTC",
    }
    last = None
    for attempt in range(4):
        try:
            data = fetch(API, params)
            break
        except urllib.error.HTTPError as e:
            last = e
            body = ""
            try:
                body = e.read().decode("utf-8", "replace")[:200]
            except Exception:
                pass
            if e.code == 429 and ("daily" in body.lower() or "hourly" in body.lower()):
                # Waiting a minute won't help: stop this run, a later one retries.
                raise RuntimeError(f"daily limit reached: {body}") from e
            if e.code not in (429, 500, 502, 503, 504):
                raise RuntimeError(f"HTTP {e.code}: {body}") from e
        except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
            last = e
        if attempt < 3:
            sleep(60 * (attempt + 1))
    else:
        raise RuntimeError(f"gave up after retries: {last}")

    items = data if isinstance(data, list) else [data]
    if len(items) != len(cells):
        raise RuntimeError(f"asked for {len(cells)} locations, got {len(items)}")
    out = {}
    for cell, item in zip(cells, items):
        hourly = item.get("hourly") or {}
        times = [dt.datetime.fromisoformat(t).replace(tzinfo=dt.timezone.utc)
                 for t in hourly.get("time", [])]
        series = {}
        for var, name in VARS.items():
            vals = hourly.get(name)
            if vals is None or len(vals) != len(times):
                continue                     # variable not available: stays unknown
            series[var] = dict(zip(times, vals))
        out[cell["cell"]] = series
    return out


def day_rows(day, cells, results):
    """Rows of one day file. results: {cell: {var: {datetime: mm}}}; a cell
    absent from results (failed fetch) gets blank rows for every variable."""
    start = dt.datetime.combine(day, dt.time(0), tzinfo=dt.timezone.utc)
    stamps = [start + dt.timedelta(hours=h) for h in range(24)]
    rows = []
    for c in cells:
        series = results.get(c["cell"])
        for var in VARS:
            if series is None or var not in series:
                rows.append({"cell": c["cell"], "var": var, **{h: "" for h in HOURS}})
                continue
            vals = []
            for s in stamps:
                v = series[var].get(s)
                vals.append("" if v is None else str(int(round(float(v) * 10))))
            if all(v == "0" for v in vals):
                continue                     # dry all day: left out
            rows.append({"cell": c["cell"], "var": var, **dict(zip(HOURS, vals))})
    return rows


def failed_cells(path):
    """Cells whose fetch failed in a saved day file (every variable blank).
    None if the file doesn't exist. A single missing variable doesn't count:
    it is usually not offered for that hour and refetching won't help."""
    if not path.exists():
        return None
    blanks = {}
    for r in read_csv(path):
        if all(r.get(h, "") == "" for h in HOURS):
            blanks[r["cell"]] = blanks.get(r["cell"], 0) + 1
    return {c for c, n in blanks.items() if n >= len(VARS)}


def latest_complete_day(out):
    days = []
    for p in out.glob("????-??-??.csv"):
        try:
            days.append(dt.date.fromisoformat(p.stem))
        except ValueError:
            pass
    return max(days) if days else None


def run(days=DEFAULT_DAYS, force=False, dry_run=False, now=None, fetch=fetch_json,
        sleep=time.sleep, out=OUT, state=DATA / "state.csv"):
    """Fill in the last `days` complete UTC days. Days already saved are skipped,
    except for cells whose earlier fetch failed (blank rows), which are retried.
    Returns 0 on success, or when Open-Meteo's daily limit blocks this attempt but
    the saved history is still recent (a later scheduled run retries); 1 when
    nothing could be fetched and the history is falling behind."""
    t0 = time.time()
    now = now or dt.datetime.now(dt.timezone.utc)
    days = max(1, min(int(days), MAX_DAYS))
    today = now.date()
    candidates = [today - dt.timedelta(days=i) for i in range(days, 0, -1)]

    cells = build_cells(read_csv(state), read_csv(out / "cells.csv"))
    if not cells:
        print("No overflows with coordinates in data/state.csv", file=sys.stderr)
        return 1
    all_ids = {c["cell"] for c in cells}

    need = {}                                # day -> set of cells to (re)fetch
    for d in candidates:
        bad = None if force else failed_cells(out / f"{d}.csv")
        if force or bad is None:
            need[d] = set(all_ids)
        elif bad & all_ids:
            need[d] = bad & all_ids
    if dry_run:
        cells = cells[:2]
        d = max(need) if need else today - dt.timedelta(days=1)
        need = {d: {c["cell"] for c in cells}}
    if not need:
        print("Nothing to do: every requested day is already saved.")
        return 0

    wanted = sorted(need)
    todo_ids = set().union(*need.values())
    todo = [c for c in cells if c["cell"] in todo_ids]
    past_days = (today - wanted[0]).days
    print(f"{len(todo)} of {len(cells)} cells, days {wanted[0]} to {wanted[-1]} "
          f"(past_days={past_days})")
    results, failed, calls, limit_hit, in_a_row, our_fault = {}, [], 0, False, 0, False
    for i in range(0, len(todo), BATCH):
        batch = todo[i:i + BATCH]
        if time.time() - t0 > MAX_SECONDS:
            print(f"WARNING: time budget used; cells {i}+ left for the next run", file=sys.stderr)
            failed += [c["cell"] for c in todo[i:]]
            break
        try:
            results.update(fetch_batch(batch, past_days, fetch=fetch, sleep=sleep))
            calls += len(batch)
            in_a_row = 0
        except RuntimeError as e:
            failed += [c["cell"] for c in batch]
            in_a_row += 1
            our_fault = our_fault or str(e).startswith("HTTP 4")   # bad request: a bug here
            print(f"WARNING: cells {i}-{i + len(batch) - 1} failed: {e}", file=sys.stderr)
            if "daily limit" in str(e) or in_a_row >= MAX_FAILED_BATCHES:
                limit_hit = limit_hit or "daily limit" in str(e)
                if in_a_row >= MAX_FAILED_BATCHES:
                    print(f"Stopping: {in_a_row} batches in a row failed; "
                          "the rest are left for the next run.", file=sys.stderr)
                failed += [c["cell"] for c in todo[i + BATCH:]]
                break
        if i + BATCH < len(todo):
            sleep(PAUSE)

    ok = len(todo) - len(failed)
    if dry_run:
        for c in cells:
            series = results.get(c["cell"], {})
            totals = {v: round(sum(x or 0 for x in s.values()), 1) for v, s in series.items()}
            print(f"  {c['cell']} ({c['lat']}, {c['lon']}): {len(next(iter(series.values()), {}))} "
                  f"hours, totals mm {totals}")
        print(f"Dry run: {ok}/{len(cells)} cells ok; nothing written.")
        return 0 if ok else 1
    if ok == 0:
        latest = latest_complete_day(out)
        behind = (today - latest).days - 1 if latest else days
        print(f"ERROR: every fetch failed; nothing written. Latest saved day: {latest} "
              f"({behind} day(s) missing).", file=sys.stderr)
        if latest and behind <= MAX_BEHIND and not our_fault:
            why = ("Open-Meteo's daily/hourly limit was hit (it is shared by everyone on "
                   "this GitHub runner's address)") if limit_hit else "Open-Meteo didn't answer"
            print(f"{why}. History is still recent; a later scheduled run retries and "
                  "fills in the missing days.")
            return 0
        return 1

    write_csv(out / "cells.csv", CELL_FIELDS, cells)
    for d in wanted:
        path = out / f"{d}.csv"
        fresh = day_rows(d, cells, results)
        if path.exists() and not force:
            # Retry of failed cells: replace their blank rows only where this run
            # got data; everything else in the file stays as saved.
            got = {c for c in need[d] if c in results}
            rows = [r for r in read_csv(path) if r["cell"] not in got]
            rows += [r for r in fresh if r["cell"] in got]
            order = {c["cell"]: i for i, c in enumerate(cells)}
            rows.sort(key=lambda r: (order.get(r["cell"], len(order)), list(VARS).index(r["var"])
                                     if r["var"] in VARS else 99))
        else:
            rows = fresh
        write_csv(path, DAY_FIELDS, rows)
        wet = len({r["cell"] for r in rows
                   if r["var"] == "obs" and any(r[h] not in ("", "0") for h in HOURS)})
        print(f"  {d}: {wet} cells with rain")
    log = read_csv(out / "fetch_log.csv")
    log.append({"run_at": now.isoformat(timespec="seconds"),
                "days": f"{wanted[0]}..{wanted[-1]}", "cells": len(todo), "cells_ok": ok,
                "cells_failed": len(failed), "calls": calls,
                "seconds": round(time.time() - t0)})
    write_csv(out / "fetch_log.csv", LOG_FIELDS, log)
    print(f"Done: {ok}/{len(todo)} cells, {calls} calls, {len(wanted)} day files.")
    return 0


# --------------------------------------------------------------------------
# Reading (for the model)
# --------------------------------------------------------------------------

def load(days=None, var="obs", out=OUT):
    """Hourly rain per cell: {cell: {datetime: mm or None}}.

    Covers every saved day (or only `days`, a list of dates). Hours of a dry
    cell are 0.0; hours whose fetch failed are None."""
    cells = [r["cell"] for r in read_csv(out / "cells.csv")]
    files = sorted(p for p in out.glob("????-??-??.csv"))
    if days is not None:
        keep = {str(d) for d in days}
        files = [p for p in files if p.stem in keep]
    series = {c: {} for c in cells}
    for p in files:
        day = dt.date.fromisoformat(p.stem)
        start = dt.datetime.combine(day, dt.time(0), tzinfo=dt.timezone.utc)
        stamps = [start + dt.timedelta(hours=h) for h in range(24)]
        seen = {}
        for r in read_csv(p):
            if r["var"] == var:
                seen[r["cell"]] = [None if r[h] == "" else int(r[h]) / 10 for h in HOURS]
        for c in cells:
            vals = seen.get(c, [0.0] * 24)
            series.setdefault(c, {}).update(zip(stamps, vals))
    return series


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--days", type=int, default=DEFAULT_DAYS, help="complete days back from yesterday")
    ap.add_argument("--force", action="store_true", help="refetch days already saved")
    ap.add_argument("--dry-run", action="store_true", help="fetch 2 cells and print only")
    a = ap.parse_args(argv)
    return run(days=a.days, force=a.force, dry_run=a.dry_run)


if __name__ == "__main__":
    sys.exit(main())
