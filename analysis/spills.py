#!/usr/bin/env python3
"""
Turn the hourly logger's change records into a clean spill history.

    python3 analysis/spills.py            # writes analysis/out/*.csv, prints a summary

Reads (all written by logger.py):
    data/events/*.csv   one row per change seen between two hourly runs
    data/state.csv      latest known state of every overflow
    data/runs.csv       one row per run (which feeds worked)

Writes:
    analysis/out/spills.csv    one row per spill: start, end, duration, how we know
    analysis/out/offline.csv   periods when a monitor reported nothing usable
    analysis/out/coverage.csv  per water company: hours logged, gaps

How spills are reconstructed
- Water companies publish each overflow's latest spill start and end times. Every
  logged row carries them, so a spill's times come from the company's own clock,
  not from when we happened to poll. A spill is identified by (overflow, start).
- A row that says "spilling" opens a spill; a later row with the same start and an
  end time closes it ("feed" end). If the overflow stops spilling but the company
  never gives that spill an end time, the end is taken from our poll ("poll" end).
- Spilling at one poll and again at the next, but with a new start time: one
  spill ended and another began in between, and the company only publishes the
  latest. The end is "bounded": after the last poll that saw it spilling
  (end_min), before the next spill started (end_max); end = the midpoint.
- If the monitor goes offline mid-spill, the end is unknown ("lost"; end_min is
  the last poll that saw it spilling).
- Still spilling in the latest state: "ongoing".
- Missed hours (feed down) don't lose a spill unless two whole spills happen
  between successful polls: the company only shows its latest one. coverage.csv
  says where that could have happened.
- Spills that ended before logging began are kept (the latest spill each overflow
  had at that point) but marked in_window=0. Use in_window=1 rows for rates.
- Before 20 Dec 2026, offline -> normal was logged as "spill_stop"; such rows
  carry an older spill's times and are handled like any other row.
"""

import csv
import datetime as dt
import statistics
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
OUT = Path(__file__).resolve().parent / "out"
GAP_MIN = 75          # a gap between successful polls longer than this is a "gap"
LONG_SPILL_DAYS = 7   # flag (not drop) spills longer than this: often stuck sensors

SPILL_FIELDS = ["company", "id", "start", "end", "end_min", "end_max", "duration_h", "status",
                "end_source", "in_window", "flag", "lat", "lon", "water"]
OFFLINE_FIELDS = ["company", "id", "start", "end", "duration_h", "lat", "lon", "water"]
# Feeds added after logging began (logger.py only knows them from this time).
COMPANY_START = {"Scottish Water": "2026-12-19T20:32:00+00:00"}
COVER_FIELDS = ["company", "first_run", "last_run", "ok_runs", "hours_span", "gaps",
                "longest_gap_h", "missed_h"]


def t(text):
    return dt.datetime.fromisoformat(text) if text else None


def iso(d):
    return d.isoformat(timespec="seconds") if d else ""


def hours(a, b):
    return round((b - a).total_seconds() / 3600, 2) if a and b else ""


