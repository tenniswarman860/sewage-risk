# Progress log

Newest first. Each build session adds an entry: what was done, what's next, and anything that needs Will.

## Needs Will

- A working name and visual direction for the service (whenever ready).
- Decide when the website goes public (GitHub Pages or other hosting).
- Mid-January 2027: read the forecast go/no-go summary and decide direction (standalone product, partnership pitch to Surfers Against Sewage, B2B focus, or stop).
- Before any public or commercial launch: paid weather data plan (Open-Meteo free tier is non-commercial).
- **Helpful for the next steps (optional):** build sessions can't reach data websites directly; only GitHub's hourly job can. Roadmap item 2 (fetching past rain from Open-Meteo) and item 4 (official bathing water list) would go much faster if Will allowed these sites for Claude's cloud sessions (claude.ai → Settings → Capabilities): `archive-api.open-meteo.com`, `api.open-meteo.com`, `environment.data.gov.uk`, `services3.arcgis.com`. Without it, those fetches have to be built into GitHub workflows.
- **Scottish data has stopped updating (optional to act on).** Scottish Water's published overflow data (the data.gov.uk copy we use) has been frozen since 18 Dec 2026 22:25 UTC, and their documented API address (api.scottish-water.co.uk) doesn't resolve. The logger now records Scotland as "unknown" until it updates again, and will pick it back up automatically. If it's still frozen in a week or so, Will may want to ask Scottish Water (opendata@scottishwater.co.uk) whether the feed has moved. Build sessions won't contact them.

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
