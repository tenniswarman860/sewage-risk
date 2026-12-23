# Forecast feasibility report

_Generated 23 Dec 2026 19:44 UTC by `analysis/report.py`. Data: Sat 19 Dec 00:58 to Wed 23 Dec 18:58 UTC (114 hours)._

**Status: collecting data.** The question this report will answer (around mid-January 2027, with 4 weeks of data): can rain forecasts predict storm overflow spills early enough to be useful, and better than simply reporting spills that have already started? Until then it shows what the logged history looks like. Numbers this early say nothing about forecasting yet.

## Spill history so far (England)

Spills that were happening at any point while the logger was running. Start and end times are the water companies' own. *Bounded* means the overflow was spilling at one hourly check and had started a new spill by the next, so the first spill's end lies somewhere in between.

| Water company | Spills | Still going | Median length | End known exactly | End bounded | Logging gaps |
|---|---:|---:|---:|---:|---:|---:|
| Anglian Water | 1,169 | 4 | 14 min | 1,030 | 135 | 9 (20.4 h) |
| Northumbrian Water | 618 | 6 | 23 min | 575 | 37 | 9 (20.4 h) |
| Severn Trent Water | 527 | 6 | 49 min | 470 | 51 | 9 (20.4 h) |
| South West Water | 3,312 | 94 | 28 min | 2,650 | 567 | 9 (20.4 h) |
| Southern Water | 1,458 | 13 | 49 min | 1,262 | 183 | 9 (20.4 h) |
| Thames Water | 399 | 3 | 75 min | 339 | 57 | 9 (20.4 h) |
| United Utilities | 1,666 | 29 | 39 min | 1,473 | 128 | 9 (20.4 h) |
| Wessex Water | 1,551 | 18 | 28 min | 1,176 | 356 | 9 (20.4 h) |
| Yorkshire Water | 739 | 4 | 17 min | 655 | 79 | 9 (20.4 h) |
| **All England** | **11,439** | **177** | | **9,630** | **1,593** | |

- 27 England spills have lasted a week or more: often a stuck sensor rather than a real spill. They're flagged and will be left out of model training.
- Logging gaps: the GitHub schedule started late on 19 Dec, so there are a few multi-hour gaps on the first day. A spill is only missed if two whole spills happen inside one gap.
- **Scotland is excluded for now.** Scottish Water's published data was frozen from 18 Dec 22:25 UTC until about midnight on 20/21 Dec 2026 (the logger recorded it as *unknown* meanwhile). It has updated normally since and will be added once it has a few clean days.

## Will's Sussex spots

Spills during logging at overflows within 3 km of each spot, with the rain logged for that spot (last 48 h, from Open-Meteo) at the hourly check just before each spill began.

| Spot | Overflows nearby with a logged spill | Spills during logging | Rain last 48 h (range logged) |
|---|---:|---:|---|
| Hayling Island (Beachlands) | 2 | 0 | 0–31 mm |
| West Wittering | 0 | 0 | 0–30 mm |
| East Wittering | 0 | 0 | 0–30 mm |
| Bracklesham Bay | 0 | 0 | 0–30 mm |
| Selsey (East Beach) | 4 | 1 | 0–31 mm |
| Pagham | 4 | 20 | 0–30 mm |
| Bognor Regis | 6 | 0 | 0–28 mm |
| Littlehampton | 5 | 0 | 1–26 mm |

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
| Start of block | Spilling now / spilled in last 24 h | 95% | 77% | 0.23 | 5,512 | 1,315 |
| Start of block | Rain forecast model | 79% | 57% | 0.39 | 2,393 | 1,315 |
| Start of block | Either of the two | 96% | 79% | 0.21 | 5,955 | 1,315 |
| Start of block | Rain model with perfect rain forecast | 77% | 54% | 0.40 | 2,221 | 1,315 |
| 1 day before | Spilling now / spilled in last 24 h | 81% | 76% | 0.23 | 4,380 | 1,305 |
| 1 day before | Rain forecast model | 89% | 68% | 0.30 | 3,686 | 1,305 |
| 1 day before | Either of the two | 92% | 79% | 0.21 | 5,664 | 1,305 |
| 1 day before | Rain model with perfect rain forecast | 90% | 72% | 0.27 | 4,256 | 1,305 |
| 2 days before | Spilling now / spilled in last 24 h | 80% | 82% | 0.18 | 5,638 | 1,300 |
| 2 days before | Rain forecast model | 88% | 63% | 0.35 | 3,043 | 1,300 |
| 2 days before | Either of the two | 92% | 82% | 0.17 | 6,762 | 1,300 |
| 2 days before | Rain model with perfect rain forecast | 93% | 80% | 0.20 | 5,911 | 1,300 |