def read_csv(path):
    if not path.exists():
        return []
    with path.open(newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def write_csv(path, fields, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)


def load(data=DATA):
    runs = read_csv(data / "runs.csv")
    events = []
    for f in sorted((data / "events").glob("*.csv")):
        events.extend(read_csv(f))
    events.sort(key=lambda r: r["run_at"])   # stable: keeps file order within a run
    state = read_csv(data / "state.csv")
    return runs, events, state


def coverage(runs, companies):
    """Per company: successful run times, and gaps between them."""
    ok = defaultdict(list)
    for r in runs:
        failed = set(filter(None, r["feeds_failed"].split(";")))
        for c in companies:
            if c not in failed and r["run_at"] >= COMPANY_START.get(c, ""):
                ok[c].append(t(r["run_at"]))
    rows = []
    for c in sorted(companies):
        times = sorted(set(ok[c]))
        if not times:
            continue
        gaps = [(a, b) for a, b in zip(times, times[1:]) if (b - a).total_seconds() > GAP_MIN * 60]
        rows.append({"company": c, "first_run": iso(times[0]), "last_run": iso(times[-1]),
                     "ok_runs": len(times), "hours_span": hours(times[0], times[-1]),
                     "gaps": len(gaps),
                     "longest_gap_h": max((hours(a, b) for a, b in gaps), default=0),
                     "missed_h": round(sum((b - a).total_seconds() / 3600 - 1 for a, b in gaps), 1)})
    return rows


def build(runs, events, state):
    """Returns (spills, offline) lists of dicts."""
    if not runs:
        return [], []
    first_run = t(runs[0]["run_at"])
    last_run = t(runs[-1]["run_at"])

    rows_by = defaultdict(list)
    for e in events:
        rows_by[(e["company"], e["id"])].append(e)
    for s in state:   # latest state closes the history at the last run
        rows_by[(s["company"], s["id"])].append({**s, "run_at": iso(last_run), "change": "state"})

    spills, offline = [], []
    for key, rows in rows_by.items():
        meta = {"company": key[0], "id": key[1], "lat": rows[-1]["lat"], "lon": rows[-1]["lon"],
                "water": rows[-1]["water"]}
        found = {}   # start -> {"end", "end_source", "end_min", "end_max"}
        seen = {}    # start -> last poll time that saw this spill still running
        opened = []  # starts of spills seen while spilling, in order
        off_since = None
        for i, r in enumerate(rows):
            status = r["status"]
            start = t(r["event_start"]) or (t(r["status_start"]) if status == "1" else None)
            end = t(r["event_end"])
            if status == "1" and start:
                # a new spill while an earlier one was never closed: that one's end was missed
                for s in opened:
                    if s != start and found[s]["end"] is None and not found[s]["end_source"]:
                        lo = seen.get(s, s)
                        hi = max(start, lo)
                        found[s] = {"end": lo + (hi - lo) / 2, "end_source": "bounded",
                                    "end_min": lo, "end_max": hi}
                found.setdefault(start, {"end": None, "end_source": ""})
                if found[start]["end"] is None and found[start]["end_source"] == "lost":
                    # the monitor went quiet mid-spill and came back still spilling: reopen it
                    found[start] = {"end": None, "end_source": ""}
                if r["change"] != "state":
                    seen[start] = t(r["run_at"])
                if start not in opened:
                    opened.append(start)
            elif start and end and end >= start:
                found[start] = {"end": end, "end_source": "feed"}
            # an opened spill that this row shows is over, but without its own end time
            if status != "1":
                for s in opened:
                    if found[s]["end"] is None and not found[s]["end_source"]:
                        if status == "0":
                            stop = t(r["status_start"])
                            stop = stop if stop and stop >= s else t(r["run_at"])
                            found[s] = {"end": stop, "end_source": "poll"}
                        else:
                            found[s].update(end_source="lost", end_min=seen.get(s, s))
            # offline periods (from the rows we see; monitors offline before logging
            # began appear only if they're still offline or changed later)
            if status == "-1" and off_since is None:
                off_since = t(r["status_start"]) or t(r["run_at"])
                if r["change"] == "state" and off_since > last_run:
                    off_since = last_run
            elif status != "-1" and off_since is not None:
                end_off = t(r["run_at"])
                offline.append({**meta, "start": iso(off_since), "end": iso(end_off),
                                "duration_h": hours(off_since, end_off)})
                off_since = None
        if off_since is not None:
            offline.append({**meta, "start": iso(off_since), "end": "", "duration_h": ""})

        final = rows[-1]
        for start, info in sorted(found.items()):
            end = info["end"]
            if end:
                status = "ended"
            elif final["status"] == "1" and t(final["event_start"]) == start:
                status = "ongoing"
            else:
                status = "unknown_end"
            dur_end = end or (last_run if status == "ongoing" else None)
            flag = ""
            if dur_end and (dur_end - start).days >= LONG_SPILL_DAYS:
                flag = "long"
            spills.append({**meta, "start": iso(start), "end": iso(end),
                           "end_min": iso(info.get("end_min", end)), "end_max": iso(info.get("end_max", end)),
                           "duration_h": hours(start, dur_end), "status": status,
                           "end_source": info["end_source"] if end else ("" if status == "ongoing" else "lost"),
                           "in_window": int((end or last_run) >= max(first_run, t(COMPANY_START.get(key[0], iso(first_run))))),
                           "flag": flag})
    spills.sort(key=lambda s: (s["company"], s["id"], s["start"]))
    offline.sort(key=lambda s: (s["company"], s["id"], s["start"]))
    return spills, offline


def summary(spills, cover):
    lines = []
    by = defaultdict(list)
    for s in spills:
        if s["in_window"]:
            by[s["company"]].append(s)
    cov = {c["company"]: c for c in cover}
    lines.append(f"{'company':22} {'spills':>6} {'ongoing':>7} {'median h':>8} {'long':>4}  logged h  gaps")
    for c in sorted(by):
        ss = by[c]
        durs = [s["duration_h"] for s in ss if s["status"] == "ended" and s["duration_h"] != ""]
        cv = cov.get(c, {})
        lines.append(f"{c:22} {len(ss):6} {sum(s['status'] == 'ongoing' for s in ss):7} "
                     f"{statistics.median(durs) if durs else 0:8.1f} {sum(s['flag'] == 'long' for s in ss):4}"
                     f"  {cv.get('hours_span', '')!s:>8}  {cv.get('gaps', '')}")
    return "\n".join(lines)


def main(argv=None):
    runs, events, state = load()
    companies = {s["company"] for s in state}
    cover = coverage(runs, companies)
    spills, offline = build(runs, events, state)
    write_csv(OUT / "spills.csv", SPILL_FIELDS, spills)
    write_csv(OUT / "offline.csv", OFFLINE_FIELDS, offline)
    write_csv(OUT / "coverage.csv", COVER_FIELDS, cover)
    print(f"{len(events)} change rows, {len(runs)} runs -> {len(spills)} spills "
          f"({sum(s['in_window'] for s in spills)} during logging), {len(offline)} offline periods")
    print(summary(spills, cover))


if __name__ == "__main__":
    sys.exit(main())
