#!/usr/bin/env python3
"""
First rain -> spill forecast model, scored against "spilling now / spilled
recently" alerts on held-out days.

    python3 analysis/spills.py && python3 analysis/model.py && python3 analysis/report.py

Reads analysis/out/spills.csv, offline.csv, coverage.csv (from spills.py) and
data/rain_history/ (from rain.py). Writes analysis/out/model_results.csv and
analysis/out/model_summary.json and analysis/out/model_groups.csv (scores split
by kind of receiving water and by company) and analysis/out/model_spots.csv
(scores per bathing water instead of per overflow, with the 3 km circle alone
and with upstream overflows from spots/upstream.csv), used by report.py. Standard library + numpy.

The question, for each England overflow and each 6-hour block of the day
(00-06, 06-12, 12-18, 18-24 UTC): will it spill at any point in that block?
A forecast is issued `lead` hours before the block starts (0, 24 or 48 h) and
may only use what was known then:
  - rain that had already fallen in the 24 h before issue ("obs", model rain)
  - rain *forecast* for the hours from issue to the end of the block, taken
    from the forecast made at least that long before (d1/d2/d3, see rain.py),
    so the model never sees a forecast made after the issue time
  - how often that overflow spilled in the training days

Methods compared on the same rows:
  persistence   alert if the overflow is spilling at issue time or stopped
                spilling in the 24 h before it (what live-alert apps give you)
  rain model    logistic regression on log(1+rain before), log(1+rain forecast)
                and the overflow's own training spill rate; alert when the
                probability passes the threshold that scored best on training
  own threshold each overflow's own rain trigger: alert when rain already fallen
                plus rain forecast reaches the level (mm) that best separated
                spill from no-spill blocks for that overflow in training;
                overflows with fewer than OWN_MIN_SPILLS training spill
                blocks fall back to the rain model
  either        alert if persistence or the rain model says so
  perfect rain  the rain model fed the rain that actually fell (an upper bound:
                how good it could be with a perfect weather forecast)

Two tests: a single hold-out (train on the first ~70% of days, test on the
rest), and a day-by-day test (each day scored by models trained only on the
days before it; results in model_daily.csv), which shows whether the result
holds on wet and dry days alike.

Scores (held-out days): hit rate = share of spilling blocks that had an alert;
false alarm share = share of alerts with no spill; CSI = hits / (hits +
misses + false alarms), one number that punishes both.

Scotland: Scottish Water's published data was frozen 18-21 Dec 2026, so its
overflows count only from CLEAN_FROM, and only for calls issued at least 24 h
after that (so "spilled in the last 24 h" is based on clean data). Results are
also split by nation, so England stays comparable with earlier runs.

Left out: overflows with a spill
flagged "long" (likely stuck sensors) or whose spill end was lost, "pulsing"
overflows (many very short spills: pump cycles or sensor quirks), blocks
when the monitor was offline, and rows with missing rain.
"""

import csv
import datetime as dt
import json
import math
import re
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
OUT = HERE / "out"
sys.path.insert(0, str(HERE))
import rain  # noqa: E402

H = dt.timedelta(hours=1)
BLOCK_H = 6
LEADS = (0, 24, 48)
RECENT_H = 24            # persistence: spilled within this long before issue
TEST_SHARE = 0.3         # last ~30% of days held out
PULSE_MIN_SPILLS = 8     # "pulsing": at least this many spills ...
PULSE_MAX_MEDIAN_H = 0.25  # ... with a median length under 15 minutes
EXCLUDE_COMPANIES = set()
# Companies whose data is only trustworthy from a given time (feed outages).
CLEAN_FROM = {"Scottish Water": dt.datetime(2026, 12, 21, 0, 24, tzinfo=dt.timezone.utc)}
GROUP_FIELDS = ["lead_h", "group_by", "group", "method", "rows", "spill_blocks", "alerts", "hits",
                "misses", "false_alarms", "hit_rate", "false_alarm_share", "csi"]