- Same-day: trained on 2026-12-19, 2026-12-20, 2026-12-21; tested on 2026-12-22 (55,193 overflow-blocks).
- 24 h ahead: trained on 2026-12-20, 2026-12-21; tested on 2026-12-22 (54,889 overflow-blocks).
- 48 h ahead: trained on 2026-12-21; tested on 2026-12-22 (54,707 overflow-blocks).
- Left out: 47 overflows: long spill (likely stuck sensor); 23 overflows: spill end lost; 114 overflows: pulsing (many very short spills). Scotland is left out until it has a few clean days after its feed outage.
- *Hit rate*: share of blocks with a spill that had an alert. *False alarms*: share of alerts with no spill. *CSI* = hits ÷ (hits + misses + false alarms): one number that punishes both.
- Rain is Open-Meteo's model rain (best estimate per hour, plus what was forecast 1, 2 and 3 days earlier) on a ~10 km grid, not rain gauges.
- Rain history saved: 07 Dec to 22 Dec (16 days).

**Read with care:** with only a couple of days of logging, these numbers mostly show the tooling works. Same-day calls flatter "spilling now" alerts, because a spill already going at the start of a block usually carries on into it; the real test is 1–2 days ahead, which needs more data.

### Split by kind of overflow and by company (calls made 1 day ahead)

The same held-out test as above, split up. *Kind of water* is a rough guess from the name the company gives the receiving water ("North Sea", "River Tyne Estuary", "Bridgewater Canal"; South West Water and Wessex Water also tag names (C) coastal, (E) estuarine, (S) stream). Anything else named is counted as a river. Sea and estuary overflows matter most for swimmers and surfers on the coast. "Better" means a CSI difference of at least 0.03; groups with fewer than 30 spill blocks are not judged.

| Kind of water | Overflow-blocks tested | Blocks with a spill | Spilling now: CSI | Rain model: CSI | Which is better |
|---|---:|---:|---:|---:|---|
| sea | 1,966 | 48 | 0.16 | 0.22 (83% caught, 77% false) | rain model better |
| estuary | 3,832 | 122 | 0.22 | 0.27 (89% caught, 72% false) | rain model better |
| river | 48,128 | 1,111 | 0.23 | 0.31 (89% caught, 68% false) | rain model better |
| lake or canal | 951 | 24 | 0.31 | 0.37 (92% caught, 61% false) | too few spills to judge |

| Water company | Overflow-blocks tested | Blocks with a spill | Spilling now: CSI | Rain model: CSI | Which is better |
|---|---:|---:|---:|---:|---|
| Anglian Water | 5,327 | 63 | 0.08 | 0.14 (56% caught, 84% false) | rain model better |
| Northumbrian Water | 5,968 | 12 | 0.01 | 0.02 (58% caught, 98% false) | too few spills to judge |
| Severn Trent Water | 9,570 | 70 | 0.14 | 0.28 (73% caught, 69% false) | rain model better |
| South West Water | 5,124 | 553 | 0.46 | 0.57 (95% caught, 42% false) | rain model better |
| Southern Water | 3,944 | 193 | 0.19 | 0.27 (96% caught, 73% false) | rain model better |
| Thames Water | 2,284 | 81 | 0.27 | 0.34 (89% caught, 65% false) | rain model better |
| United Utilities | 8,680 | 196 | 0.12 | 0.21 (85% caught, 78% false) | rain model better |
| Wessex Water | 5,536 | 112 | 0.30 | 0.40 (94% caught, 59% false) | rain model better |
| Yorkshire Water | 8,456 | 25 | 0.07 | 0.19 (56% caught, 77% false) | too few spills to judge |

_With so few test days, one wet day at one company can swing these numbers. Treat them as a first sketch of where forecasts might help most._

## Next steps

1. Keep collecting: the rain history updates daily (GitHub "Rain history" workflow), the overflow log hourly. Re-run this report each session.
2. As days accumulate: add Scotland (clean since 21 Dec), try per-overflow rain thresholds, and watch whether the split by kind of water and company holds up over more days.
3. Mid-January 2027 (4 weeks of data): the go/no-go summary for Will.
