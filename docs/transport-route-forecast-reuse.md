# Reusing transport route forecasts

The transport scheduler quotes current-weather and seasonal journeys while it discovers demand and enumerates candidates. These are synchronous read-only stages. Each stage ends before the scheduler commits an order. Current funds, stock, outstanding demand, officer eligibility and occupied convoy slots are still read by the planner and order services. An escort ration total uses the current carried strength and ration denominator. Equal travel time alone cannot authorize a shipment.

Within a strategic AI phase, physical forecasts can be shared when the ordered route parts, direction, stopping region, river crossings, date, regional snow/cold, river ice and climate options match. Partial progress, stopping point, expected departure offset and conservative forecasts have distinct entries. For the same route object, the physical signature is prepared once per candidate enumeration. Resource changes can reuse physical weather data on the next pass. A changed weather snapshot replaces the entries. The cache has no save fields and never draws RNG. A caller receives its own seasonal forecast dictionary.

## Baseline measurements

Five turns per checkpoint on main at `2195b3d9`. Directional columns are duplicate / total seasonal requests from identifiable paired callers. The last columns include all callers, including unclassified ones.

| Starting turn | Outbound | Return | Seasonal calls before → full calculations after | Current-weather calls before → full calculations after |
|---:|---:|---:|---:|---:|
| 1 | no tagged calls | no tagged calls | 1,606 → 415 | 3,973 → 3,420 |
| 181 | 2,156 / 2,809 | 2,156 / 2,809 | 6,933 → 1,742 | 11,605 → 6,361 |
| 721 | 9,121 / 11,928 | 9,061 / 11,774 | 25,474 → 5,923 | 49,626 → 15,318 |

## Replay protocol

Use the published [227-02, seed 850501 checkpoints](https://github.com/kai987/Three-Kingdoms2-King-mainland/tree/de4a8a9242291d878a3074c415ec4a98c6388220/validation/v3085/raw/long/227-02-850501) at offsets 000, 180 and 720. After decompressing the three files, run the same probe from each checkout with the corresponding engine on its import path.

```sh
PYTHONPATH=source MARCH_CORE_BACKEND=rust PYTHONHASHSEED=0 python3 -B /absolute/path/to/compare_route_quotes.py 000.json 180.json 720.json
```

Each checkpoint advances five ten-day spectator turns. Compare the ordered AI report and command-book trace plus strategic orders, final RNG, full save and view digests, and the digest of the distinct physical predictions after every turn. Duplicate counts measure repeated requests within each turn. A known outbound or return call is classified from its paired caller. Other requests are reported separately. A duplicate can have been first requested by another caller. The counts include cache hits in the old low-level arithmetic and do not represent previously independent weather simulations.

Use `tools/browser-tests/profile-observer.mjs --decisions` on static builds of the base and candidate, with five turns and the same three inputs. Use the separate uninstrumented `control_ms` for end-to-end comparisons. Repeated control runs verify the same turn-end saves and rendered-view data.
