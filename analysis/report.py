#!/usr/bin/env python3
"""
Write analysis/REPORT.md from the spill history (run analysis/spills.py first).

    python3 analysis/spills.py && python3 analysis/report.py

Standard library only. Charts come with the rain model (next step).
"""

import csv
import datetime as dt
import statistics
import sys
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT))
import sewage_risk as sr  # noqa: E402  (SPOTS, RADIUS_KM, distance_km)

OUT = HERE / "out"


def read(path):
    with path.open(newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def t(s):
    return dt.datetime.fromisoformat(s) if s else None


def fmt_t(s):
    d = t(s)
    return d.strftime("%a %d %b %H:%M") if d else "–"


def main():
    spills = read(OUT / "spills.csv")
    cover = {c["company"]: c for c in read(OUT / "coverage.csv")}
    runs = read(ROOT / "data" / "runs.csv")
    rain = []
    for f in sorted((ROOT / "data" / "rain").glob("*.csv")):
        rain.extend(read(f))
    first, last = runs[0]["run_at"], runs[-1]["run_at"]
    win = [s for s in spills if s["in_window"] == "1"]
    eng = [s for s in win if s["company"] != "Scottish Water"]

    L = []
    L.append("# Forecast feasibility report")
    L.append("")
    L.append(f"_Generated {dt.datetime.now(dt.timezone.utc):%d %b %Y %H:%M} UTC by `analysis/report.py`. "
             f"Data: {fmt_t(first)} to {fmt_t(last)} UTC "
             f"({float(cover[next(iter(cover))]['hours_span']):.0f} hours)._")
    L.append("")
    L.append("**Status: collecting data.** The question this report will answer (around mid-January 2027, "
             "with 4 weeks of data): can rain forecasts predict storm overflow spills early enough to be "
             "useful, and better than simply reporting spills that have already started? Until then it "
             "shows what the logged history looks like. Numbers this early say nothing about forecasting yet.")
    L.append("")

    L.append("## Spill history so far (England)")
    L.append("")
    L.append("Spills that were happening at any point while the logger was running. Start and end times "
             "are the water companies' own. *Bounded* means the overflow was spilling at one hourly check "
             "and had started a new spill by the next, so the first spill's end lies somewhere in between.")
    L.append("")
    L.append("| Water company | Spills | Still going | Median length | End known exactly | End bounded | Logging gaps |")
    L.append("|---|---:|---:|---:|---:|---:|---:|")
    by = defaultdict(list)
    for s in eng:
        by[s["company"]].append(s)
    for c in sorted(by):
        ss = by[c]
        ended = [float(s["duration_h"]) for s in ss if s["status"] == "ended"]
        src = Counter(s["end_source"] for s in ss)
        med = statistics.median(ended) if ended else 0
        L.append(f"| {c} | {len(ss):,} | {sum(s['status'] == 'ongoing' for s in ss)} | "
                 f"{med * 60:.0f} min | {src['feed'] + src['poll']:,} | {src['bounded']:,} | "
                 f"{cover[c]['gaps']} ({cover[c]['missed_h']} h) |")
    tot_src = Counter(s["end_source"] for s in eng)
    L.append(f"| **All England** | **{len(eng):,}** | **{sum(s['status'] == 'ongoing' for s in eng)}** | | "
             f"**{tot_src['feed'] + tot_src['poll']:,}** | **{tot_src['bounded']:,}** | |")
    L.append("")
    longs = sum(s["flag"] == "long" for s in eng)
    L.append(f"- {longs} England spills have lasted a week or more: often a stuck sensor rather than a real "
             "spill. They're flagged and will be left out of model training.")
    L.append("- Logging gaps: the GitHub schedule started late on 19 Dec, so there are a few multi-hour gaps "
             "on the first day. A spill is only missed if two whole spills happen inside one gap.")
    L.append("- **Scotland is excluded for now.** Scottish Water's published data stopped updating on "
             "18 Dec 2026 (last published 22:25 UTC) and has been frozen since. From 20 Dec the logger "
             "records frozen Scottish data as *unknown* rather than trusting it.")
    L.append("")

    # Sussex
    L.append("## Will's Sussex spots")
    L.append("")
    L.append(f"Spills during logging at overflows within {sr.RADIUS_KM:g} km of each spot, with the rain "
             "logged for that spot (last 48 h, from Open-Meteo) at the hourly check just before each spill began.")
    L.append("")
    rain_by = defaultdict(list)
    for r in rain:
        rain_by[r["spot"]].append((t(r["run_at"]), r["past48_mm"]))
    near_ids = {}
    for spot, (lat, lon) in sr.SPOTS.items():
        near_ids[spot] = {(s["company"], s["id"]) for s in spills
                          if s["lat"] and sr.distance_km(lat, lon, float(s["lat"]), float(s["lon"])) <= sr.RADIUS_KM}
    L.append("| Spot | Overflows nearby with a logged spill | Spills during logging | Rain last 48 h (range logged) |")
    L.append("|---|---:|---:|---|")
    sussex = []
    for spot in sr.SPOTS:
        ss = [s for s in win if (s["company"], s["id"]) in near_ids[spot]]
        mm = [float(v) for _, v in rain_by[spot] if v != ""]
        L.append(f"| {spot} | {len(near_ids[spot])} | {len(ss)} | "
                 f"{(f'{min(mm):.0f}–{max(mm):.0f} mm') if mm else '–'} |")
        for s in ss:
            sussex.append((s, spot))
    L.append("")
    if sussex:
        L.append("<details><summary>Every Sussex spill logged so far</summary>")
        L.append("")
        L.append("| Spot | Overflow | Receiving water | Started | Ended | Length | Rain last 48 h before start |")
        L.append("|---|---|---|---|---|---:|---:|")
        for s, spot in sorted(sussex, key=lambda x: (x[1], x[0]["start"])):
            before = [v for when, v in rain_by[spot] if when <= t(s["start"])]
            h = float(s["duration_h"]) if s["duration_h"] else None
            dur = "–" if h is None else (f"{h * 60:.0f} min" if h < 1 else f"{h:.1f} h")
            end = "still going" if s["status"] == "ongoing" else fmt_t(s["end"]) + (" (approx.)" if s["end_source"] == "bounded" else "")
            L.append(f"| {spot} | {s['id']} | {s['water']} | {fmt_t(s['start'])} | {end} | {dur} | "
                     f"{(before[-1] + ' mm') if before else 'before logging'} |")
        L.append("")
        L.append("</details>")
        L.append("")
        L.append("Early observation: an overflow that logs very short spills (a few minutes) at regular intervals "
                 "is likely a pumping cycle or sensor behaviour rather than rain-driven spilling. The model step "
                 "will check for these patterns and treat them separately.")
        L.append("")

    L.append("## Next steps")
    L.append("")
    L.append("1. Fetch past hourly rainfall at each overflow (Open-Meteo archive). Build sessions can't reach "
             "Open-Meteo directly, so this runs as a GitHub workflow that saves compact rain files to the repo.")
    L.append("2. Fit a simple per-overflow rain model (rain in the last 6/12/24/48 hours → spill or not), test it "
             "on held-out days, and compare it with \"spilling now / spilled recently\" alerts.")
    L.append("3. Charts, then the go/no-go summary in mid-January.")
    L.append("")
    (HERE / "REPORT.md").write_text("\n".join(L), encoding="utf-8")
    print(f"wrote {HERE / 'REPORT.md'} ({len(eng)} England spills, {len(sussex)} Sussex spill-spot pairs)")


if __name__ == "__main__":
    main()
