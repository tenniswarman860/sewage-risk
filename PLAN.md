# Sewage risk forecast: build plan

This file is the brief for every build session. Read it fully before starting work, then read PROGRESS.md.

## What we're building

A UK website (later an app) that **forecasts** sewage and water-quality risk for swim and surf spots: like checking the surf or the weather, rather than an alarm once a spill has already happened. Owner: Will. Positioning: honest, well designed, predictive. Basic safety information stays free. Money later from organisations (surf schools, swim and triathlon events, councils), premium extras, or grants and partnerships.

## Current assets

- `logger.py`: runs hourly on GitHub Actions (`.github/workflows/log.yml`). Logs changes in ~14,200 English storm overflows (9 water companies) plus ~2,000 Scottish Water overflows to `data/events/YYYY-MM.csv`, current state to `data/state.csv`, a summary per run to `data/runs.csv`, and spot rainfall to `data/rain/`.
- `logger.py --dry-run` and the manual "Check feeds (dry run)" workflow print what every feed returns without logging anything.
- `sewage_risk.py`: spot risk scoring (HIGH / ELEVATED / WATCH / LOW) from nearby overflows (3 km) plus rainfall. Holds `FEEDS` and `SPOTS`.
- `analysis/spills.py` (clean spill history per overflow → `analysis/out/`, not committed) and `analysis/report.py` (writes `analysis/REPORT.md`).
- `spots/rivers.py` + manual "River mapping" workflow: OS Open Rivers → `spots/upstream.csv` (which overflows are upstream of / in the same harbour as each spot).
- `tests/`: offline tests with mocked feeds. Run `python3 -m unittest discover tests` before pushing logger or analysis changes.
- Prototype website: a Claude artifact, slug `42029af4-9b3e-4538-833a-47da2c6e1b4f` (8 Sussex spots, frozen snapshot from 19 Dec 2026). Source will move into `site/` in this repo.
- Roadmap whiteboard: Claude artifact, slug `4ffd4e4d-ed87-478e-94c7-3fac887fe002`.

## Roadmap (work through in order; one or two items per session)

**Priority decision (19 Dec 2026, Will):** the whole case for this service is *forecasting* spills before they happen. Surfers Against Sewage's free app (200k+ users) already covers live spill alerts, a UK-wide live map and surf conditions. So proving that forecasts work comes first; website polish and UK coverage come after.

1. ~~**Scotland feed.**~~ Done 19 Dec 2026 (the API host below doesn't resolve, so the logger uses the ArcGIS copy listed on data.gov.uk). Original brief: Add Scottish Water's public near real-time API (`https://api.scottish-water.co.uk/overflow-event-monitoring/v1/near-real-time`, open licence, no key, UTC times) to `logger.py` as its own adapter. Cheap, and adds history. Keep the England feeds untouched.
2. **Forecast feasibility tooling (build now, evaluate later).** Write `analysis/` scripts that:
   - turn the logged events into a clean spill history per overflow (start, stop, duration), handling missed hours and `event_update` rows
   - fetch past hourly rainfall at each overflow from the Open-Meteo archive/historical API (batch nearby overflows; stay well inside free-tier limits)
   - fit a simple per-overflow model (for example, rain in the last 6/12/24/48 h vs spill or no spill; threshold or logistic regression, standard library or numpy only) and score it on held-out days: hit rate, false alarm rate, and how far ahead it works using *forecast* rain rather than observed
   - write a plain-English report `analysis/REPORT.md` with charts, starting with the Sussex overflows, then England
   Run it on whatever data exists each session. **Once there are 4 full weeks of hourly data (around mid-January 2027), write a go/no-go summary for Will at the top of PROGRESS.md:** do rain-based forecasts beat "spilling now / spilled recently" alerts, by how much, and for which kinds of overflow.
3. **Live site data.** After each hourly run, write `site/data/latest.json`: per-spot risk, reasons, nearby overflows, rain, and (once item 2 shows promise) the forecast. Keep it compact.
4. **Official spots.** Build `spots/bathing_waters.csv` (id, name, nation, lat, lon, type coastal/inland) from the official designated bathing water lists: England via the EA Bathing Water Quality API (environment.data.gov.uk/bwq); Wales (NRW), Scotland (SEPA) and NI (DAERA) where machine-readable lists exist. Keep Will's 8 Sussex spots in `spots/custom.csv`. Share rain lookups between nearby spots; never more than about 300k Open-Meteo calls a month.
5. **Website in the repo.** Move the prototype (source in `site/prototype/`) into `site/` (static HTML/JS, no build step), reading `site/data/latest.json`. Lead with the forecast ("next 3 days"), not just today's status. Real map (Leaflet + OpenStreetMap tiles, with attribution) for when it has its own hosting; keep the embedded coastline for artifact previews. Keep the design direction (deep sea blue, traffic-light badges) until Will gives a name and brand. Republish the prototype artifact (slug above) as a snapshot for review after major changes.
6. **Upstream and harbour mapping.** Work out which overflows affect each spot: rivers via OS Open Rivers (open data); harbours and estuaries via a simple rule (overflows inside the same harbour or estuary count for spots at its mouth). Replace the plain 3 km radius.
7. **Wales.** Find the data behind Welsh Water's and Hafren Dyfrdwy's near real-time storm overflow maps. Use it only if the terms allow reuse; otherwise note in PROGRESS.md that Will should contact Welsh Water.
8. **Northern Ireland.** No live data exists: use NI Water's annual spill summaries plus rain, clearly labelled "no live monitoring".
9. **App and alerts.** Installable web app (PWA) with saved spots, then push alerts. Only after item 2 has a positive go/no-go.

## Rules for build sessions

- **Never** create accounts, spend money, sign up for paid plans, contact anyone (including water companies, clubs or press), or make anything newly public, without Will's say-so. Note it under "Needs Will" in PROGRESS.md instead.
- **Don't turn on GitHub Pages** or other public hosting. Will decides when the site goes public. Share progress through the private Claude artifact.
- Keep the hourly logger working above all. Test changes to `logger.py` locally against mocked data before pushing. If a change breaks the scheduled run, fix it or revert it in the same session.
- Respect data licences and terms. Credit every source on the site. Open-Meteo's free tier is non-commercial only (fine for now).
- Every page says the service is a risk guide, not a safety guarantee. Offline or missing monitors show "unknown", never green.
- Small, working steps. Commit to `main` with clear messages. Use only the Python standard library for the logger.
- End every session by updating PROGRESS.md.
