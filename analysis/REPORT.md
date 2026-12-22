# Forecast feasibility report

_Generated 22 Dec 2026 20:12 UTC by `analysis/report.py`. Data: Sat 19 Dec 00:58 to Tue 22 Dec 19:20 UTC (90 hours)._

**Status: collecting data.** The question this report will answer (around mid-January 2027, with 4 weeks of data): can rain forecasts predict storm overflow spills early enough to be useful, and better than simply reporting spills that have already started? Until then it shows what the logged history looks like. Numbers this early say nothing about forecasting yet.

## Spill history so far (England)

Spills that were happening at any point while the logger was running. Start and end times are the water companies' own. *Bounded* means the overflow was spilling at one hourly check and had started a new spill by the next, so the first spill's end lies somewhere in between.

| Water company | Spills | Still going | Median length | End known exactly | End bounded | Logging gaps |
|---|---:|---:|---:|---:|---:|---:|
| Anglian Water | 1,080 | 5 | 14 min | 950 | 124 | 7 (18.0 h) |
| Northumbrian Water | 517 | 1 | 28 min | 485 | 31 | 7 (18.0 h) |
| Severn Trent Water | 491 | 8 | 49 min | 438 | 45 | 7 (18.0 h) |
| South West Water | 2,956 | 130 | 29 min | 2,320 | 505 | 7 (18.0 h) |
| Southern Water | 1,401 | 29 | 49 min | 1,197 | 175 | 7 (18.0 h) |
| Thames Water | 383 | 14 | 75 min | 316 | 53 | 7 (18.0 h) |
| United Utilities | 1,486 | 31 | 40 min | 1,318 | 110 | 7 (18.0 h) |
| Wessex Water | 1,404 | 30 | 26 min | 1,064 | 310 | 7 (18.0 h) |
| Yorkshire Water | 687 | 3 | 21 min | 605 | 78 | 7 (18.0 h) |
| **All England** | **10,405** | **251** | | **8,693** | **1,431** | |

- 16 England spills have lasted a week or more: often a stuck sensor rather than a real spill. They're flagged and will be left out of model training.
- Logging gaps: the GitHub schedule started late on 19 Dec, so there are a few multi-hour gaps on the first day. A spill is only missed if two whole spills happen inside one gap.
- **Scotland is excluded for now.** Scottish Water's published data was frozen from 18 Dec 22:25 UTC until about midnight on 20/21 Dec 2026 (the logger recorded it as *unknown* meanwhile). It has updated normally since and will be added once it has a few clean days.

## Will's Sussex spots

Spills during logging at overflows within 3 km of each spot, with the rain logged for that spot (last 48 h, from Open-Meteo) at the hourly check just before each spill began.

| Spot | Overflows nearby with a logged spill | Spills during logging | Rain last 48 h (range logged) |
|---|---:|---:|---|
| Hayling Island (Beachlands) | 2 | 0 | 6–31 mm |
| West Wittering | 0 | 0 | 5–30 mm |
| East Wittering | 0 | 0 | 5–30 mm |
| Bracklesham Bay | 0 | 0 | 5–30 mm |
| Selsey (East Beach) | 4 | 1 | 4–31 mm |
| Pagham | 4 | 20 | 5–30 mm |
| Bognor Regis | 6 | 0 | 5–28 mm |
| Littlehampton | 5 | 0 | 6–26 mm |

<details><summary>Every Sussex spill logged so far</summary>

