# Sewage risk

Tools for a water-quality risk forecast for swim and surf spots in the UK, built on live storm overflow data (England and Scotland so far).

## What runs automatically

Every hour GitHub runs `logger.py`, which:

- downloads the live state of about 14,000 monitored storm overflows from the nine English water companies (via the National Storm Overflow Hub feeds), plus Scottish Water's near real-time overflow API
- records any change (spill started, spill stopped, monitor offline, new overflow) in `data/events/YYYY-MM.csv`
- keeps the latest state of every overflow in `data/state.csv`
- adds one summary line per run to `data/runs.csv` (how many overflows are spilling across England)
- logs past and forecast rainfall at the spots listed in `sewage_risk.py` to `data/rain/YYYY-MM.csv`

After each hourly log, `site/build_latest.py` writes `site/data/latest.json` for the website: each spot's risk now (HIGH / ELEVATED / WATCH / LOW, or UNKNOWN when a monitor is offline or data is missing), the reasons, nearby overflows, 96 hours of rain and an experimental 4-day rain outlook. Then `site/build_bathing.py` writes `site/data/bathing.json` with the same picture for all ~660 official UK bathing waters.

Every day (04:41 UTC) the **Rain history** workflow runs `analysis/rain.py`, which saves past hourly rain, plus what was forecast for each hour 1, 2 and 3 days earlier, for ~1,500 grid cells covering every overflow (`data/rain_history/`). Run it by hand with a larger *days* value to backfill.

## Website

`site/index.html` is the website: plain HTML/JS, no build step. Served from the `site/` folder it loads `data/latest.json` and `data/bathing.json` and draws real maps (Leaflet, bundled in `site/vendor/leaflet/`, with OpenStreetMap tiles). It leads with a forecast grid (today + 3 days), never shows green on data more than 3 hours old, and shows an error rather than levels if the data can't be loaded. To try it locally:

```
python3 -m http.server -d site 8000    # then open http://localhost:8000
```

Add `?map=simple` to use the built-in coastline instead of map tiles. `python3 site/prototype/build.py` embeds the current data into the same page as one self-contained file (`site/prototype/out/index.html`, no tiles), which is what goes to the private review artifact. The site is not public yet.

## Forecast analysis

```
python3 analysis/spills.py && python3 analysis/model.py && python3 analysis/report.py
```

writes `analysis/REPORT.md`: the spill history, and a first test of whether rain forecasts predict spills better than "spilling now" alerts (`model.py` needs numpy).

To check it's working, open the **Actions** tab: each run shows a green tick. To run it straight away, open **Hourly overflow log** there and click **Run workflow**. To see what each feed currently returns without logging anything, run **Check feeds (dry run)** (or `python3 logger.py --dry-run`).

## Spot report

`sewage_risk.py` gives each spot a risk level (HIGH / ELEVATED / WATCH / LOW) from nearby overflows and rainfall:

```
python3 sewage_risk.py --html
```

Both scripts use only the Python standard library.

## Data sources and caveats

- Overflow data: English water companies via the National Storm Overflow Hub; Scottish Water near real-time overflow data (open licence; source: Scottish Water). Monitors show when an overflow's sensor is triggered, not measured water quality.
- Rain: [Open-Meteo](https://open-meteo.com) (CC BY 4.0). The free tier is for non-commercial use only. Switch to a paid plan before any public or commercial launch.
- Monitor data shows when an overflow is triggered, not measured water quality. This is a risk guide, never a guarantee that water is safe.
- Live overflow data not yet covered: Wales, Northern Ireland (their bathing waters show as unknown).
- Maps: © OpenStreetMap contributors (ODbL); Leaflet (BSD-2-Clause, licence in `site/vendor/leaflet/`).