GROUP_METHODS = ("persistence", "rain model", "own threshold")
OWN_MIN_SPILLS = 2       # training spill blocks needed for an overflow's own threshold
DAILY_MIN_TRAIN_DAYS = 3  # day-by-day test: days of training before a day is scored
DAILY_FIELDS = ["lead_h", "day", "method", "train_days", "mean_rain_mm", "rows", "spill_blocks", "alerts",
                "hits", "misses", "false_alarms", "hit_rate", "false_alarm_share", "csi"]
# Spot-level test: which overflows count for each bathing water (spots/upstream.csv).
UPSTREAM = HERE.parent / "spots" / "upstream.csv"
NEAR_KM = 3.0
SPOT_AREAS = ("3 km", "3 km + upstream")
SPOT_FIELDS = ["lead_h", "test", "area", "method", "spots", "rows", "spill_blocks", "alerts", "hits",
               "misses", "false_alarms", "hit_rate", "false_alarm_share", "csi"]
RESULT_FIELDS = ["lead_h", "method", "rows", "spill_blocks", "alerts", "hits", "misses",
                 "false_alarms", "hit_rate", "false_alarm_share", "csi"]


# --------------------------------------------------------------------------
# Kind of receiving water, from the name the company gives it
# --------------------------------------------------------------------------

KINDS = ("sea", "estuary", "river", "lake or canal", "unknown")
# South West Water and Wessex Water tag names: (C) coastal, (T) open sea,
# (E)/(Est) estuarine, (S) stream / surface water.
_SUFFIX = {"c": "sea", "t": "sea", "e": "estuary", "est": "estuary", "s": "river"}
_ESTUARY = re.compile(r"\b(estuary|estuarine|tidal|harbour|haven|creek|firth|docks?|marina|"
                      r"saltings|backwater|lagoon)\b")
_SEA = re.compile(r"\b(sea|ocean|english channel|bristol channel|bay|sound|solent|coastal|"
                  r"coast|beach|foreshore|shore|irish sea)\b")
_STILL = re.compile(r"\b(lake|canal|reservoir|mere|navigation|loch|pond|tarn)\b")


def water_kind(name):
    """Rough kind of water an overflow discharges into: sea, estuary, river,
    lake or canal, or unknown (blank name). A tributary of an estuary is the
    estuary's kind only if the name says so; anything else named is a river."""
    n = (name or "").strip().lower()
    if not n:
        return "unknown"
    m = re.search(r"\(\s*([a-z]{1,3})\s*\)\s*$", n)
    if m and m.group(1) in _SUFFIX:
        return _SUFFIX[m.group(1)]
    for rx, kind in ((_ESTUARY, "estuary"), (_SEA, "sea"), (_STILL, "lake or canal")):
        if rx.search(n):
            return kind
    return "river"


def nation_of(company):
    return "Scotland" if company == "Scottish Water" else "England"


def t(s):
    return dt.datetime.fromisoformat(s) if s else None


