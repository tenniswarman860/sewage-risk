# Forecast feasibility report

_Generated 28 Dec 2026 19:46 UTC by `analysis/report.py`. Data: Sat 19 Dec 00:58 to Mon 28 Dec 18:52 UTC (234 hours)._

**Status: collecting data.** The question this report will answer (around mid-January 2027, with 4 weeks of data): can rain forecasts predict storm overflow spills early enough to be useful, and better than simply reporting spills that have already started? Until then it shows what the logged history looks like. Numbers this early say nothing about forecasting yet.

## Spill history so far (England)

Spills that were happening at any point while the logger was running. Start and end times are the water companies' own. *Bounded* means the overflow was spilling at one hourly check and had started a new spill by the next, so the first spill's end lies somewhere in between.

| Water company | Spills | Still going | Median length | End known exactly | End bounded | Logging gaps |
|---|---:|---:|---:|---:|---:|---:|
| Anglian Water | 1,718 | 3 | 15 min | 1,494 | 221 | 14 (29.7 h) |
| Northumbrian Water | 1,047 | 2 | 20 min | 948 | 97 | 14 (29.7 h) |
| Severn Trent Water | 1,100 | 5 | 31 min | 1,001 | 94 | 14 (29.7 h) |
| South West Water | 5,237 | 65 | 26 min | 4,230 | 939 | 16 (32.7 h) |
| Southern Water | 1,593 | 4 | 47 min | 1,399 | 190 | 14 (29.7 h) |
| Thames Water | 437 | 1 | 75 min | 376 | 60 | 14 (29.7 h) |
| United Utilities | 4,423 | 46 | 40 min | 3,878 | 393 | 14 (29.7 h) |
| Wessex Water | 2,220 | 11 | 28 min | 1,645 | 563 | 14 (29.7 h) |
| Yorkshire Water | 1,814 | 3 | 19 min | 1,624 | 186 | 16 (31.7 h) |
| **All England** | **19,589** | **140** | | **16,595** | **2,743** | |

- 62 England spills have lasted a week or more: often a stuck sensor rather than a real spill. They're flagged and will be left out of model training.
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

## Forecast test

For every England and Scotland overflow and every 6-hour block of the day: will it spill at some point in that block? Each method makes its call before the block starts, using only what would have been known then (rain already fallen, and the rain *forecast* at that time). It is trained on the earlier days and scored on the later ones it has never seen.

![Forecast skill chart](charts/forecast_skill.svg)

| When the call is made | Method | Caught (hit rate) | False alarms | Skill (CSI) | Alerts | Blocks with a spill |
|---|---|---:|---:|---:|---:|---:|
| Start of block | Spilling now / spilled in last 24 h | 55% | 76% | 0.20 | 10,287 | 4,493 |
| Start of block | Rain forecast model | 31% | 65% | 0.20 | 3,950 | 4,493 |
| Start of block | Each overflow's own rain trigger | 37% | 63% | 0.23 | 4,462 | 4,493 |
| Start of block | Either of the two | 61% | 78% | 0.19 | 12,538 | 4,493 |
| Start of block | Rain model with perfect rain forecast | 36% | 61% | 0.23 | 4,195 | 4,493 |
| 1 day before | Spilling now / spilled in last 24 h | 23% | 73% | 0.14 | 3,502 | 4,159 |
| 1 day before | Rain forecast model | 24% | 55% | 0.19 | 2,253 | 4,159 |
| 1 day before | Each overflow's own rain trigger | 31% | 54% | 0.23 | 2,793 | 4,159 |
| 1 day before | Either of the two | 33% | 72% | 0.18 | 4,895 | 4,159 |
| 1 day before | Rain model with perfect rain forecast | 27% | 55% | 0.20 | 2,459 | 4,159 |
| 2 days before | Spilling now / spilled in last 24 h | 20% | 60% | 0.15 | 2,061 | 4,150 |
| 2 days before | Rain forecast model | 18% | 45% | 0.16 | 1,355 | 4,150 |
| 2 days before | Each overflow's own rain trigger | 27% | 50% | 0.21 | 2,300 | 4,150 |
| 2 days before | Either of the two | 24% | 60% | 0.18 | 2,498 | 4,150 |
| 2 days before | Rain model with perfect rain forecast | 19% | 42% | 0.17 | 1,361 | 4,150 |

