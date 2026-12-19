# Progress log

Newest first. Each build session adds an entry: what was done, what's next, and anything that needs Will.

## Needs Will

- A working name and visual direction for the service (whenever ready).
- Decide when the website goes public (GitHub Pages or other hosting).
- Before any public or commercial launch: paid weather data plan (Open-Meteo free tier is non-commercial).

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