def read(path):
    if not path.exists():
        return []
    with path.open(newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


# --------------------------------------------------------------------------
# Inputs
# --------------------------------------------------------------------------

def overflow_histories(spills, offline, last_run):
    """{(company, id): {"cell", "spills": [(start, end)], "offline": [(a, b)]}}
    plus {key: reason} for overflows left out."""
    by = defaultdict(lambda: {"spills": [], "offline": [], "lat": None, "lon": None, "water": ""})
    excluded = {}
    durations = defaultdict(list)
    for s in spills:
        key = (s["company"], s["id"])
        if s["company"] in EXCLUDE_COMPANIES:
            continue
        o = by[key]
        o["lat"], o["lon"] = s["lat"], s["lon"]
        o["water"] = s.get("water", "") or o["water"]
        start = t(s["start"])
        clean = CLEAN_FROM.get(s["company"])
        if clean and s["status"] != "ongoing" and s["end"] and t(s["end"]) < clean:
            continue          # ended before the company's data was clean: ignore
        if s["flag"] == "long":
            excluded[key] = "long spill (likely stuck sensor)"
        if s["status"] == "ongoing":
            end = last_run
        elif s["end"]:
            end = t(s["end"])
        else:
            if s["in_window"] == "1":
                excluded.setdefault(key, "spill end lost")
            continue
        o["spills"].append((start, end))
        if s["in_window"] == "1" and s["duration_h"] != "":
            durations[key].append(float(s["duration_h"]))
    for key, d in durations.items():
        d.sort()
        if len(d) >= PULSE_MIN_SPILLS and d[len(d) // 2] < PULSE_MAX_MEDIAN_H:
            excluded.setdefault(key, "pulsing (many very short spills)")
    for r in offline:
        key = (r["company"], r["id"])
        if key in by:
            by[key]["offline"].append((t(r["start"]), t(r["end"]) or last_run))
    for o in by.values():
        if o["lat"] and o["lon"]:
            o["cell"] = rain.cell_of(o["lat"], o["lon"])
    return {k: v for k, v in by.items() if k not in excluded and v.get("cell")}, excluded


def all_overflows(state_rows, histories, excluded):
    """Overflows that never spilled are still rows (all-negative)."""
    out = dict(histories)
    for r in state_rows:
        key = (r["company"], r["id"])
        if r["company"] in EXCLUDE_COMPANIES or key in out or key in excluded:
            continue
        try:
            cell = rain.cell_of(r["lat"], r["lon"])
        except (TypeError, ValueError):
            continue
        out[key] = {"spills": [], "offline": [], "cell": cell, "lat": r["lat"], "lon": r["lon"],
                    "water": r.get("water", "")}
    return out


def overlaps(intervals, a, b):
    return any(s < b and e > a for s, e in intervals)


def rain_arrays(t0, n_hours, rain_dir=rain.OUT):
    """{var: {cell: np.array(n_hours)}} with NaN where unknown or outside data."""
    out = {}
    for var in rain.VARS:
        series = rain.load(var=var, out=rain_dir)
        arrs = {}
        for cell, s in series.items():
            a = np.full(n_hours, np.nan)
            for when, v in s.items():
                i = int((when - t0) / H)
                if 0 <= i < n_hours and v is not None:
                    a[i] = v
            arrs[cell] = a
        out[var] = arrs
    return out


# --------------------------------------------------------------------------
# Rows
# --------------------------------------------------------------------------

def build_rows(overflows, rains, t0, first_run, last_run, lead):
    """One row per (overflow, block) with a known label and known rain."""
    nan_cell = None
    start = first_run.replace(minute=0, second=0, microsecond=0)
    while start.hour % BLOCK_H or start < first_run + lead * H:
        start += H
    blocks = []
    while start + BLOCK_H * H <= last_run:
        blocks.append(start)
        start += BLOCK_H * H
    rows = []
    for key, o in overflows.items():
        kind = water_kind(o.get("water"))
        clean = CLEAN_FROM.get(key[0])
        earliest = clean + RECENT_H * H if clean else None
        obs = rains["obs"].get(o["cell"], nan_cell)
        if obs is None:
            continue
        fc = [rains[f"d{k}"].get(o["cell"]) for k in (1, 2, 3)]
        for S in blocks:
            E = S + BLOCK_H * H
            T = S - lead * H
            if earliest and T < earliest:
                continue
            if overlaps(o["offline"], T, E):
                continue
            iT, iE = int((T - t0) / H), int((E - t0) / H)
            if iT - 24 < 0:
                continue
            before = obs[iT - 24:iT]
            ahead = np.array([fc[min((i - iT) // 24, 2)][i] for i in range(iT, iE)])
            actual = obs[iT:iE]
            if np.isnan(before).any() or np.isnan(ahead).any() or np.isnan(actual).any():
                continue
            label = overlaps(o["spills"], S, E)
            persist = any(s <= T < e or (e <= T and (T - e) <= RECENT_H * H) for s, e in o["spills"])
            rows.append({"key": key, "kind": kind, "nation": nation_of(key[0]), "block": S, "y": int(label), "persist": int(persist),
                         "before": float(before.sum()), "ahead": float(ahead.sum()),
                         "actual": float(actual.sum()),
                         "block_rain": float(obs[iE - BLOCK_H:iE].sum())})
    return rows


# --------------------------------------------------------------------------
# Model
# --------------------------------------------------------------------------

def features(rows, rates, use_actual=False):
    X = np.ones((len(rows), 4))
    for i, r in enumerate(rows):
        X[i, 1] = math.log1p(r["before"])
        X[i, 2] = math.log1p(r["actual"] if use_actual else r["ahead"])
        p = rates.get(r["key"], rates["_default"])
        X[i, 3] = math.log(p / (1 - p))
    return X


def fit_logistic(X, y, l2=1e-3, iters=50):
    """Newton / IRLS with a small ridge penalty."""
    w = np.zeros(X.shape[1])
    for _ in range(iters):
        p = 1 / (1 + np.exp(-np.clip(X @ w, -30, 30)))
        g = X.T @ (p - y) + l2 * w
        Hm = (X * (p * (1 - p))[:, None]).T @ X + l2 * np.eye(X.shape[1])
        step = np.linalg.solve(Hm, g)
        w -= step
        if np.abs(step).max() < 1e-8:
            break
    return w


def predict(X, w):
    return 1 / (1 + np.exp(-np.clip(X @ w, -30, 30)))


def scores(y, alert):
    y, alert = np.asarray(y, bool), np.asarray(alert, bool)
    hits = int((y & alert).sum())
    misses = int((y & ~alert).sum())
    fa = int((~y & alert).sum())
    return {"rows": len(y), "spill_blocks": int(y.sum()), "alerts": int(alert.sum()),
            "hits": hits, "misses": misses, "false_alarms": fa,
            "hit_rate": round(hits / (hits + misses), 3) if hits + misses else "",
            "false_alarm_share": round(fa / (hits + fa), 3) if hits + fa else "",
            "csi": round(hits / (hits + misses + fa), 3) if hits + misses + fa else ""}


def best_threshold(p, y):
    best, best_csi = 0.5, -1
    for th in np.unique(np.round(np.quantile(p, np.linspace(0.5, 0.999, 200)), 4)):
        s = scores(y, p >= th)
        if s["csi"] != "" and s["csi"] > best_csi:
            best, best_csi = float(th), s["csi"]
    return best


def spill_rates(rows):
    """Smoothed share of training blocks each overflow spilled in."""
    n, k = defaultdict(int), defaultdict(int)
    for r in rows:
        n[r["key"]] += 1
        k[r["key"]] += r["y"]
    tot_n, tot_k = sum(n.values()), sum(k.values())
    base = (tot_k + 1) / (tot_n + 2)
    rates = {key: (k[key] + 2 * base) / (n[key] + 2) for key in n}
    rates["_default"] = base
    return rates


def group_scores(test, alerts):
    """{(group_by, group): {method: scores}} on the test rows, for each kind of
    water, each nation and each company. `alerts` is {method: bool array over test}."""
    keys = {"nation": [r.get("nation") or nation_of(r["key"][0]) for r in test],
            "kind": [r.get("kind", "unknown") for r in test],
            "company": [r["key"][0] for r in test]}
    y = np.array([r["y"] for r in test], bool)
    out = {}
    for group_by, labels in keys.items():
        labels = np.array(labels)
        for g in sorted(set(labels)):
            m = labels == g
            out[(group_by, g)] = {meth: scores(y[m], a[m]) for meth, a in alerts.items()}
    return out


def load_spot_links(path=UPSTREAM):
    """{overflow id: {area: set of spot ids}} from the river mapping: "3 km" is
    every overflow within 3 km in a straight line; "3 km + upstream" adds the
    ones up rivers and harbour channels (to 20 km along the water). {} if the
    mapping file is missing."""
    links = defaultdict(lambda: {a: set() for a in SPOT_AREAS})
    for r in read(path) if Path(path).exists() else []:
        try:
            km = float(r["km"])
        except (TypeError, ValueError):
            km = None
        oid, spot = r["overflow_id"], r["spot_id"]
        links[oid]["3 km + upstream"].add(spot)
        if km is not None and km <= NEAR_KM:
            links[oid]["3 km"].add(spot)
    return dict(links)


def spot_scores(test, alerts, links):
    """Scores per spot and block instead of per overflow: a spot "spills" in a
    block if any linked overflow we observed spilled, and is alerted if any of
    them was alerted. Returns {area: {method: scores (+ "spots")}}."""
    out = {}
    for area in SPOT_AREAS:
        y, a = {}, {m: {} for m in alerts}
        for i, r in enumerate(test):
            for spot in links.get(r["key"][1], {}).get(area, ()):
                k = (spot, r["block"])
                y[k] = y.get(k, False) or bool(r["y"])
                for m, al in alerts.items():
                    a[m][k] = a[m].get(k, False) or bool(al[i])
        keys = sorted(y)
        n_spots = len({k[0] for k in keys})
        out[area] = {m: {"spots": n_spots, **scores([y[k] for k in keys], [a[m][k] for k in keys])}
                     for m in alerts}
    return out


def split_days(rows, min_days=2):
    """Hold out the last ~30% of days *within each nation*, so a nation whose
    clean data starts later (Scotland) still has training days. Nations with
    fewer than `min_days` days are dropped for now. Returns (rows kept,
    test set of (nation, date), {nation: {"days": [...], "test_days": [...]}})."""
    days = defaultdict(set)
    for r in rows:
        days[r.get("nation", "England")].add(r["block"].date())
    test, info = set(), {}
    for nation, ds in sorted(days.items()):
        ds = sorted(ds)
        if len(ds) < min_days:
            continue
        n_test = max(1, round(len(ds) * TEST_SHARE))
        test.update((nation, d) for d in ds[-n_test:])
        info[nation] = {"days": [str(d) for d in ds], "test_days": [str(d) for d in ds[-n_test:]]}
    kept = [r for r in rows if r.get("nation", "England") in info]
    return kept, test, info


def is_test(r, test_days):
    """test_days holds dates, or (nation, date) pairs from split_days."""
    d = r["block"].date()
    return d in test_days or (r.get("nation", "England"), d) in test_days


def own_thresholds(train, min_spills=None):
    """{key: mm}: per overflow, the rain level (fallen in the 24 h before the
    call + forecast to the end of the block) that scored the best CSI on its
    own training rows. Ties go to the higher level (fewer alerts). Overflows
    with fewer than `min_spills` spill blocks get none."""
    min_spills = OWN_MIN_SPILLS if min_spills is None else min_spills
    by = defaultdict(list)
    for r in train:
        by[r["key"]].append((r["before"] + r["ahead"], r["y"]))
    out = {}
    for key, pts in by.items():
        wet = sorted(v for v, y in pts if y)
        if len(wet) < min_spills:
            continue
        dry = np.sort(np.array([v for v, y in pts if not y]))
        best, best_csi = None, -1.0
        for i, th in enumerate(wet):
            if i and th == wet[i - 1]:
                continue
            hits = len(wet) - i                                   # wet values >= th
            fa = len(dry) - int(np.searchsorted(dry, th, "left"))  # dry values >= th
            csi = hits / (len(wet) + fa)
            if csi >= best_csi:
                best, best_csi = th, csi
        out[key] = best
    return out


def fit_methods(train, test):
    """Fit on `train`, return ({method: bool alerts over test}, info)."""
    rates = spill_rates(train)
    ytr = np.array([r["y"] for r in train])
    alerts = {"persistence": np.array([r["persist"] for r in test], bool)}
    info = {}
    for name, actual in (("rain model", False), ("perfect rain", True)):
        Xtr, Xte = features(train, rates, actual), features(test, rates, actual)
        w = fit_logistic(Xtr, ytr)
        th = best_threshold(predict(Xtr, w), ytr)
        alerts[name] = predict(Xte, w) >= th
        if name == "rain model":
            info["weights"] = [round(float(v), 3) for v in w]
            info["threshold"] = round(th, 4)
    own = own_thresholds(train)
    alerts["own threshold"] = np.array(
        [(r["before"] + r["ahead"]) >= own[r["key"]] if r["key"] in own else alerts["rain model"][i]
         for i, r in enumerate(test)], bool)
    info["own_thresholds"] = len(own)
    info["own_threshold_test_rows"] = sum(1 for r in test if r["key"] in own)
    if own:
        info["own_threshold_median_mm"] = round(float(np.median(list(own.values()))), 1)
    alerts["either"] = alerts["rain model"] | alerts["persistence"]
    return alerts, info


METHOD_ORDER = ("persistence", "rain model", "own threshold", "either", "perfect rain")


def evaluate(rows, test_days, links=None):
    train = [r for r in rows if not is_test(r, test_days)]
    test = [r for r in rows if is_test(r, test_days)]
    if not train or not test or not any(r["y"] for r in train):
        return None
    yte = np.array([r["y"] for r in test])
    alerts, info = fit_methods(train, test)
    out = {"train_rows": len(train), "test_rows": len(test), **info}
    out["results"] = [(m, scores(yte, alerts[m])) for m in METHOD_ORDER]
    out["groups"] = group_scores(test, {m: alerts[m] for m in GROUP_METHODS})
    if links:
        out["spots"] = spot_scores(test, {m: alerts[m] for m in GROUP_METHODS}, links)
    return out


def evaluate_daily(rows, min_train_days=None, methods=("persistence", "rain model", "own threshold"),
                   links=None, spots_out=None):
    """Day-by-day test: each day is scored by models trained only on the days
    before it. Returns [(day, train_days, mean rain mm that day, {method: scores})].
    With `links` and a `spots_out` list, also appends (day, spot_scores) per day."""
    min_train_days = DAILY_MIN_TRAIN_DAYS if min_train_days is None else min_train_days
    days = sorted({r["block"].date() for r in rows})
    out = []
    for i, d in enumerate(days):
        if i < min_train_days:
            continue
        train = [r for r in rows if r["block"].date() < d]
        test = [r for r in rows if r["block"].date() == d]
        if not test or not any(r["y"] for r in train):
            continue
        yte = np.array([r["y"] for r in test])
        alerts, _ = fit_methods(train, test)
        # average rain per overflow over the day (the four 6-hour blocks)
        rain_mm = round(float(np.mean([r.get("block_rain", 0.0) for r in test])) * 24 / BLOCK_H, 1)
        out.append((d, i, rain_mm, {m: scores(yte, alerts[m]) for m in methods}))
        if links and spots_out is not None:
            spots_out.append((d, spot_scores(test, {m: alerts[m] for m in methods}, links)))
    return out


def pooled_spots(spot_days, area, method):
    """Spot-level scores summed over the days of a day-by-day test."""
    tot = defaultdict(int)
    spots = 0
    for _, by in spot_days:
        s = by[area][method]
        spots = max(spots, s["spots"])
        for k in ("rows", "spill_blocks", "alerts", "hits", "misses", "false_alarms"):
            tot[k] += s[k]
    h, m, f = tot["hits"], tot["misses"], tot["false_alarms"]
    return {"spots": spots, **tot, "hit_rate": round(h / (h + m), 3) if h + m else "",
            "false_alarm_share": round(f / (h + f), 3) if h + f else "",
            "csi": round(h / (h + m + f), 3) if h + m + f else ""}


def pooled(daily, method):
    """Scores summed over all days of a day-by-day test."""
    tot = defaultdict(int)
    for _, _, _, by in daily:
        for k in ("rows", "spill_blocks", "alerts", "hits", "misses", "false_alarms"):
            tot[k] += by[method][k]
    h, m, f = tot["hits"], tot["misses"], tot["false_alarms"]
    return {**tot, "hit_rate": round(h / (h + m), 3) if h + m else "",
            "false_alarm_share": round(f / (h + f), 3) if h + f else "",
            "csi": round(h / (h + m + f), 3) if h + m + f else ""}


def main():
    spills = read(OUT / "spills.csv")
    if not spills:
        print("Run analysis/spills.py first.", file=sys.stderr)
        return 1
    offline = read(OUT / "offline.csv")
    cover = [c for c in read(OUT / "coverage.csv") if c["company"] not in EXCLUDE_COMPANIES]
    # Companies with a CLEAN_FROM start later; they don't hold back the rest.
    first_run = max(t(c["first_run"]) for c in cover if c["company"] not in CLEAN_FROM)
    last_run = min(t(c["last_run"]) for c in cover)
    state = read(HERE.parent / "data" / "state.csv")

    hist, excluded = overflow_histories(spills, offline, last_run)
    overflows = all_overflows(state, hist, excluded)
    t0 = dt.datetime.combine(first_run.date() - dt.timedelta(days=5), dt.time(0), tzinfo=dt.timezone.utc)
    n_hours = int((last_run - t0) / H) + 72
    rains = rain_arrays(t0, n_hours)

    summary = {"generated": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
               "first_run": first_run.isoformat(), "last_run": last_run.isoformat(),
               "overflows": len(overflows), "excluded": defaultdict(int), "leads": {}}
    for reason in excluded.values():
        summary["excluded"][reason] += 1
    links = load_spot_links()
    summary["spot_links"] = len(links)
    out_rows, group_rows, daily_rows, spot_rows = [], [], [], []
    for lead in LEADS:
        rows = build_rows(overflows, rains, t0, first_run, last_run, lead)
        rows, test_days, nations = split_days(rows)
        if "England" not in nations:
            print(f"lead {lead} h: not enough days yet")
            continue
        ev = evaluate(rows, test_days, links)
        if not ev:
            print(f"lead {lead} h: not enough spills to fit")
            continue
        ev["days"] = nations["England"]["days"]
        ev["test_days"] = nations["England"]["test_days"]
        ev["nations"] = nations
        print(f"lead {lead} h: {len(rows):,} rows; " + "; ".join(
            f"{n} {len(i['days'])} days (test: {', '.join(i['test_days'])})" for n, i in nations.items()))
        for method, s in ev["results"]:
            print(f"  {method:13} hit {s['hit_rate']!s:>6}  false alarms {s['false_alarm_share']!s:>6}  "
                  f"CSI {s['csi']!s:>6}  alerts {s['alerts']:,}  spill blocks {s['spill_blocks']:,}")
            out_rows.append({"lead_h": lead, "method": method, **s})
        for (group_by, g), by_method in ev["groups"].items():
            for method, s in by_method.items():
                group_rows.append({"lead_h": lead, "group_by": group_by, "group": g, "method": method, **s})
        for area, by_method in ev.get("spots", {}).items():
            for method, s in by_method.items():
                spot_rows.append({"lead_h": lead, "test": "hold-out", "area": area, "method": method, **s})
        summary["leads"][lead] = {k: v for k, v in ev.items() if k not in ("results", "groups", "spots")}
        spot_days = []
        daily = evaluate_daily(rows, links=links, spots_out=spot_days)
        if spot_days:
            for area in SPOT_AREAS:
                for method in spot_days[0][1][area]:
                    spot_rows.append({"lead_h": lead, "test": "day by day", "area": area, "method": method,
                                      **pooled_spots(spot_days, area, method)})
            print("  spots, day by day: " + "; ".join(
                f"{area}: " + ", ".join(f"{m} {pooled_spots(spot_days, area, m)['csi']}"
                                        for m in ("persistence", "rain model"))
                for area in SPOT_AREAS))
        for d, n_train, rain_mm, by in daily:
            for method, s in by.items():
                daily_rows.append({"lead_h": lead, "day": str(d), "method": method, "train_days": n_train,
                                   "mean_rain_mm": rain_mm, **s})
        if daily:
            print(f"  day by day ({len(daily)} days): " + "; ".join(
                f"{m} CSI {pooled(daily, m)['csi']}" for m in daily[0][3]))
    OUT.mkdir(exist_ok=True)
    with (OUT / "model_results.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=RESULT_FIELDS)
        w.writeheader()
        w.writerows(out_rows)
    with (OUT / "model_groups.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=GROUP_FIELDS)
        w.writeheader()
        w.writerows(group_rows)
    with (OUT / "model_daily.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=DAILY_FIELDS)
        w.writeheader()
        w.writerows(daily_rows)
    with (OUT / "model_spots.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=SPOT_FIELDS)
        w.writeheader()
        w.writerows(spot_rows)
    (OUT / "model_summary.json").write_text(json.dumps(summary, indent=1, default=str))
    print(f"Excluded overflows: {dict(summary['excluded'])}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
