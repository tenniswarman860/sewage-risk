# Forecast feasibility report

_Generated 20 Dec 2026 19:48 UTC by `analysis/report.py`. Data: Sat 19 Dec 00:58 to Sun 20 Dec 19:41 UTC (43 hours)._

**Status: collecting data.** The question this report will answer (around mid-January 2027, with 4 weeks of data): can rain forecasts predict storm overflow spills early enough to be useful, and better than simply reporting spills that have already started? Until then it shows what the logged history looks like. Numbers this early say nothing about forecasting yet.

## Spill history so far (England)

Spills that were happening at any point while the logger was running. Start and end times are the water companies' own. *Bounded* means the overflow was spilling at one hourly check and had started a new spill by the next, so the first spill's end lies somewhere in between.

| Water company | Spills | Still going | Median length | End known exactly | End bounded | Logging gaps |
|---|---:|---:|---:|---:|---:|---:|
| Anglian Water | 610 | 35 | 15 min | 508 | 66 | 3 (11.6 h) |
| Northumbrian Water | 146 | 1 | 12 min | 137 | 8 | 3 (11.6 h) |
| Severn Trent Water | 190 | 8 | 50 min | 159 | 23 | 3 (11.6 h) |
| South West Water | 1,603 | 147 | 28 min | 1,226 | 230 | 3 (11.6 h) |
| Southern Water | 1,080 | 125 | 46 min | 822 | 133 | 3 (11.6 h) |
| Thames Water | 280 | 35 | 60 min | 212 | 33 | 3 (11.6 h) |
| United Utilities | 458 | 31 | 26 min | 388 | 32 | 3 (11.6 h) |
| Wessex Water | 944 | 54 | 21 min | 712 | 178 | 3 (11.6 h) |
| Yorkshire Water | 475 | 6 | 22 min | 409 | 59 | 3 (11.6 h) |
| **All England** | **5,786** | **442** | | **4,573** | **762** | |

- 10 England spills have lasted a week or more: often a stuck sensor rather than a real spill. They're flagged and will be left out of model training.
- Logging gaps: the GitHub schedule started late on 19 Dec, so there are a few multi-hour gaps on the first day. A spill is only missed if two whole spills happen inside one gap.
- **Scotland is excluded for now.** Scottish Water's published data stopped updating on 18 Dec 2026 (last published 22:25 UTC) and has been frozen since. From 20 Dec the logger records frozen Scottish data as *unknown* rather than trusting it.

## Will's Sussex spots

Spills during logging at overflows within 3 km of each spot, with the rain logged for that spot (last 48 h, from Open-Meteo) at the hourly check just before each spill began.

| Spot | Overflows nearby with a logged spill | Spills during logging | Rain last 48 h (range logged) |
|---|---:|---:|---|
| Hayling Island (Beachlands) | 2 | 0 | 11–31 mm |
| West Wittering | 0 | 0 | 10–30 mm |
| East Wittering | 0 | 0 | 10–30 mm |
| Bracklesham Bay | 0 | 0 | 10–30 mm |
| Selsey (East Beach) | 4 | 1 | 7–31 mm |
| Pagham | 4 | 18 | 7–30 mm |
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
| Selsey (East Beach) | SWS00632 | English Channel | Sat 19 Dec 23:29 | Sun 20 Dec 02:14 | 2.8 h | 27.0 mm |

</details>

Early observation: an overflow that logs very short spills (a few minutes) at regular intervals is likely a pumping cycle or sensor behaviour rather than rain-driven spilling. The model step will check for these patterns and treat them separately.

## Next steps

1. Fetch past hourly rainfall at each overflow (Open-Meteo archive). Build sessions can't reach Open-Meteo directly, so this runs as a GitHub workflow that saves compact rain files to the repo.
2. Fit a simple per-overflow rain model (rain in the last 6/12/24/48 hours → spill or not), test it on held-out days, and compare it with "spilling now / spilled recently" alerts.
3. Charts, then the go/no-go summary in mid-January.