- Same-day: England: trained on 2026-12-19, 2026-12-20, 2026-12-21, 2026-12-22, 2026-12-23, 2026-12-24, tested on 2026-12-25, 2026-12-26, 2026-12-27; Scotland: trained on 2026-12-22, 2026-12-23, 2026-12-24, 2026-12-25, tested on 2026-12-26, 2026-12-27 (168,081 overflow-blocks tested).
- 24 h ahead: England: trained on 2026-12-20, 2026-12-21, 2026-12-22, 2026-12-23, 2026-12-24, 2026-12-25, tested on 2026-12-26, 2026-12-27; Scotland: trained on 2026-12-23, 2026-12-24, 2026-12-25, tested on 2026-12-26, 2026-12-27 (113,107 overflow-blocks tested).
- 48 h ahead: England: trained on 2026-12-21, 2026-12-22, 2026-12-23, 2026-12-24, 2026-12-25, tested on 2026-12-26, 2026-12-27; Scotland: trained on 2026-12-24, 2026-12-25, 2026-12-26, tested on 2026-12-27 (110,832 overflow-blocks tested).
- Left out: 109 overflows: long spill (likely stuck sensor); 108 overflows: spill end lost; 197 overflows: pulsing (many very short spills). Scottish overflows count only from 21 Dec 00:24 UTC (after its feed outage), and only for calls made at least 24 h after that.
- *Hit rate*: share of blocks with a spill that had an alert. *False alarms*: share of alerts with no spill. *CSI* = hits ÷ (hits + misses + false alarms): one number that punishes both.
- Rain is Open-Meteo's model rain (best estimate per hour, plus what was forecast 1, 2 and 3 days earlier) on a ~10 km grid, not rain gauges.
- Rain history saved: 07 Dec to 27 Dec (21 days).

**Read with care:** this is one split of a short record, so a single wet or dry test day moves these numbers a lot; the day-by-day test below is the steadier guide. Same-day calls flatter "spilling now" alerts, because a spill already going at the start of a block usually carries on into it; the real test is 1–2 days ahead.

### Day by day

A steadier test than one split: each day is scored by models trained only on the days before it (at least 3), so every day after the first few is a test day and the result can be checked on wet and dry days alike. *Each overflow's own rain trigger* alerts when rain already fallen plus rain forecast reaches the level that best separated that overflow's spills from its dry spells in training; overflows with fewer than 2 training spills use the rain model instead.

**Calls made at the start of the block**

| Day tested | Rain (average at overflows) | Blocks with a spill | Spilling now | Rain model | Own rain trigger | Best |
|---|---:|---:|---:|---:|---:|---|
| Tue 22 Dec | 0.3 mm | 1,242 | 0.20 | 0.32 | 0.28 | rain model |
| Wed 23 Dec | 1.8 mm | 2,128 | 0.35 | 0.22 | 0.18 | spilling now |
| Thu 24 Dec | 0.9 mm | 1,097 | 0.26 | 0.30 | 0.27 | rain model |
| Fri 25 Dec | 0.4 mm | 679 | 0.38 | 0.30 | 0.33 | spilling now |
| Sat 26 Dec | 6.9 mm | 3,045 | 0.26 | 0.17 | 0.21 | spilling now |
| Sun 27 Dec | 1.2 mm | 1,133 | 0.15 | 0.28 | 0.18 | rain model |
| **All days** | | | **0.24** | **0.25** | **0.23** | rain model |

Best on the day: spilling now 3 of 6, rain model 3 of 6, own rain trigger 0 of 6.

**Calls made 1 day before**

| Day tested | Rain (average at overflows) | Blocks with a spill | Spilling now | Rain model | Own rain trigger | Best |
|---|---:|---:|---:|---:|---:|---|
| Wed 23 Dec | 1.6 mm | 1,990 | 0.15 | 0.16 | 0.09 | rain model |
| Thu 24 Dec | 0.9 mm | 1,095 | 0.21 | 0.26 | 0.24 | rain model |
| Fri 25 Dec | 0.4 mm | 678 | 0.17 | 0.29 | 0.27 | rain model |
| Sat 26 Dec | 6.9 mm | 3,038 | 0.11 | 0.15 | 0.19 | own rain trigger |
| Sun 27 Dec | 1.2 mm | 1,121 | 0.17 | 0.26 | 0.25 | rain model |
| **All days** | | | **0.16** | **0.22** | **0.20** | rain model |

