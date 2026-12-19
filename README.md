# Sewage risk

Tools for a water-quality risk forecast for swim and surf spots in the UK, built on live storm overflow data (England and Scotland so far).

## What runs automatically

Every hour GitHub runs `logger.py`, which:

- downloads the live state of about 14,000 monitored storm overflows from the nine English water companies (via the National Storm Overflow Hub feeds), plus Scottish Water's near real-time overflow API
- records any change (spill started, spill stopped, monitor offline, new overflow) in `data/events/YYYY-MM.csv`
- keeps the latest state of every overflow in `data/state.csv`
- adds one summary line per run to `data/runs.csv` (how many overflows are spilling across England)
- logs past and forecast rainfall at the spots listed in `sewage_risk.py` to `data/rain/YYYY-MM.csv`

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
- Not yet covered: Wales, Scotland, Northern Ireland.
