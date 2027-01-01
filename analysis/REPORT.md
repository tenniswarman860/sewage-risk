# Forecast feasibility report

_Generated 01 Jan 2027 19:47 UTC by `analysis/report.py`. Data: Sat 19 Dec 00:58 to Fri 01 Jan 19:28 UTC (330 hours)._

**Status: collecting data.** The question this report will answer (around mid-January 2027, with 4 weeks of data): can rain forecasts predict storm overflow spills early enough to be useful, and better than simply reporting spills that have already started? Until then it shows what the logged history looks like. Numbers this early say nothing about forecasting yet.

## Spill history so far (England)

Spills that were happening at any point while the logger was running. Start and end times are the water companies' own. *Bounded* means the overflow was spilling at one hourly check and had started a new spill by the next, so the first spill's end lies somewhere in between.

| Water company | Spills | Still going | Median length | End known exactly | End bounded | Logging gaps |
|---|---:|---:|---:|---:|---:|---:|
| Anglian Water | 2,300 | 38 | 15 min | 1,963 | 297 | 21 (41.3 h) |
| Northumbrian Water | 1,264 | 1 | 18 min | 1,155 | 106 | 21 (41.3 h) |
| Severn Trent Water | 1,947 | 49 | 29 min | 1,759 | 139 | 22 (43.3 h) |
| South West Water | 6,957 | 146 | 26 min | 5,612 | 1,197 | 23 (44.3 h) |
| Southern Water | 2,439 | 155 | 46 min | 2,040 | 244 | 21 (41.3 h) |
| Thames Water | 666 | 90 | 75 min | 501 | 75 | 21 (41.3 h) |
| United Utilities | 6,148 | 38 | 36 min | 5,401 | 562 | 21 (41.3 h) |
| Wessex Water | 3,544 | 98 | 28 min | 2,635 | 810 | 21 (41.3 h) |
| Yorkshire Water | 3,457 | 15 | 21 min | 3,056 | 385 | 23 (43.3 h) |
| **All England** | **28,722** | **630** | | **24,122** | **3,815** | |

- 68 England spills have lasted a week or more: often a stuck sensor rather than a real spill. They're flagged and will be left out of model training.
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
| Selsey (East Beach) | 4 | 2 | 0–31 mm |
| Pagham | 4 | 27 | 0–30 mm |
| Bognor Regis | 6 | 0 | 0–28 mm |
| Littlehampton | 5 | 2 | 0–26 mm |

<details><summary>Every Sussex spill logged so far</summary>

| Spot | Overflow | Receiving water | Started | Ended | Length | Rain last 48 h before start |
|---|---|---|---|---|---:|---:|
| Littlehampton | SWS00234 | Arun | Fri 01 Jan 07:32 | Fri 01 Jan 07:58 | 26 min | 3.2 mm |
| Littlehampton | SWS00796 | Arun | Fri 01 Jan 07:40 | Fri 01 Jan 11:06 | 3.4 h | 3.2 mm |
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
| Pagham | SWS00077 | English Channel | Fri 01 Jan 06:31 | Fri 01 Jan 06:36 | 5 min | 2.8 mm |
| Pagham | SWS00077 | English Channel | Fri 01 Jan 10:12 | Fri 01 Jan 10:19 | 7 min | 9.3 mm |
| Pagham | SWS00077 | English Channel | Fri 01 Jan 11:11 | Fri 01 Jan 11:17 | 6 min | 8.6 mm |
| Pagham | SWS00077 | English Channel | Fri 01 Jan 11:38 | Fri 01 Jan 11:59 | 21 min | 8.6 mm |
| Pagham | SWS00077 | English Channel | Fri 01 Jan 13:28 | Fri 01 Jan 13:32 | 4 min | 9.7 mm |
| Pagham | SWS00077 | English Channel | Fri 01 Jan 14:35 | Fri 01 Jan 14:38 | 3 min | 9.8 mm |
| Pagham | SWS00077 | English Channel | Fri 01 Jan 15:17 | Fri 01 Jan 15:20 | 3 min | 10.2 mm |
| Selsey (East Beach) | SWS00632 | English Channel | Sat 19 Dec 23:29 | Sun 20 Dec 02:14 | 2.8 h | 27.0 mm |
| Selsey (East Beach) | SWS00632 | English Channel | Fri 01 Jan 08:33 | Fri 01 Jan 09:37 | 1.1 h | 6.5 mm |

