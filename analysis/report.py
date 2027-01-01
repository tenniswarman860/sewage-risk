#!/usr/bin/env python3
"""
Write analysis/REPORT.md from the spill history (run analysis/spills.py first).

    python3 analysis/spills.py && python3 analysis/report.py

Standard library only. Run analysis/model.py first for the forecast section
(needs numpy); without it that section is skipped.

    python3 analysis/spills.py && python3 analysis/model.py && python3 analysis/report.py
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
    L.append("- **Scotland is not in this table.** Scottish Water's published data was frozen from 18 Dec "
             "22:25 UTC until about midnight on 20/21 Dec 2026 (the logger recorded it as *unknown* "
             "meanwhile). It has updated normally since; the forecast test below uses Scottish data from "
             "21 Dec 00:24 UTC on.")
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

    L.extend(model_section())
    L.extend(daily_section())
    L.extend(spot_section())
    L.extend(group_section())

    L.append("## Next steps")
    L.append("")
    L.append("1. Keep collecting: the rain history updates daily (GitHub \"Rain history\" workflow), the "
             "overflow log hourly. Re-run this report each session.")
    L.append("2. As days accumulate: watch whether the day-by-day result holds on more wet days, whether "
             "each overflow's own rain trigger settles down with more training spills, and whether the split by "
             "nation, kind of water and company holds up.")
    L.append("3. Mid-January 2027 (4 weeks of data): the go/no-go summary for Will.")
    L.append("")
    (HERE / "REPORT.md").write_text("\n".join(L), encoding="utf-8")
    print(f"wrote {HERE / 'REPORT.md'} ({len(eng)} England spills, {len(sussex)} Sussex spill-spot pairs)")


METHOD_LABEL = {"persistence": "Spilling now / spilled in last 24 h", "rain model": "Rain forecast model",
                "own threshold": "Each overflow's own rain trigger",
                "either": "Either of the two", "perfect rain": "Rain model with perfect rain forecast"}
METHOD_COLOUR = {"persistence": "#8a94a6", "rain model": "#1f5fa8", "own threshold": "#e07a1f", "either": "#2a9d8f",
                 "perfect rain": "#c9d6ea"}


def csi_chart(results, path):
    """Small SVG bar chart: CSI per method, grouped by lead time."""
    leads = sorted({int(r["lead_h"]) for r in results})
    methods = [m for m in METHOD_LABEL if any(r["method"] == m for r in results)]
    bw, gap, left, top, hgt = 26, 30, 48, 30, 160
    width = left + len(leads) * (len(methods) * bw + gap) + 10
    legend_y = top + hgt + 46
    height = legend_y + 18 * len(methods) + 10
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{max(width, 420)}" height="{height}" '
         f'font-family="system-ui, sans-serif" font-size="12">',
         f'<rect width="100%" height="100%" fill="#ffffff"/>',
         f'<text x="{left}" y="16" font-weight="600">Forecast skill on held-out days (CSI, higher is better)</text>']
    for v in (0, 0.25, 0.5, 0.75, 1):
        y = top + hgt - v * hgt
        o.append(f'<line x1="{left}" x2="{width}" y1="{y}" y2="{y}" stroke="#e3e7ee"/>')
        o.append(f'<text x="{left - 6}" y="{y + 4}" text-anchor="end" fill="#555">{v:g}</text>')
    x = left + gap / 2
    for lead in leads:
        for m in methods:
            r = next((r for r in results if int(r["lead_h"]) == lead and r["method"] == m), None)
            if r and r["csi"] != "":
                v = float(r["csi"])
                o.append(f'<rect x="{x}" y="{top + hgt - v * hgt}" width="{bw - 4}" height="{v * hgt}" '
                         f'fill="{METHOD_COLOUR[m]}"><title>{METHOD_LABEL[m]}: {v:.2f}</title></rect>')
                o.append(f'<text x="{x + (bw - 4) / 2}" y="{top + hgt - v * hgt - 4}" text-anchor="middle" '
                         f'font-size="10" fill="#333">{v:.2f}</text>')
            x += bw
        o.append(f'<text x="{x - len(methods) * bw / 2 - 2}" y="{top + hgt + 18}" text-anchor="middle">'
                 f'{"same day" if lead == 0 else f"{lead // 24} day{"s" if lead > 24 else ""} ahead"}</text>')
        x += gap
    for i, m in enumerate(methods):
        y = legend_y + 18 * i
        o.append(f'<rect x="{left}" y="{y - 10}" width="12" height="12" fill="{METHOD_COLOUR[m]}"/>')
        o.append(f'<text x="{left + 18}" y="{y}">{METHOD_LABEL[m]}</text>')
    o.append("</svg>")
    path.parent.mkdir(exist_ok=True)
    path.write_text("\n".join(o), encoding="utf-8")


MIN_SPILL_BLOCKS = 30   # fewer spill blocks than this in a group: too few to judge
KIND_ORDER = ("sea", "estuary", "river", "lake or canal", "unknown")


def group_table(groups, lead, group_by, order=None):
    """Markdown rows comparing persistence and the rain model per group."""
    by = {}
    for r in groups:
        if int(r["lead_h"]) == lead and r["group_by"] == group_by:
            by.setdefault(r["group"], {})[r["method"]] = r
    names = [g for g in (order or ()) if g in by] + sorted(g for g in by if g not in (order or ()))
    pct = lambda v: f"{float(v) * 100:.0f}%" if v != "" else "–"
    csi = lambda v: f"{float(v):.2f}" if v != "" else "–"
    L = []
    for g in names:
        p, m = by[g].get("persistence"), by[g].get("rain model")
        if not p or not m:
            continue
        n = int(m["spill_blocks"])
        if n == 0:
            continue
        if n < MIN_SPILL_BLOCKS:
            verdict = "too few spills to judge"
        else:
            d = float(m["csi"] or 0) - float(p["csi"] or 0)
            verdict = ("rain model better" if d >= 0.03 else
                       "spilling-now better" if d <= -0.03 else "about level")
        L.append(f"| {g} | {int(m['rows']):,} | {n:,} | {csi(p['csi'])} | {csi(m['csi'])} "
                 f"({pct(m['hit_rate'])} caught, {pct(m['false_alarm_share'])} false) | {verdict} |")
    return L


def group_section(path=OUT / "model_groups.csv"):
    """Forecast skill split by kind of receiving water and by water company."""
    if not path.exists():
        return []
    groups = read(path)
    leads = sorted({int(r["lead_h"]) for r in groups})
    if not leads:
        return []
    lead = 24 if 24 in leads else leads[-1]
    when = "same day" if lead == 0 else f"{lead // 24} day{'s' if lead > 24 else ''} ahead"
    head = ["| {} | Overflow-blocks tested | Blocks with a spill | Spilling now: CSI | Rain model: CSI | Which is better |",
            "|---|---:|---:|---:|---:|---|"]
    L = [f"### Split by nation, kind of overflow and company (calls made {when})", ""]
    L.append("The same held-out test as above, split up. *Kind of water* is a rough guess from the name the "
             "company gives the receiving water (\"North Sea\", \"River Tyne Estuary\", \"Bridgewater Canal\"; "
             "South West Water and Wessex Water also tag names (C) coastal, (E) estuarine, (S) stream). "
             "Anything else named is counted as a river. Sea and estuary overflows matter most for swimmers "
             "and surfers on the coast. \"Better\" means a CSI difference of at least 0.03; groups with fewer "
             f"than {MIN_SPILL_BLOCKS} spill blocks are not judged.")
    L.append("")
    nation_rows = group_table(groups, lead, "nation")
    if nation_rows:
        L.append(head[0].format("Nation"))
        L.append(head[1])
        L.extend(nation_rows)
        L.append("")
    for ld in leads:
        if ld != lead and any(r["group_by"] == "nation" and r["group"] == "Scotland" and int(r["lead_h"]) == ld
                              for r in groups) and not any(
                r["group_by"] == "nation" and r["group"] == "Scotland" and int(r["lead_h"]) == lead for r in groups):
            sc = group_table([r for r in groups if r["group"] == "Scotland"], ld, "nation")
            w2 = "same day" if ld == 0 else f"{ld // 24} day{'s' if ld > 24 else ''} ahead"
            L.append(f"Scotland has only enough clean days to score calls made {w2} so far:")
            L.append("")
            L.append(head[0].format("Nation"))
            L.append(head[1])
            L.extend(sc)
            L.append("")
            break
    L.append(head[0].format("Kind of water"))
    L.append(head[1])
    L.extend(group_table(groups, lead, "kind", KIND_ORDER))
    L.append("")
    L.append(head[0].format("Water company"))
    L.append(head[1])
    L.extend(group_table(groups, lead, "company"))
    L.append("")
    L.append("_With so few test days, one wet day at one company can swing these numbers. Treat them as "
             "a first sketch of where forecasts might help most._")
    L.append("")
    return L


def daily_section(path=OUT / "model_daily.csv"):
    """Day-by-day test: each day scored by models trained only on the days before it."""
    if not path.exists():
        return []
    rows = read(path)
    if not rows:
        return []
    try:
        import model
        min_days, min_spills = model.DAILY_MIN_TRAIN_DAYS, model.OWN_MIN_SPILLS
    except ImportError:          # numpy missing: the report still builds
        min_days, min_spills = 3, 2
    L = ["### Day by day", ""]
    L.append("A steadier test than one split: each day is scored by models trained only on the days before "
             "it (at least " + str(min_days) + "), so every day after the first few is a test "
             "day and the result can be checked on wet and dry days alike. *Each overflow's own rain trigger* "
             "alerts when rain already fallen plus rain forecast reaches the level that best separated that "
             "overflow's spills from its dry spells in training; overflows with fewer than "
             f"{min_spills} training spills use the rain model instead.")
    L.append("")
    methods = ("persistence", "rain model", "own threshold")
    csi = lambda v: f"{float(v):.2f}" if v != "" else "–"
    for lead in sorted({int(r["lead_h"]) for r in rows}):
        by_day = {}
        for r in rows:
            if int(r["lead_h"]) == lead:
                by_day.setdefault(r["day"], {})[r["method"]] = r
        when = "at the start of the block" if lead == 0 else f"{lead // 24} day{'s' if lead > 24 else ''} before"
        L.append(f"**Calls made {when}**")
        L.append("")
        L.append("| Day tested | Rain (average at overflows) | Blocks with a spill | Spilling now | Rain model | Own rain trigger | Best |")
        L.append("|---|---:|---:|---:|---:|---:|---|")
        tot = {m: [0, 0, 0] for m in methods}
        wins = {m: 0 for m in methods}
        for day in sorted(by_day):
            ms = by_day[day]
            if not all(m in ms for m in methods):
                continue
            for m in methods:
                for i, k in enumerate(("hits", "misses", "false_alarms")):
                    tot[m][i] += int(ms[m][k])
            vals = {m: float(ms[m]["csi"] or 0) for m in methods}
            best = max(vals, key=vals.get)
            wins[best] += 1
            d = dt.date.fromisoformat(day)
            L.append(f"| {d:%a %d %b} | {float(ms['persistence']['mean_rain_mm']):.1f} mm | "
                     f"{int(ms['persistence']['spill_blocks']):,} | "
                     + " | ".join(csi(ms[m]["csi"]) for m in methods)
                     + f" | {model_short(best)} |")
        pooled = {m: (h / (h + mi + f) if h + mi + f else 0) for m, (h, mi, f) in tot.items()}
        L.append("| **All days** | | | " + " | ".join(f"**{pooled[m]:.2f}**" for m in methods)
                 + f" | {model_short(max(pooled, key=pooled.get))} |")
        L.append("")
        n = sum(wins.values())
        L.append(f"Best on the day: spilling now {wins['persistence']} of {n}, rain model {wins['rain model']} "
                 f"of {n}, own rain trigger {wins['own threshold']} of {n}.")
        L.append("")
    L.append("Numbers are CSI (higher is better). Rain is Open-Meteo's best estimate of what actually fell that "
             "day, averaged over the overflows scored.")
    L.append("")
    return L


def spot_section(path=OUT / "model_spots.csv"):
    """Scores per bathing water (what the site shows) rather than per overflow."""
    rows = read(path) if path.exists() else []
    rows = [r for r in rows if r["test"] == "day by day"]
    if not rows:
        return []
    L = ["### Per bathing water (what the website shows)", ""]
    L.append("The same calls, scored per bathing water instead of per overflow: a site counts as having a "
             "spill in a 6-hour block if any of its overflows spilled, and as alerted if any of them was "
             "alerted. Scored twice: with only the overflows within 3 km, and adding those up rivers and "
             "harbour channels that flow to it (up to 20 km along the water, from the river mapping). "
             "Day-by-day test, all days pooled.")
    L.append("")
    L.append("| When the call is made | Overflows counted | Sites | Site-blocks with a spill | Spilling now | "
             "Rain model | Own rain trigger |")
    L.append("|---|---|---:|---:|---:|---:|---:|")
    by = {}
    for r in rows:
        by.setdefault((int(r["lead_h"]), r["area"]), {})[r["method"]] = r
    fmt = lambda r: (f"{float(r['csi']):.2f} ({float(r['hit_rate']) * 100:.0f}% caught, "
                     f"{float(r['false_alarm_share']) * 100:.0f}% false)") if r and r["csi"] != "" else "–"
    for (lead, area), ms in sorted(by.items()):
        when = "Start of block" if lead == 0 else f"{lead // 24} day{'s' if lead > 24 else ''} before"
        any_r = next(iter(ms.values()))
        L.append(f"| {when} | {area} | {int(any_r['spots'])} | {int(any_r['spill_blocks']):,} | "
                 + " | ".join(fmt(ms.get(m)) for m in ("persistence", "rain model", "own threshold")) + " |")
    L.append("")
    L.append("CSI (higher is better), with the share of spill blocks caught and the share of alerts that were "
             "false. Adding upstream overflows changes what counts as a spill at a site (more site-blocks "
             "have one), so compare methods within a row rather than the two rows with each other. Sites "
             "with no overflow scored (Wales, Northern Ireland, or none nearby) are left out.")
    L.append("")
    return L


def model_short(method):
    return {"persistence": "spilling now", "rain model": "rain model", "own threshold": "own rain trigger"}[method]


def rain_coverage_line(rain_dir=ROOT / "data" / "rain_history", today=None):
    """One line saying which days of rain history are saved, and any gaps."""
    days = []
    for p in rain_dir.glob("????-??-??.csv"):
        try:
            days.append(dt.date.fromisoformat(p.stem))
        except ValueError:
            pass
    if not days:
        return "- Rain history: none saved yet."
    days.sort()
    today = today or dt.datetime.now(dt.timezone.utc).date()
    have = set(days)
    gaps = [days[0] + dt.timedelta(days=i) for i in range((today - days[0]).days)
            if days[0] + dt.timedelta(days=i) not in have]
    line = f"- Rain history saved: {days[0]:%d %b} to {days[-1]:%d %b} ({len(days)} days)."
    if gaps:
        line += (" Not yet saved: " + ", ".join(f"{d:%d %b}" for d in gaps)
                 + " (the daily rain run retries these).")
    return line


def model_section():
    res_path, sum_path = OUT / "model_results.csv", OUT / "model_summary.json"
    L = ["## Forecast test", ""]
    if not res_path.exists() or not sum_path.exists():
        return L + ["_Not run yet: `python3 analysis/model.py`._", ""]
    import json
    results = read(res_path)
    summ = json.loads(sum_path.read_text())
    if not results:
        return L + ["_Not enough data yet to fit and test the model._", ""]
    L.append("For every England and Scotland overflow and every 6-hour block of the day: will it spill at some point in "
             "that block? Each method makes its call before the block starts, using only what would have "
             "been known then (rain already fallen, and the rain *forecast* at that time). It is trained on "
             "the earlier days and scored on the later ones it has never seen.")
    L.append("")
    L.append("![Forecast skill chart](charts/forecast_skill.svg)")
    csi_chart(results, HERE / "charts" / "forecast_skill.svg")
    L.append("")
    L.append("| When the call is made | Method | Caught (hit rate) | False alarms | Skill (CSI) | Alerts | Blocks with a spill |")
    L.append("|---|---|---:|---:|---:|---:|---:|")
    pct = lambda v: f"{float(v) * 100:.0f}%" if v != "" else "–"
    for r in results:
        lead = int(r["lead_h"])
        when = "Start of block" if lead == 0 else f"{lead // 24} day{'s' if lead > 24 else ''} before"
        L.append(f"| {when} | {METHOD_LABEL[r['method']]} | {pct(r['hit_rate'])} | "
                 f"{pct(r['false_alarm_share'])} | {float(r['csi']):.2f} | {int(r['alerts']):,} | "
                 f"{int(r['spill_blocks']):,} |")
    L.append("")
    for lead, info in summ["leads"].items():
        nations = info.get("nations") or {"England": {"days": info["days"], "test_days": info["test_days"]}}
        parts = [f"{n}: trained on {', '.join(d for d in i['days'] if d not in i['test_days'])}, tested on "
                 f"{', '.join(i['test_days'])}" for n, i in nations.items()]
        L.append(f"- {'Same-day' if lead == '0' else lead + ' h ahead'}: " + "; ".join(parts)
                 + f" ({info['test_rows']:,} overflow-blocks tested).")
        if "Scotland" not in nations:
            L.append(f"  Scotland not scored at this lead yet (too few clean days).")
    missing = [f"{l // 24} day{'s' if l > 24 else ''} ahead" for l in (24, 48) if str(l) not in summ["leads"]]
    if missing:
        L.append(f"- Not scored yet ({' and '.join(missing)}): needs more logged days.")
    ex = summ.get("excluded", {})
    if ex:
        L.append("- Left out: " + "; ".join(f"{n} overflows: {why}" for why, n in ex.items())
                 + ". Scottish overflows count only from 21 Dec 00:24 UTC (after its feed outage), and "
                 "only for calls made at least 24 h after that.")
    L.append("- *Hit rate*: share of blocks with a spill that had an alert. *False alarms*: share of alerts "
             "with no spill. *CSI* = hits ÷ (hits + misses + false alarms): one number that punishes both.")
    L.append("- Rain is Open-Meteo's model rain (best estimate per hour, plus what was forecast 1, 2 and 3 "
             "days earlier) on a ~10 km grid, not rain gauges.")
    L.append(rain_coverage_line())
    L.append("")
    L.append("**Read with care:** this is one split of a short record, so a single wet or dry test day moves "
             "these numbers a lot; the day-by-day test below is the steadier guide. Same-day calls flatter "
             "\"spilling now\" alerts, because a spill already going at the start of a block usually carries on "
             "into it; the real test is 1–2 days ahead.")
    L.append("")
    return L


if __name__ == "__main__":
    main()
