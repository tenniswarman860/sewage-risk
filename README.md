# Sewage risk

Tools for a water-quality risk forecast for swim and surf spots in England, built on live storm overflow data.

## What runs automatically

Every hour GitHub runs `logger.py`, which:

- downloads the live state of about 14,000 monitored storm overflows from the nine English water companies (via the National Storm Overflow Hub feeds)
- records any change (spill started, spill stopped, monitor offline, new overflow) in `data/events/YYYY-MM.csv`
- keeps the latest state of every overflow in `data/state.csv`
- adds one summary line per run to `data/runs.csv` (how many overflows are spilling across England)
- logs past and forecast rainfall at the spots listed in `sewage_risk.py` to `data/rain/YYYY-MM.csv`

To check it's working, open the **Actions** tab: each run shows a green tick. To run it straight away, open **Hourly overflow log** there and click **Run workflow**.

## Spot report

`sewage_risk.py` gives each spot a risk level (HIGH / ELEVATED / WATCH / LOW) from nearby overflows and rainfall:

```
python3 sewage_risk.py --html
```

Both scripts use only the Python standard library.

## Data sources and caveats

- Overflow data: water companies via the National Storm Overflow Hub.
- Rain: [Open-Meteo](https://open-meteo.com) (CC BY 4.0). The free tier is for non-commercial use only. Switch to a paid plan before any public or commercial launch.
- Monitor data shows when an overflow is triggered, not measured water quality. This is a risk guide, never a guarantee that water is safe.
- Not yet covered: Wales, Scotland, Northern Ireland.