</details>

Early observation: an overflow that logs very short spills (a few minutes) at regular intervals is likely a pumping cycle or sensor behaviour rather than rain-driven spilling. The model step will check for these patterns and treat them separately.

## Forecast test

For every England and Scotland overflow and every 6-hour block of the day: will it spill at some point in that block? Each method makes its call before the block starts, using only what would have been known then (rain already fallen, and the rain *forecast* at that time). It is trained on the earlier days and scored on the later ones it has never seen.

![Forecast skill chart](charts/forecast_skill.svg)

| When the call is made | Method | Caught (hit rate) | False alarms | Skill (CSI) | Alerts | Blocks with a spill |
|---|---|---:|---:|---:|---:|---:|
| Start of block | Spilling now / spilled in last 24 h | 69% | 66% | 0.29 | 14,223 | 6,992 |
| Start of block | Rain forecast model | 61% | 66% | 0.28 | 12,494 | 6,992 |
| Start of block | Each overflow's own rain trigger | 57% | 69% | 0.25 | 12,707 | 6,992 |
| Start of block | Either of the two | 80% | 73% | 0.25 | 20,698 | 6,992 |
| Start of block | Rain model with perfect rain forecast | 61% | 59% | 0.32 | 10,456 | 6,992 |
| 1 day before | Spilling now / spilled in last 24 h | 49% | 80% | 0.16 | 16,806 | 6,693 |
| 1 day before | Rain forecast model | 54% | 65% | 0.27 | 10,297 | 6,693 |
| 1 day before | Each overflow's own rain trigger | 50% | 76% | 0.19 | 13,829 | 6,693 |
| 1 day before | Either of the two | 66% | 80% | 0.18 | 21,834 | 6,693 |
| 1 day before | Rain model with perfect rain forecast | 55% | 62% | 0.29 | 9,600 | 6,693 |
| 2 days before | Spilling now / spilled in last 24 h | 38% | 83% | 0.13 | 11,031 | 4,993 |
| 2 days before | Rain forecast model | 38% | 62% | 0.23 | 4,973 | 4,993 |
| 2 days before | Each overflow's own rain trigger | 39% | 80% | 0.15 | 9,578 | 4,993 |
| 2 days before | Either of the two | 46% | 82% | 0.15 | 12,635 | 4,993 |
| 2 days before | Rain model with perfect rain forecast | 36% | 56% | 0.25 | 4,074 | 4,993 |