Best on the day: spilling now 0 of 5, rain model 4 of 5, own rain trigger 1 of 5.

**Calls made 2 days before**

| Day tested | Rain (average at overflows) | Blocks with a spill | Spilling now | Rain model | Own rain trigger | Best |
|---|---:|---:|---:|---:|---:|---|
| Thu 24 Dec | 0.6 mm | 911 | 0.10 | 0.16 | 0.10 | rain model |
| Fri 25 Dec | 0.4 mm | 674 | 0.18 | 0.38 | 0.29 | rain model |
| Sat 26 Dec | 6.9 mm | 3,033 | 0.12 | 0.11 | 0.17 | own rain trigger |
| Sun 27 Dec | 1.2 mm | 1,117 | 0.24 | 0.31 | 0.22 | rain model |
| **All days** | | | **0.14** | **0.21** | **0.19** | rain model |

Best on the day: spilling now 0 of 4, rain model 3 of 4, own rain trigger 1 of 4.

Numbers are CSI (higher is better). Rain is Open-Meteo's best estimate of what actually fell that day, averaged over the overflows scored.

### Split by nation, kind of overflow and company (calls made 1 day ahead)

The same held-out test as above, split up. *Kind of water* is a rough guess from the name the company gives the receiving water ("North Sea", "River Tyne Estuary", "Bridgewater Canal"; South West Water and Wessex Water also tag names (C) coastal, (E) estuarine, (S) stream). Anything else named is counted as a river. Sea and estuary overflows matter most for swimmers and surfers on the coast. "Better" means a CSI difference of at least 0.03; groups with fewer than 30 spill blocks are not judged.

| Nation | Overflow-blocks tested | Blocks with a spill | Spilling now: CSI | Rain model: CSI | Which is better |
|---|---:|---:|---:|---:|---|
| England | 109,035 | 4,159 | 0.14 | 0.19 (24% caught, 55% false) | rain model better |

| Kind of water | Overflow-blocks tested | Blocks with a spill | Spilling now: CSI | Rain model: CSI | Which is better |
|---|---:|---:|---:|---:|---|
| sea | 4,216 | 113 | 0.13 | 0.21 (28% caught, 54% false) | rain model better |
| estuary | 8,107 | 256 | 0.12 | 0.26 (34% caught, 50% false) | rain model better |
| river | 98,606 | 3,684 | 0.14 | 0.18 (23% caught, 56% false) | rain model better |
| lake or canal | 2,154 | 105 | 0.23 | 0.26 (30% caught, 38% false) | about level |
| unknown | 24 | 1 | 0.00 | 0.00 (0% caught, – false) | too few spills to judge |

| Water company | Overflow-blocks tested | Blocks with a spill | Spilling now: CSI | Rain model: CSI | Which is better |
|---|---:|---:|---:|---:|---|
| Anglian Water | 10,683 | 161 | 0.13 | 0.15 (19% caught, 56% false) | about level |
| Northumbrian Water | 11,892 | 140 | 0.05 | 0.06 (8% caught, 74% false) | about level |
| Severn Trent Water | 19,249 | 415 | 0.02 | 0.05 (6% caught, 60% false) | rain model better |
| South West Water | 9,880 | 678 | 0.28 | 0.36 (62% caught, 54% false) | rain model better |
| Southern Water | 7,888 | 34 | 0.21 | 0.06 (53% caught, 93% false) | spilling-now better |
| Thames Water | 4,552 | 25 | 0.20 | 0.09 (56% caught, 90% false) | too few spills to judge |
| United Utilities | 16,948 | 1,920 | 0.15 | 0.18 (19% caught, 19% false) | about level |
| Wessex Water | 11,112 | 228 | 0.19 | 0.23 (41% caught, 65% false) | rain model better |
| Yorkshire Water | 16,831 | 558 | 0.06 | 0.04 (5% caught, 46% false) | about level |

_With so few test days, one wet day at one company can swing these numbers. Treat them as a first sketch of where forecasts might help most._

## Next steps

1. Keep collecting: the rain history updates daily (GitHub "Rain history" workflow), the overflow log hourly. Re-run this report each session.
2. As days accumulate: watch whether the day-by-day result holds on more wet days, whether each overflow's own rain trigger settles down with more training spills, and whether the split by nation, kind of water and company holds up.
3. Mid-January 2027 (4 weeks of data): the go/no-go summary for Will.
