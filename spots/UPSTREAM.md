# Which overflows can affect each spot

Written by `spots/rivers.py` (River mapping workflow). Data: OS Open Rivers (contains OS data © Crown copyright and database right) and the overflow locations in `data/state.csv`.

How: an overflow counts for a spot if it discharges into a watercourse (within 250 m, or 600 m when the names match) that flows to the spot within 20 km along the channel: coastal spots take in every river reaching the sea within 3 km, inland spots the watercourses within 300 m. Tidal channels are part of the network, so overflows inside a harbour or estuary count for beaches at its mouth. The plain 3 km circle is kept as well (`how=near`), for outfalls straight to sea or into lakes.

12272 of 16249 overflows sit on a mapped watercourse. Northern Ireland isn't covered (OS Open Rivers is Great Britain only).

| Nation | Spots | With upstream overflows | ...of which beyond 3 km | Overflows linked (total) |
|---|---:|---:|---:|---:|
| England | 433 | 270 | 186 | 4687 |
| Scotland | 91 | 59 | 32 | 616 |
| Wales | 112 | 0 | 0 | 0 |

## Will's Sussex spots

| Spot | Upstream (river) | ...beyond 3 km | Near only | Main rivers |
|---|---:|---:|---:|---|
| Hayling Island (Beachlands) | 0 | 0 | 2 | – |
| West Wittering | 8 | 8 | 0 | Churchfield Channel Stream (2), Ham Brook (2), River Lavant (2), Nore Rithe (1) |
| East Wittering | 0 | 0 | 0 | – |
| Bracklesham Bay | 0 | 0 | 0 | – |
| Selsey (East Beach) | 0 | 0 | 4 | – |
| Pagham | 4 | 4 | 4 | Pagham Rife (2), Broad Rife (1), Bremere Rife (1) |
| Bognor Regis | 5 | 2 | 3 | Aldingbourne Rife (3), Lidsey Rife (1), Barnham Rife (1) |
| Littlehampton | 7 | 3 | 1 | River Arun (5), Ryebank Rife (2) |

## Spots with the most upstream overflows beyond 3 km

| Spot | Nation | Beyond 3 km | Upstream total |
|---|---|---:|---:|
| Tynemouth King Edwards Bay | England | 131 | 141 |
| Tynemouth Long Sands South | England | 130 | 138 |
| Tynemouth Long Sands North | England | 127 | 134 |
| Tynemouth Cullercoats | England | 126 | 131 |
| South Shields | England | 117 | 139 |
| Plymouth Firestone Bay | England | 76 | 85 |
| Seaton Carew North Gare | England | 65 | 67 |
| Seaton Carew Centre | England | 57 | 60 |
| Plymouth Hoe West | England | 55 | 82 |
| Teignmouth Holcombe | England | 48 | 63 |
| Teignmouth Town | England | 48 | 64 |
| Blyth South Beach | England | 47 | 54 |
| Ness Cove | England | 47 | 63 |
| Shaldon | England | 46 | 63 |
| Colwick Country Park (West Lake) | England | 45 | 56 |
