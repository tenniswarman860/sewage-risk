# Forecast feasibility report

_Generated 24 Dec 2026 19:45 UTC by `analysis/report.py`. Data: Sat 19 Dec 00:58 to Thu 24 Dec 19:32 UTC (139 hours)._

**Status: collecting data.** The question this report will answer (around mid-January 2027, with 4 weeks of data): can rain forecasts predict storm overflow spills early enough to be useful, and better than simply reporting spills that have already started? Until then it shows what the logged history looks like. Numbers this early say nothing about forecasting yet.

## Spill history so far (England)

Spills that were happening at any point while the logger was running. Start and end times are the water companies' own. *Bounded* means the overflow was spilling at one hourly check and had started a new spill by the next, so the first spill's end lies somewhere in between.

| Water company | Spills | Still going | Median length | End known exactly | End bounded | Logging gaps |
|---|---:|---:|---:|---:|---:|---:|
| Anglian Water | 1,259 | 3 | 15 min | 1,108 | 148 | 11 (23.2 h) |
| Northumbrian Water | 681 | 2 | 24 min | 635 | 44 | 11 (23.2 h) |
| Severn Trent Water | 565 | 2 | 47 min | 501 | 62 | 11 (23.2 h) |
| South West Water | 3,632 | 84 | 28 min | 2,901 | 645 | 11 (23.2 h) |
| Southern Water | 1,503 | 8 | 49 min | 1,307 | 188 | 11 (23.2 h) |
| Thames Water | 411 | 4 | 75 min | 348 | 59 | 11 (23.2 h) |
| United Utilities | 1,881 | 26 | 37 min | 1,651 | 160 | 11 (23.2 h) |
| Wessex Water | 1,688 | 9 | 29 min | 1,275 | 403 | 11 (23.2 h) |
| Yorkshire Water | 784 | 3 | 16 min | 698 | 82 | 11 (23.2 h) |
| **All England** | **12,404** | **141** | | **10,424** | **1,791** | |

- 35 England spills have lasted a week or more: often a stuck sensor rather than a real spill. They're flagged and will be left out of model training.
- Logging gaps: the GitHub schedule started late on 19 Dec, so there are a few multi-hour gaps on the first day. A spill is only missed if two whole spills happen inside one gap.
- **Scotland is not in this table.** Scottish Water's published data was frozen from 18 Dec 22:25 UTC until about midnight on 20/21 Dec 2026 (the logger recorded it as *unknown* meanwhile). It has updated normally since; the forecast test below uses Scottish data from 21 Dec 00:24 UTC on.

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
| Littlehampton | 5 | 0 | 0–26 mm |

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

For every England and Scotland overflow and every 6-hour block of the day: will it spill at some point in that block? Each method makes its call before the block starts, using only what would have been known then (rain already fallen, and the rain *forecast* at that time). It is trained on the earlier days and scored on the later ones it has never seen.

![Forecast skill chart](charts/forecast_skill.svg)

| When the call is made | Method | Caught (hit rate) | False alarms | Skill (CSI) | Alerts | Blocks with a spill |
|---|---|---:|---:|---:|---:|---:|
| Start of block | Spilling now / spilled in last 24 h | 76% | 68% | 0.29 | 8,825 | 3,718 |
| Start of block | Rain forecast model | 51% | 60% | 0.29 | 4,759 | 3,718 |
| Start of block | Either of the two | 77% | 72% | 0.26 | 10,266 | 3,718 |
| Start of block | Rain model with perfect rain forecast | 51% | 58% | 0.30 | 4,487 | 3,718 |
| 1 day before | Spilling now / spilled in last 24 h | 80% | 87% | 0.13 | 5,411 | 884 |
| 1 day before | Rain forecast model | 66% | 55% | 0.36 | 1,301 | 884 |
| 1 day before | Either of the two | 80% | 87% | 0.13 | 5,429 | 884 |
| 1 day before | Rain model with perfect rain forecast | 59% | 41% | 0.42 | 883 | 884 |
| 2 days before | Spilling now / spilled in last 24 h | 73% | 85% | 0.14 | 4,294 | 877 |
| 2 days before | Rain forecast model | 70% | 67% | 0.29 | 1,883 | 877 |
| 2 days before | Either of the two | 78% | 85% | 0.14 | 4,504 | 877 |
| 2 days before | Rain model with perfect rain forecast | 69% | 60% | 0.34 | 1,536 | 877 |

- Same-day: England: trained on 2026-12-19, 2026-12-20, 2026-12-21, tested on 2026-12-22, 2026-12-23; Scotland: trained on 2026-12-22, tested on 2026-12-23 (118,133 overflow-blocks tested).
- 24 h ahead: England: trained on 2026-12-20, 2026-12-21, 2026-12-22, tested on 2026-12-23 (54,889 overflow-blocks tested).
  Scotland not scored at this lead yet (too few clean days).
