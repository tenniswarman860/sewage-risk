# Progress log

Newest first. Each build session adds an entry: what was done, what's next, and anything that needs Will.

## Needs Will

- A working name and visual direction for the service (whenever ready).
- Decide when the website goes public (GitHub Pages or other hosting).
- Mid-January 2027: read the forecast go/no-go summary and decide direction (standalone product, partnership pitch to Surfers Against Sewage, B2B focus, or stop).
- Before any public or commercial launch: paid weather data plan (Open-Meteo free tier is non-commercial).
- **Helpful for the next steps (optional):** build sessions can't reach data websites directly; only GitHub's workflows can. Rain history now runs fine as a GitHub workflow, so this matters less, but roadmap item 4 (official bathing water list) and live checks would go faster if Will allowed these sites for Claude's cloud sessions (claude.ai → Settings → Capabilities): `environment.data.gov.uk`, `api.open-meteo.com`, `previous-runs-api.open-meteo.com`, `services3.arcgis.com`.
- **Repo size (no action yet):** the rain history adds roughly 0.2–0.4 MB a day (~100 MB a year), and the hourly website data file adds a little more. Fine for now; before it gets large, decide whether to keep it in git or move older months to compressed files.

## 2026-12-24 evening (scheduled build session)

- **Roadmap item 3 done: live website data.** New `site/build_latest.py` runs after every hourly log and writes `site/data/latest.json` (~16 KB): each Sussex spot's risk now, the reasons, overflows within 3 km, 96 hours of rain (48 h past, 48 h ahead) and an **experimental 4-day rain outlook** (today + 3 days). The outlook is a simple rain rule (10 mm in a day: watch, 20 mm: elevated, where a nearby overflow spilled in the last 90 days), clearly labelled as not yet validated; the forecast model replaces it once the go/no-go is positive. New **Unknown** level: a spot is never shown green when a nearby monitor is offline, its company's feed failed that hour, monitor data is over 3 h old, or rain is unavailable. One Open-Meteo request per hour for all 8 spots (~6k calls/month). It runs isolated in the hourly loop (5-minute timeout; a failure only prints a line, the log still commits). `logger.py` itself is unchanged.
- Checked on GitHub with the dry-run workflow: live rain fetch works, all 8 spots LOW tonight (dry, ~5–7 mm forecast for Sat 26 Dec). The dry-run workflow now also builds the file once and prints it. A dispatched hourly run is queued behind the running one (normal); the first committed `latest.json` with rain charts arrives with it (~22:00 UTC).
- Confirmed later (22:24 UTC): the new hourly run's first loop at 21:33 UTC logged 10/10 feeds and committed `latest.json` with live rain for all 8 spots.
- **Review page updated** (Will's private artifact): now built from `latest.json` with real data from tonight (24 Dec, 19:32), shows the 4-day outlook per spot, the Unknown level, and the headline/summary are worked out from the data instead of fixed text. Build: `python3 site/prototype/build.py`.
- **Scotland added to the forecast test** (roadmap item 2). Scottish overflows count from 21 Dec 00:24 UTC (after the feed outage), only for calls made 24 h after that; training/test days are split within each nation so England stays comparable. REPORT.md has a new nation table. First Scottish result (same-day calls, trained 22 Dec, tested 23 Dec): "spilling now" alerts beat the rain model (CSI 0.42 vs 0.21). Scottish spills last longer, so "already spilling" carries over well; one test day, and 1–2 day-ahead calls need a few more days. England, calls made 1 day ahead (tested 23 Dec): rain model 0.36 vs 0.13 for "spilling now"; 2 days ahead 0.29 vs 0.14.
- 53 tests pass (11 new: latest.json levels, unknown rules, rain fallback, outlook; Scotland/nation split). Health: hourly logger fine (10/10 feeds every run today); all rain history runs succeeded, history complete 7–23 Dec.
- **Next:** confirm the hourly run commits `latest.json` each hour. Then roadmap item 4 (official bathing water list, `spots/bathing_waters.csv`): build sessions can't reach environment.data.gov.uk, so do it as a manual GitHub workflow like the rain history. Keep re-running the forecast test; try per-overflow rain thresholds.

## 2026-12-23 evening (scheduled build session)

- **Forecast results now split by kind of overflow and by water company** (roadmap item 2, the "for which kinds of overflow" part of the go/no-go). `analysis/model.py` guesses the kind of receiving water from its name (sea / estuary / river / lake or canal; uses South West and Wessex Water's (C)/(E)/(S) tags where present) and scores each group separately; results go to `analysis/out/model_groups.csv` and two new tables in `analysis/REPORT.md`. England: ~12,400 river, ~1,000 estuary, ~525 sea, ~240 lake/canal overflows.
- **Latest scores** (trained 19–21 Dec, tested on 22 Dec, a wet day). Calls made 1 day ahead: rain model CSI 0.30 vs 0.23 for "spilling now / spilled in last 24 h"; 2 days ahead: 0.36 vs 0.18. Split, 1 day ahead: sea 0.22 vs 0.16, estuary 0.27 vs 0.22, river 0.31 vs 0.23; the rain model was ahead at every company with enough spills to judge (biggest gap Severn Trent 0.28 vs 0.14; best overall South West Water 0.57 vs 0.46). Still one test day: a consistent hint, not evidence. False alarms remain high (60–80% of alerts) everywhere except South West Water.
- 40 tests pass (3 new: water kinds, group scores, report table). Logger and website unchanged, so no logger dispatch and no new review snapshot.
- Health: hourly logger fine (10/10 feeds every run today; GitHub left a usual gap 12:17→14:58 UTC). Rain history complete 7–22 Dec; all three daily rain runs succeeded.
- **Next:** add Scotland to the model (clean since 21 Dec; treat earlier Scottish data as unknown); try per-overflow rain thresholds. Then roadmap item 3 (`site/data/latest.json` after each hourly run).

## 2026-12-22 evening (scheduled build session)

- **Found and fixed: today's rain history run failed.** GitHub started the 04:41 run late (12:06 UTC) and Open-Meteo refused it on the first request: "daily API request limit exceeded". We use ~1,500 of the 10,000 daily calls, so the likely cause is that the limit is per IP address and GitHub's runners share addresses with other users. 21 Dec was therefore missing.
- `analysis/rain.py` now heals itself: each run looks back 7 days and fetches only days not yet saved, plus any cells whose earlier fetch failed (merged into the saved file). The workflow runs three times a day (04:41, 11:17, 17:53 UTC); once a day is saved, later runs make no API calls. An hourly/daily limit stops the run at once; three failed batches in a row stop it too; a 40-minute budget saves what was fetched before the job timeout. A blocked run only shows as failed when the rain history is more than 2 days behind (or the request itself is wrong), so a red run means it needs looking at. Output is now unbuffered so the GitHub log shows progress.
- Re-ran by hand: **21 Dec saved, 1,500/1,500 cells** (took 14 min: Open-Meteo answered slowly, still well inside the budget). REPORT.md now states which rain days are saved and any gaps.
- **First 1-day-ahead score** (trained on 20 Dec, tested on 21 Dec, England): calls made a day before, the rain model scored CSI 0.34 (caught 46%, 44% false alarms) vs 0.24 for "spilling now / spilled in last 24 h" (caught 57%, 70% false alarms). Same-day calls are level (0.35 each). One training day and one test day: an encouraging hint, not evidence.
- 37 tests pass (9 new: retries, merging, limits, coverage line). Logger and website unchanged, so no logger dispatch and no new review snapshot. Hourly logger healthy (10/10 feeds most hours; Scottish Water missed 3 hours at 04:00–06:00 UTC and recovered by itself). GitHub sometimes leaves 2–3 hour gaps between logger runs (e.g. 09:05→11:37, 16:39→19:20); spill start/stop times come from the companies, so little is lost.
- **Next:** check the three daily rain runs keep the history complete. Then: score 2 days ahead as days accrue; add Scotland; split results by kind of overflow (sea / estuary / river) and by company; try per-overflow rain thresholds. After that, roadmap item 3 (`site/data/latest.json`).

## 2026-12-21 evening (scheduled build session)

- **Logger health:** every hourly run OK (10/10 feeds). **Scottish data is updating again** since about midnight 20/21 Dec (1,687 Scottish monitors came back online at 00:24 UTC, normal spill starts/stops since). The "frozen Scotland" item under Needs Will is resolved and removed.
- **Rain history (roadmap item 2): `analysis/rain.py` + daily "Rain history" workflow (04:41 UTC).** Overflows are grouped into ~1,500 grid cells (~10 km). For each cell it saves hourly rain (Open-Meteo's best estimate) *and* what had been forecast for that hour 1, 2 and 3 days earlier (Previous Runs API), so the model can be scored on real forecasts, not hindsight. Compact day files in `data/rain_history/` (dry rows left out; failed fetches written as blank = unknown, never dry). ~1,500 Open-Meteo calls a day, paced under the free-tier limits. Backfilled 7–20 Dec on GitHub: 1,500/1,500 cells OK in 229 s. Tests: `tests/test_rain.py` (mocked API).
- **First forecast model: `analysis/model.py`** (numpy). For every England overflow and 6-hour block: will it spill? Compares "spilling now / spilled in last 24 h" alerts with a logistic regression on rain already fallen + rain *forecast* at the time the call is made + the overflow's own spill rate, plus "either" and a perfect-rain upper bound. Leaves out stuck sensors (30), lost spill ends (14), "pulsing" overflows (89, e.g. Pagham SWS00077), offline blocks and Scotland. Tests: `tests/test_model.py` (including a check that it never uses a forecast made after the call).
- **First numbers (train 19 Dec, test 20 Dec, same-day calls only):** spilling-now alerts catch 90% of spill blocks with 58% false alarms (CSI 0.40); the rain model catches 70% with 50% false alarms (CSI 0.42). Two days of data: this shows the tooling works, not an answer. 1- and 2-day-ahead scores appear once more days are logged. `analysis/REPORT.md` has a new "Forecast test" section and chart (`analysis/charts/forecast_skill.svg`). Run: `python3 analysis/spills.py && python3 analysis/model.py && python3 analysis/report.py`.
- 28 tests pass. Logger and website unchanged, so no logger dispatch and no new review snapshot.
- **Next:** check the 22 Dec 04:41 scheduled rain run committed cleanly. Then: score 1–2 days ahead as days accrue; add Scotland from 21 Dec; split results by kind of overflow (sea / estuary / river, from the receiving-water name) and by company; try per-overflow rain thresholds. After that, roadmap item 3 (`site/data/latest.json`).

## 2026-12-20 evening (scheduled build session)

- **Found and fixed: Scottish data was frozen.** No Scottish spill starts or stops had appeared since Scotland was added. Scottish Water's published data stopped updating on 18 Dec 22:25 UTC (it was already a day old when we added it) and keeps serving the same statuses, so the logger was recording stale "no spill" as current. Now: if the whole feed hasn't been republished for 6 hours, or a single monitor has been silent for 48 hours, its status is logged as unknown (never green). Spill times are kept as published. Expect one batch of ~1,780 Scottish "offline" rows the first hour this runs; Scotland recovers by itself when the feed updates.
- Confirmed on the real hourly run at 20:41 UTC: 10/10 feeds, 1,780 Scottish overflows moved to unknown (offline now 2,300 of 16,249), England normal. (A dispatched test run is queued behind the running one, as usual.)
- Logger: a monitor coming back from offline is now logged as `back_online` instead of `spill_stop` (older rows still say `spill_stop`; the analysis handles both). England feeds otherwise untouched.
- Added `tests/` (`python3 -m unittest discover tests`, 14 tests, mocked feeds, standard library only), plus a rehearsal on a copy of the real data: only the Scottish rows changed. Confirmed on GitHub with the dry-run workflow (Scotland: 2,035 overflows, all unknown).
- **Roadmap item 2 started: `analysis/spills.py`** turns the logged changes into one row per spill (start, end, duration, and how the end is known), plus offline periods and logging gaps per company. Ends: 79% exact from the companies' own times, 13% "bounded" (a new spill had started by the next hourly check, so the end is known to within that window), under 1% lost. `analysis/report.py` writes `analysis/REPORT.md` (England summary, Sussex spills). Outputs in `analysis/out/` are regenerated, not committed: run `python3 analysis/spills.py && python3 analysis/report.py`.
- First 43 hours: 5,786 England spills during logging; 19 near the Sussex spots, 18 of them at one Pagham overflow (SWS00077) that logs a 2–3 minute spill roughly every hour: likely a pump cycle or sensor quirk, not rain. The model should treat such patterns separately.
- Logger health: all 10 feeds OK every hour today. Two harmless double rows in `runs.csv` (11:38, 16:40) where one GitHub run handed over to the next.
- Website unchanged, so no new review snapshot.
- **Next:** roadmap item 2 continued: past hourly rain at each overflow. This session still can't reach Open-Meteo, so build it as a manual/daily GitHub workflow (`analysis/rain.py`) that saves compact rain files (one series per ~10 km grid cell, shared by nearby overflows) to `data/rain_history/`. Then the first rain → spill model and charts in REPORT.md.

## 2026-12-19 late evening (scheduled build session)

- **Scotland added (roadmap item 1 done).** The logger now also records Scottish Water's ~2,035 monitored overflows every hour (first real run 20:32 UTC: 10/10 feeds, 16,249 overflows). The documented API host doesn't resolve, so it falls back to the same data published as an ArcGIS service on data.gov.uk (Open Government Licence; credit "Scottish Water"). Status mapping: 13 "Overflowing" (the docs wrongly say 3) → spilling, 14 recent / 15 none → not spilling, 16 "no data" → unknown. Unknown codes fall back on the wording, otherwise unknown (never green). First evening: 77 Scottish overflows spilling, 255 with no data.
- **Logger bug found and fixed.** At 20:33 Yorkshire Water's feed returned only its first 1,000 of 2,177 overflows and the logger accepted it. Now it keeps paging until an empty page, and a feed that suddenly returns under 90% of its usual overflows counts as failed for that hour (last state kept). The 1,177 dropped Yorkshire overflows were restored to `data/state.csv`. (The 20:33 events file is otherwise fine; Yorkshire changes for those overflows between 20:32 and the next good run may be missing.)
- **New check tool:** `python3 logger.py --dry-run` and a manual "Check feeds (dry run)" workflow print what every feed returns (counts, sample rows, Scottish status codes) without logging anything.
- Tested all of this against mocked feeds (Scotland on/off, API vs fallback, odd field names, short pages, shrinking feeds) and with the dry-run workflow on GitHub.
- Confirmed on the real hourly run at 21:33 UTC with the fixes: 10/10 feeds, 16,249 overflows, Yorkshire complete, no spurious "new" rows. No Scottish spill starts/stops logged in that first hour; check over the next days that they appear (Scottish Water says not all monitors update hourly).
- Website unchanged, so no new review snapshot.
- **Next:** roadmap item 2 (forecast feasibility tooling): start with `analysis/spills.py` to turn `data/events/` into a clean spill history per overflow (works offline on the logged data), then rain fetching and the first model. Also check in the next session that Scottish spill starts/stops are appearing in `data/events/`.

## 2026-12-19 evening (with Will)

- Reprioritised: forecasting feasibility is now roadmap item 2 (after Scotland), ahead of website and UK coverage, because Surfers Against Sewage already covers live alerts. Go/no-go summary due once 4 weeks of data exist.

## 2026-12-19 afternoon (with Will)

- **Logger schedule fix:** GitHub was only starting runs every ~6 hours. Each run now stays alive ~5.5 hours and logs hourly itself (`.github/workflows/log.yml`). First looped run started 15:31 UTC and logged successfully.
- **Prototype map now has a coastline**, simplified from OpenStreetMap land polygons (npm package `@geo-maps/earth-lands-100m`, ODbL; clipped with `site/prototype/clip_coastline.py`). Artifacts can't load map tiles, so the coastline is embedded. It's coarse: proper tiles (Leaflet + OSM) come when the site has its own hosting.
- Prototype source saved in `site/prototype/` (template, frozen snapshot, coastline). Build with: replace `__DATA__` and `__LAND__` in the template.

## 2026-12-19: setup (with Will)

- Researched data sources; chose sewage forecast over planning alerts.
- Built `sewage_risk.py` (spot risk report) and a prototype website artifact (8 Sussex spots, frozen snapshot).
- Built `logger.py` and the hourly GitHub Actions schedule. First run 00:58 UTC: 9/9 feeds OK, 14,214 overflows, 530 spilling (330 of them South West Water: check whether that feed counts differently), 252 offline.
- Wrote PLAN.md. Set up a daily scheduled build session.
- **Next:** roadmap item 1 (Scotland feed), then item 2 (official spots).