| Spot | Overflow | Receiving water | Started | Ended | Length | Rain last 48 h before start |
|---|---|---|---|---|---:|---:|
| Pagham | SWS00077 | English Channel | Sat 19 Dec 03:56 | Sat 19 Dec 03:58 | 2 min | 6.6 mm |
| Pagham | SWS00077 | English Channel | Sat 19 Dec 10:55 | Sat 19 Dec 10:57 | 2 min | 10.5 mm |
| Pagham | SWS00077 | English Channel | Sat 19 Dec 17:55 | Sat 19 Dec 17:58 | 4 min | 20.7 mm |
| Pagham | SWS00077 | English Channel | Sat 19 Dec 18:54 | Sat 19 Dec 18:58 | 4 min | 23.5 mm |
| Pagham | SWS00077 | English Channel | Sat 19 Dec 19:51 | Sat 19 Dec 19:54 | 3 min | 23.5 mm |
| Pagham | SWS00077 | English Channel | Sat 19 Dec 20:59 | Sat 19 Dec 21:03 | 4 min | 24.3 mm |
| Pagham | SWS00077 | English Channel | Sat 19 Dec 22:37 | Sat 19 Dec 22:51 | 14 min | 26.6 mm |
| Pagham | SWS00077 | English Channel | Sat 19 Dec 23:53 | Sat 19 Dec 23:56 | 3 min | 27.7 mm |
| Pagham | SWS00077 | English Channel | Sun 20 Dec 00:54 | Sun 20 Dec 00:57 | 3 min | 28.2 mm |
| Pagham | SWS00077 | English Channel | Sun 20 Dec 01:52 | Sun 20 Dec 01:54 | 2 min | 28.3 mm |
| Pagham | SWS00077 | English Channel | Sun 20 Dec 02:48 | Sun 20 Dec 02:50 | 2 min | 30.0 mm |
| Pagham | SWS00077 | English Channel | Sun 20 Dec 03:55 | Sun 20 Dec 03:57 | 2 min | 28.3 mm |
| Pagham | SWS00077 | English Channel | Sun 20 Dec 04:50 | Sun 20 Dec 04:52 | 2 min | 27.4 mm |
| Pagham | SWS00077 | English Channel | Sun 20 Dec 06:55 | Sun 20 Dec 06:57 | 2 min | 25.2 mm |
| Pagham | SWS00077 | English Channel | Sun 20 Dec 09:49 | Sun 20 Dec 09:52 | 2 min | 24.4 mm |
| Pagham | SWS00077 | English Channel | Sun 20 Dec 11:16 | Sun 20 Dec 11:18 | 2 min | 24.2 mm |
| Pagham | SWS00077 | English Channel | Sun 20 Dec 11:29 | Sun 20 Dec 11:32 | 2 min | 24.2 mm |
| Pagham | SWS00077 | English Channel | Sun 20 Dec 13:59 | Sun 20 Dec 14:01 | 2 min | 23.9 mm |
| Pagham | SWS00077 | English Channel | Mon 21 Dec 15:50 | Mon 21 Dec 15:53 | 2 min | 12.3 mm |
| Pagham | SWS00077 | English Channel | Mon 21 Dec 18:31 | Mon 21 Dec 18:35 | 4 min | 8.2 mm |
| Selsey (East Beach) | SWS00632 | English Channel | Sat 19 Dec 23:29 | Sun 20 Dec 02:14 | 2.8 h | 27.0 mm |

</details>

Early observation: an overflow that logs very short spills (a few minutes) at regular intervals is likely a pumping cycle or sensor behaviour rather than rain-driven spilling. The model step will check for these patterns and treat them separately.

## Forecast test (first look)

For every England overflow and every 6-hour block of the day: will it spill at some point in that block? Each method makes its call before the block starts, using only what would have been known then (rain already fallen, and the rain *forecast* at that time). It is trained on the earlier days and scored on the later ones it has never seen.

![Forecast skill chart](charts/forecast_skill.svg)

| When the call is made | Method | Caught (hit rate) | False alarms | Skill (CSI) | Alerts | Blocks with a spill |
|---|---|---:|---:|---:|---:|---:|
| Start of block | Spilling now / spilled in last 24 h | 64% | 57% | 0.35 | 4,508 | 3,065 |
| Start of block | Rain forecast model | 49% | 44% | 0.35 | 2,693 | 3,065 |
| Start of block | Either of the two | 66% | 59% | 0.34 | 4,924 | 3,065 |
| Start of block | Rain model with perfect rain forecast | 51% | 46% | 0.35 | 2,895 | 3,065 |
| 1 day before | Spilling now / spilled in last 24 h | 57% | 70% | 0.24 | 5,762 | 3,046 |
| 1 day before | Rain forecast model | 46% | 44% | 0.34 | 2,502 | 3,046 |
| 1 day before | Either of the two | 58% | 70% | 0.25 | 5,946 | 3,046 |
| 1 day before | Rain model with perfect rain forecast | 44% | 42% | 0.33 | 2,315 | 3,046 |

- Same-day: trained on 2026-12-19, 2026-12-20; tested on 2026-12-21 (55,302 overflow-blocks).
- 24 h ahead: trained on 2026-12-20; tested on 2026-12-21 (55,111 overflow-blocks).
- Not scored yet (2 days ahead): needs more logged days.
- Left out: 36 overflows: long spill (likely stuck sensor); 23 overflows: spill end lost; 109 overflows: pulsing (many very short spills). Scotland is left out until it has a few clean days after its feed outage.
- *Hit rate*: share of blocks with a spill that had an alert. *False alarms*: share of alerts with no spill. *CSI* = hits ÷ (hits + misses + false alarms): one number that punishes both.
- Rain is Open-Meteo's model rain (best estimate per hour, plus what was forecast 1, 2 and 3 days earlier) on a ~10 km grid, not rain gauges.
- Rain history saved: 07 Dec to 21 Dec (15 days).

**Read with care:** with only a couple of days of logging, these numbers mostly show the tooling works. Same-day calls flatter "spilling now" alerts, because a spill already going at the start of a block usually carries on into it; the real test is 1–2 days ahead, which needs more data.

## Next steps

1. Keep collecting: the rain history updates daily (GitHub "Rain history" workflow), the overflow log hourly. Re-run this report each session.
2. As days accumulate: score 1 and 2 days ahead, split results by kind of overflow (sea, estuary, river) and water company, and try per-overflow rain thresholds.
3. Mid-January 2027 (4 weeks of data): the go/no-go summary for Will.
