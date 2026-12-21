# Forecast feasibility report

_Generated 21 Dec 2026 19:58 UTC by `analysis/report.py`. Data: Sat 19 Dec 00:58 to Mon 21 Dec 19:24 UTC (66 hours)._

**Status: collecting data.** The question this report will answer (around mid-January 2027, with 4 weeks of data): can rain forecasts predict storm overflow spills early enough to be useful, and better than simply reporting spills that have already started? Until then it shows what the logged history looks like. Numbers this early say nothing about forecasting yet.

## Spill history so far (England)

Spills that were happening at any point while the logger was running. Start and end times are the water companies' own. *Bounded* means the overflow was spilling at one hourly check and had started a new spill by the next, so the first spill's end lies somewhere in between.

| Water company | Spills | Still going | Median length | End known exactly | End bounded | Logging gaps |
|---|---:|---:|---:|---:|---:|---:|
| Anglian Water | 880 | 23 | 14 min | 754 | 103 | 4 (13.2 h) |
| Northumbrian Water | 466 | 40 | 30 min | 400 | 26 | 4 (13.2 h) |
| Severn Trent Water | 419 | 33 | 48 min | 350 | 36 | 4 (13.2 h) |
| South West Water | 2,427 | 188 | 28 min | 1,857 | 382 | 4 (13.2 h) |
| Southern Water | 1,275 | 88 | 47 min | 1,031 | 156 | 4 (13.2 h) |
| Thames Water | 331 | 26 | 68 min | 264 | 41 | 4 (13.2 h) |
| United Utilities | 1,188 | 119 | 40 min | 984 | 69 | 4 (13.2 h) |
| Wessex Water | 1,223 | 58 | 22 min | 917 | 248 | 4 (13.2 h) |
| Yorkshire Water | 636 | 13 | 24 min | 547 | 75 | 4 (13.2 h) |
| **All England** | **8,845** | **588** | | **7,104** | **1,136** | |

- 10 England spills have lasted a week or more: often a stuck sensor rather than a real spill. They're flagged and will be left out of model training.
- Logging gaps: the GitHub schedule started late on 19 Dec, so there are a few multi-hour gaps on the first day. A spill is only missed if two whole spills happen inside one gap.
- **Scotland is excluded for now.** Scottish Water's published data was frozen from 18 Dec 22:25 UTC until about midnight on 20/21 Dec 2026 (the logger recorded it as *unknown* meanwhile). It has updated normally since and will be added once it has a few clean days.

## Will's Sussex spots

Spills during logging at overflows within 3 km of each spot, with the rain logged for that spot (last 48 h, from Open-Meteo) at the hourly check just before each spill began.

| Spot | Overflows nearby with a logged spill | Spills during logging | Rain last 48 h (range logged) |
|---|---:|---:|---|
| Hayling Island (Beachlands) | 2 | 0 | 10–31 mm |
| West Wittering | 0 | 0 | 8–30 mm |
| East Wittering | 0 | 0 | 8–30 mm |
| Bracklesham Bay | 0 | 0 | 8–30 mm |
| Selsey (East Beach) | 4 | 1 | 7–31 mm |
| Pagham | 4 | 20 | 7–30 mm |
| Bognor Regis | 6 | 0 | 6–28 mm |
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
| Start of block | Spilling now / spilled in last 24 h | 90% | 58% | 0.40 | 5,902 | 2,742 |
| Start of block | Rain forecast model | 70% | 50% | 0.42 | 3,835 | 2,742 |
| Start of block | Either of the two | 90% | 61% | 0.38 | 6,274 | 2,742 |
| Start of block | Rain model with perfect rain forecast | 69% | 44% | 0.45 | 3,410 | 2,742 |

- Same-day: trained on 2026-12-19; tested on 2026-12-20 (55,461 overflow-blocks).
- Not scored yet (1 day ahead and 2 days ahead): needs more logged days.
- Left out: 30 overflows: long spill (likely stuck sensor); 14 overflows: spill end lost; 89 overflows: pulsing (many very short spills). Scotland is left out until it has a few clean days after its feed outage.
- *Hit rate*: share of blocks with a spill that had an alert. *False alarms*: share of alerts with no spill. *CSI* = hits ÷ (hits + misses + false alarms): one number that punishes both.
- Rain is Open-Meteo's model rain (best estimate per hour, plus what was forecast 1, 2 and 3 days earlier) on a ~10 km grid, not rain gauges.

**Read with care:** with only a couple of days of logging, these numbers mostly show the tooling works. Same-day calls flatter "spilling now" alerts, because a spill already going at the start of a block usually carries on into it; the real test is 1–2 days ahead, which needs more data.

## Next steps

1. Keep collecting: the rain history updates daily (GitHub "Rain history" workflow), the overflow log hourly. Re-run this report each session.
2. As days accumulate: score 1 and 2 days ahead, split results by kind of overflow (sea, estuary, river) and water company, and try per-overflow rain thresholds.
3. Mid-January 2027 (4 weeks of data): the go/no-go summary for Will.