- Same-day: England: trained on 2026-12-19, 2026-12-20, 2026-12-21, 2026-12-22, 2026-12-23, 2026-12-24, 2026-12-25, 2026-12-26, 2026-12-27, tested on 2026-12-28, 2026-12-29, 2026-12-30, 2026-12-31; Scotland: trained on 2026-12-22, 2026-12-23, 2026-12-24, 2026-12-25, 2026-12-26, 2026-12-27, 2026-12-28, tested on 2026-12-29, 2026-12-30, 2026-12-31 (238,908 overflow-blocks tested).
- 24 h ahead: England: trained on 2026-12-20, 2026-12-21, 2026-12-22, 2026-12-23, 2026-12-24, 2026-12-25, 2026-12-26, 2026-12-27, tested on 2026-12-28, 2026-12-29, 2026-12-30, 2026-12-31; Scotland: trained on 2026-12-23, 2026-12-24, 2026-12-25, 2026-12-26, 2026-12-27, 2026-12-28, tested on 2026-12-29, 2026-12-30, 2026-12-31 (236,949 overflow-blocks tested).
- 48 h ahead: England: trained on 2026-12-21, 2026-12-22, 2026-12-23, 2026-12-24, 2026-12-25, 2026-12-26, 2026-12-27, 2026-12-28, tested on 2026-12-29, 2026-12-30, 2026-12-31; Scotland: trained on 2026-12-24, 2026-12-25, 2026-12-26, 2026-12-27, 2026-12-28, 2026-12-29, tested on 2026-12-30, 2026-12-31 (175,126 overflow-blocks tested).
- Left out: 119 overflows: spill end lost; 144 overflows: long spill (likely stuck sensor); 294 overflows: pulsing (many very short spills). Scottish overflows count only from 21 Dec 00:24 UTC (after its feed outage), and only for calls made at least 24 h after that.
- *Hit rate*: share of blocks with a spill that had an alert. *False alarms*: share of alerts with no spill. *CSI* = hits ÷ (hits + misses + false alarms): one number that punishes both.
- Rain is Open-Meteo's model rain (best estimate per hour, plus what was forecast 1, 2 and 3 days earlier) on a ~10 km grid, not rain gauges.
- Rain history saved: 07 Dec to 31 Dec (25 days).

**Read with care:** this is one split of a short record, so a single wet or dry test day moves these numbers a lot; the day-by-day test below is the steadier guide. Same-day calls flatter "spilling now" alerts, because a spill already going at the start of a block usually carries on into it; the real test is 1–2 days ahead.

### Day by day

A steadier test than one split: each day is scored by models trained only on the days before it (at least 3), so every day after the first few is a test day and the result can be checked on wet and dry days alike. *Each overflow's own rain trigger* alerts when rain already fallen plus rain forecast reaches the level that best separated that overflow's spills from its dry spells in training; overflows with fewer than 2 training spills use the rain model instead.

**Calls made at the start of the block**

| Day tested | Rain (average at overflows) | Blocks with a spill | Spilling now | Rain model | Own rain trigger | Best |
|---|---:|---:|---:|---:|---:|---|
| Tue 22 Dec | 0.3 mm | 1,162 | 0.19 | 0.32 | 0.28 | rain model |
| Wed 23 Dec | 1.8 mm | 1,998 | 0.34 | 0.20 | 0.16 | spilling now |
| Thu 24 Dec | 0.9 mm | 972 | 0.24 | 0.27 | 0.24 | rain model |
| Fri 25 Dec | 0.4 mm | 591 | 0.35 | 0.26 | 0.29 | spilling now |
| Sat 26 Dec | 6.9 mm | 2,931 | 0.25 | 0.16 | 0.20 | spilling now |
| Sun 27 Dec | 1.2 mm | 1,084 | 0.15 | 0.28 | 0.18 | rain model |
| Mon 28 Dec | 0.5 mm | 788 | 0.30 | 0.30 | 0.25 | rain model |
| Tue 29 Dec | 3.9 mm | 2,487 | 0.41 | 0.32 | 0.31 | spilling now |
| Wed 30 Dec | 2.9 mm | 2,188 | 0.27 | 0.29 | 0.26 | rain model |
| Thu 31 Dec | 3.4 mm | 1,854 | 0.27 | 0.28 | 0.21 | rain model |
| **All days** | | | **0.26** | **0.27** | **0.24** | rain model |

Best on the day: spilling now 4 of 10, rain model 6 of 10, own rain trigger 0 of 10.

**Calls made 1 day before**