- 48 h ahead: England: trained on 2026-12-21, 2026-12-22, tested on 2026-12-23 (54,593 overflow-blocks tested).
  Scotland not scored at this lead yet (too few clean days).
- Left out: 75 overflows: long spill (likely stuck sensor); 28 overflows: spill end lost; 149 overflows: pulsing (many very short spills). Scottish overflows count only from 21 Dec 00:24 UTC (after its feed outage), and only for calls made at least 24 h after that.
- *Hit rate*: share of blocks with a spill that had an alert. *False alarms*: share of alerts with no spill. *CSI* = hits ÷ (hits + misses + false alarms): one number that punishes both.
- Rain is Open-Meteo's model rain (best estimate per hour, plus what was forecast 1, 2 and 3 days earlier) on a ~10 km grid, not rain gauges.
- Rain history saved: 07 Dec to 23 Dec (17 days).

**Read with care:** with only a couple of days of logging, these numbers mostly show the tooling works. Same-day calls flatter "spilling now" alerts, because a spill already going at the start of a block usually carries on into it; the real test is 1–2 days ahead, which needs more data.

### Split by nation, kind of overflow and company (calls made 1 day ahead)

The same held-out test as above, split up. *Kind of water* is a rough guess from the name the company gives the receiving water ("North Sea", "River Tyne Estuary", "Bridgewater Canal"; South West Water and Wessex Water also tag names (C) coastal, (E) estuarine, (S) stream). Anything else named is counted as a river. Sea and estuary overflows matter most for swimmers and surfers on the coast. "Better" means a CSI difference of at least 0.03; groups with fewer than 30 spill blocks are not judged.

| Nation | Overflow-blocks tested | Blocks with a spill | Spilling now: CSI | Rain model: CSI | Which is better |
|---|---:|---:|---:|---:|---|
| England | 54,889 | 884 | 0.13 | 0.36 (66% caught, 55% false) | rain model better |

Scotland has only enough clean days to score calls made same day so far:

| Nation | Overflow-blocks tested | Blocks with a spill | Spilling now: CSI | Rain model: CSI | Which is better |
|---|---:|---:|---:|---:|---|
| Scotland | 7,822 | 1,576 | 0.42 | 0.21 (22% caught, 18% false) | spilling-now better |

| Kind of water | Overflow-blocks tested | Blocks with a spill | Spilling now: CSI | Rain model: CSI | Which is better |
|---|---:|---:|---:|---:|---|
| sea | 1,969 | 32 | 0.10 | 0.21 (44% caught, 71% false) | rain model better |
| estuary | 3,830 | 82 | 0.14 | 0.39 (62% caught, 48% false) | rain model better |
| river | 48,124 | 758 | 0.13 | 0.36 (67% caught, 55% false) | rain model better |
| lake or canal | 954 | 12 | 0.14 | 0.52 (92% caught, 45% false) | too few spills to judge |

| Water company | Overflow-blocks tested | Blocks with a spill | Spilling now: CSI | Rain model: CSI | Which is better |
|---|---:|---:|---:|---:|---|
| Anglian Water | 5,375 | 34 | 0.06 | 0.17 (38% caught, 76% false) | rain model better |
| Northumbrian Water | 5,945 | 106 | 0.06 | 0.01 (1% caught, 0% false) | spilling-now better |
| Severn Trent Water | 9,584 | 25 | 0.04 | 0.50 (92% caught, 48% false) | too few spills to judge |
| South West Water | 5,086 | 369 | 0.31 | 0.56 (88% caught, 39% false) | rain model better |
| Southern Water | 3,945 | 76 | 0.14 | 0.26 (95% caught, 74% false) | rain model better |
| Thames Water | 2,286 | 27 | 0.13 | 0.19 (67% caught, 80% false) | too few spills to judge |
| United Utilities | 8,695 | 143 | 0.07 | 0.28 (48% caught, 59% false) | rain model better |
| Wessex Water | 5,517 | 71 | 0.20 | 0.44 (84% caught, 52% false) | rain model better |
| Yorkshire Water | 8,456 | 33 | 0.04 | 0.04 (6% caught, 88% false) | about level |

_With so few test days, one wet day at one company can swing these numbers. Treat them as a first sketch of where forecasts might help most._

## Next steps

1. Keep collecting: the rain history updates daily (GitHub "Rain history" workflow), the overflow log hourly. Re-run this report each session.
2. As days accumulate: try per-overflow rain thresholds, and watch whether the split by nation, kind of water and company holds up over more days.
3. Mid-January 2027 (4 weeks of data): the go/no-go summary for Will.
