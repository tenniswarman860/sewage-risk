# Progress log

Newest first. Each build session adds an entry: what was done, what's next, and anything that needs Will.

## Needs Will

- A working name and visual direction for the service (whenever ready).
- Decide when the website goes public (GitHub Pages or other hosting).
- Mid-January 2027: read the forecast go/no-go summary and decide direction (standalone product, partnership pitch to Surfers Against Sewage, B2B focus, or stop).
- Before any public or commercial launch: paid weather data plan (Open-Meteo free tier is non-commercial).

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