| Day tested | Rain (average at overflows) | Blocks with a spill | Spilling now | Rain model | Own rain trigger | Best |
|---|---:|---:|---:|---:|---:|---|
| Wed 23 Dec | 1.6 mm | 1,876 | 0.14 | 0.16 | 0.09 | rain model |
| Thu 24 Dec | 0.9 mm | 970 | 0.19 | 0.23 | 0.21 | rain model |
| Fri 25 Dec | 0.4 mm | 590 | 0.15 | 0.25 | 0.24 | rain model |
| Sat 26 Dec | 6.9 mm | 2,925 | 0.11 | 0.15 | 0.19 | own rain trigger |
| Sun 27 Dec | 1.2 mm | 1,076 | 0.17 | 0.26 | 0.25 | rain model |
| Mon 28 Dec | 0.2 mm | 462 | 0.06 | 0.33 | 0.13 | rain model |
| Tue 29 Dec | 3.8 mm | 2,208 | 0.22 | 0.33 | 0.22 | rain model |
| Wed 30 Dec | 2.9 mm | 2,180 | 0.28 | 0.27 | 0.23 | spilling now |
| Thu 31 Dec | 3.4 mm | 1,843 | 0.17 | 0.24 | 0.20 | rain model |
| **All days** | | | **0.16** | **0.24** | **0.20** | rain model |

Best on the day: spilling now 1 of 9, rain model 7 of 9, own rain trigger 1 of 9.

**Calls made 2 days before**

| Day tested | Rain (average at overflows) | Blocks with a spill | Spilling now | Rain model | Own rain trigger | Best |
|---|---:|---:|---:|---:|---:|---|
| Thu 24 Dec | 0.6 mm | 808 | 0.09 | 0.16 | 0.10 | rain model |
| Fri 25 Dec | 0.4 mm | 586 | 0.15 | 0.34 | 0.27 | rain model |
| Sat 26 Dec | 6.9 mm | 2,920 | 0.11 | 0.10 | 0.17 | own rain trigger |
| Sun 27 Dec | 1.2 mm | 1,073 | 0.23 | 0.30 | 0.21 | rain model |
| Mon 28 Dec | 0.2 mm | 462 | 0.08 | 0.26 | 0.12 | rain model |
| Tue 29 Dec | 3.3 mm | 1,251 | 0.07 | 0.18 | 0.11 | rain model |
| Wed 30 Dec | 2.8 mm | 1,906 | 0.22 | 0.24 | 0.14 | rain model |
| Thu 31 Dec | 3.4 mm | 1,836 | 0.18 | 0.28 | 0.21 | rain model |
| **All days** | | | **0.12** | **0.23** | **0.16** | rain model |

Best on the day: spilling now 0 of 8, rain model 7 of 8, own rain trigger 1 of 8.

Numbers are CSI (higher is better). Rain is Open-Meteo's best estimate of what actually fell that day, averaged over the overflows scored.

### Per bathing water (what the website shows)

The same calls, scored per bathing water instead of per overflow: a site counts as having a spill in a 6-hour block if any of its overflows spilled, and as alerted if any of them was alerted. Scored twice: with only the overflows within 3 km, and adding those up rivers and harbour channels that flow to it (up to 20 km along the water, from the river mapping). Day-by-day test, all days pooled.

| When the call is made | Overflows counted | Sites | Site-blocks with a spill | Spilling now | Rain model | Own rain trigger |
|---|---|---:|---:|---:|---:|---:|
| Start of block | 3 km | 472 | 1,226 | 0.31 (76% caught, 66% false) | 0.32 (62% caught, 60% false) | 0.26 (55% caught, 66% false) |
| Start of block | 3 km + upstream | 485 | 2,001 | 0.37 (81% caught, 60% false) | 0.37 (72% caught, 57% false) | 0.32 (61% caught, 59% false) |
| 1 day before | 3 km | 472 | 1,032 | 0.21 (58% caught, 75% false) | 0.29 (57% caught, 63% false) | 0.24 (51% caught, 69% false) |
| 1 day before | 3 km + upstream | 485 | 1,658 | 0.26 (65% caught, 70% false) | 0.33 (65% caught, 60% false) | 0.29 (57% caught, 62% false) |
| 2 days before | 3 km | 472 | 791 | 0.18 (52% caught, 79% false) | 0.24 (46% caught, 66% false) | 0.22 (46% caught, 70% false) |
| 2 days before | 3 km + upstream | 485 | 1,299 | 0.23 (61% caught, 73% false) | 0.31 (57% caught, 60% false) | 0.28 (51% caught, 61% false) |

CSI (higher is better), with the share of spill blocks caught and the share of alerts that were false. Adding upstream overflows changes what counts as a spill at a site (more site-blocks have one), so compare methods within a row rather than the two rows with each other. Sites with no overflow scored (Wales, Northern Ireland, or none nearby) are left out.

### Split by nation, kind of overflow and company (calls made 1 day ahead)

The same held-out test as above, split up. *Kind of water* is a rough guess from the name the company gives the receiving water ("North Sea", "River Tyne Estuary", "Bridgewater Canal"; South West Water and Wessex Water also tag names (C) coastal, (E) estuarine, (S) stream). Anything else named is counted as a river. Sea and estuary overflows matter most for swimmers and surfers on the coast. "Better" means a CSI difference of at least 0.03; groups with fewer than 30 spill blocks are not judged.

| Nation | Overflow-blocks tested | Blocks with a spill | Spilling now: CSI | Rain model: CSI | Which is better |
|---|---:|---:|---:|---:|---|
| England | 215,985 | 4,420 | 0.12 | 0.21 (39% caught, 68% false) | rain model better |
| Scotland | 20,964 | 2,273 | 0.31 | 0.36 (83% caught, 61% false) | rain model better |

| Kind of water | Overflow-blocks tested | Blocks with a spill | Spilling now: CSI | Rain model: CSI | Which is better |
|---|---:|---:|---:|---:|---|
| sea | 8,821 | 173 | 0.14 | 0.25 (57% caught, 69% false) | rain model better |
| estuary | 18,067 | 567 | 0.22 | 0.32 (72% caught, 63% false) | rain model better |
| river | 205,022 | 5,762 | 0.16 | 0.26 (52% caught, 65% false) | rain model better |
| lake or canal | 4,991 | 189 | 0.26 | 0.34 (66% caught, 59% false) | rain model better |
| unknown | 48 | 2 | 0.00 | 0.00 (0% caught, – false) | too few spills to judge |

| Water company | Overflow-blocks tested | Blocks with a spill | Spilling now: CSI | Rain model: CSI | Which is better |
|---|---:|---:|---:|---:|---|
| Anglian Water | 20,853 | 123 | 0.10 | 0.28 (39% caught, 49% false) | rain model better |
| Northumbrian Water | 23,606 | 131 | 0.04 | 0.09 (12% caught, 78% false) | rain model better |
| Scottish Water | 20,964 | 2,273 | 0.31 | 0.36 (83% caught, 61% false) | rain model better |
| Severn Trent Water | 38,297 | 637 | 0.08 | 0.09 (11% caught, 60% false) | about level |
| South West Water | 19,523 | 712 | 0.26 | 0.28 (76% caught, 70% false) | about level |
| Southern Water | 15,664 | 262 | 0.05 | 0.16 (29% caught, 75% false) | rain model better |
| Thames Water | 9,108 | 30 | 0.11 | 0.13 (63% caught, 86% false) | about level |
| United Utilities | 33,669 | 1,187 | 0.11 | 0.23 (50% caught, 71% false) | rain model better |
| Wessex Water | 21,889 | 254 | 0.18 | 0.24 (54% caught, 69% false) | rain model better |
| Yorkshire Water | 33,376 | 1,084 | 0.10 | 0.18 (21% caught, 46% false) | rain model better |

_With so few test days, one wet day at one company can swing these numbers. Treat them as a first sketch of where forecasts might help most._

## Next steps

1. Keep collecting: the rain history updates daily (GitHub "Rain history" workflow), the overflow log hourly. Re-run this report each session.
2. As days accumulate: watch whether the day-by-day result holds on more wet days, whether each overflow's own rain trigger settles down with more training spills, and whether the split by nation, kind of water and company holds up.
3. Mid-January 2027 (4 weeks of data): the go/no-go summary for Will.
