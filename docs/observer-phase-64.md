# Stage 6.4 · Physical travel and route validation

**Retain Stage 6.3.** The Stage 6.4 candidate reduced the median full browser command for July turn 736 from 1,118.55 to 1,094.40 ms (24.15 ms, 2.16%). It won four of six matched comparisons. The [predeclared minimum](benchmarks/observer-phase-64/protocol.md) was five. This was the only failed retention check. No confirmation run was permitted. [The experimental implementation and tests](https://github.com/kai987/Three-Kingdoms2-King-mainland/commit/0059ba029b7fb2c36193e67f25b8ca10e4d68ff8) remain available in Git history. The branch ends with the retained runtime and the evidence.

The candidate cleared the 1,100 ms milestone in the initial comparison, with 94.40 ms still to go to reach one second. Its 989.55 ms pooled median covers turns 736–740. Within those sequences the median of turn 736 itself was 1,133.15 ms. The median five-turn total improved by 166.85 ms. All four restored checkpoints improved at the median. The opening sequence rose 2.75 ms (+0.45%) and the worst July restore rose 3.30 ms. Peak command process memory fell 1.46% in a single 100-command run per build. Pyodide high-water capacity was unchanged.

## July decision

All six July restore pairs qualified on their first attempt. The candidate lost once in each execution order. Each row compares four restores per build. A negative difference favors L.

| Pair | Order | K median (ms) | L median (ms) | L minus K (ms) |
| --- | --- | ---: | ---: | ---: |
| 1 | KL | 1,145.45 | 1,096.55 | -48.90 |
| 2 | LK | 1,065.75 | 1,091.65 | +25.90 |
| 3 | LK | 1,106.25 | 1,084.25 | -22.00 |
| 4 | KL | 1,105.85 | 1,115.15 | +9.30 |
| 5 | KL | 1,086.05 | 1,060.40 | -25.65 |
| 6 | LK | 1,152.80 | 1,112.00 | -40.80 |

The comparison used Chromium 156.0.8078.4 on the same ten-core M1 Pro. Complete commands include production worker execution, conversion, transfer and UI completion. Boot, input restore and postchecks were excluded. Of 54 attempted pairs, 48 qualified under the frozen host limits. The other six pairs (56 commands) are retained with telemetry. The first-attempt columns include those initial attempts that were later replaced. All timings apply to these checkpoints and this host.

The separate worker profile points to a remaining cost. July transport scheduling took 478.80 ms in L, including 349.90 ms enumerating fresh offers. Enumeration moved by only 1.90 ms in the profile. The larger differences were in military provisioning and validation. Diagnostic phases overlap and include profiling overhead. Their differences cannot be added to predict the full command time.

## Scope and comparison

[Protocol](benchmarks/observer-phase-64/protocol.md) · [Revisions](benchmarks/observer-phase-64/revisions.json) · [Replay instructions](benchmarks/observer-phase-64/REPRODUCE.md)

The control K is the Stage 6.3 simulation at [17e6ac68](https://github.com/kai987/Three-Kingdoms2-King-mainland/commit/17e6ac68eef43d5041efeaf2c9e7407a8d1a6b2e). Its source and crates match [released main](https://github.com/kai987/Three-Kingdoms2-King-mainland/commit/d403c8bded6f49ea9d5536b6026d607a8ad9fe2a). Both builds use the development branch's web configuration. [Candidate L](https://github.com/kai987/Three-Kingdoms2-King-mainland/commit/0059ba029b7fb2c36193e67f25b8ca10e4d68ff8) changes five Python modules. The worker, WASM, UI, catalog and save format are unchanged.

* A pricing window can share an entire directed link between longer routes. It keeps the absolute first meal and published weather date, then translates the result back to the original route position. Each column still checks its next legal stop, funds and remaining stock. Partial legs and through journeys keep their original bounds.
* A day fully spent on one part uses the exact daily rate. Days split across terrain or ending early still charge movement and terminal rest separately. Each new day reads the published conditions after the weather update.
* Forecasts now express each duration over a common integer denominator. This is the least common multiple of the moving speeds times the number of ticks per day. Division stays at the original rounding boundaries. A run of equal cargo rates still incurs one debit per day, with the original remainder carried forward. A frozen reach still stops the forecast.
* Convoy validation builds the route index once if there are journeys. Each saved leg still has its own direction, date, availability and arithmetic checked. Only routes containing a bypass field need an active-city lookup. The validator reads each recorded cargo balance without copying or mutating it.

The scoped weather reads and validation index revisit selected changes from [7784b802](https://github.com/kai987/Three-Kingdoms2-King-mainland/commit/7784b802). Timings measure all changes together. No individual change is assigned a share of the observed speedup.

## What the replays established

July turn 736 still evaluated 1,910 offers. Validation checked all 55 journeys, reading 597 route entries once instead of scanning 32,835 entries over 55 indexes. Profiler counts of generator invocations include the final iterator exhaustion on each pass. The table uses yielded entries. The number of distinct segment calculations fell from 762 to 617 across 878 requests. Daily movement still ran 497 times.

Across 20 commands, the ordered digests of 6,512 daily movements, 10,291 segment decisions, 3,510 departure checks, 779 journeys and 491 cargo chains matched. The chains include 15,220 ledger entries. The two builds made 7,601 and 6,169 segment calculations respectively. These are counts from separate native runs.

[Control movements](benchmarks/observer-phase-64/raw/travel-K.json) · [Candidate movements](benchmarks/observer-phase-64/raw/travel-L.json) · [Control links](benchmarks/observer-phase-64/raw/links-K.json) · [Candidate links](benchmarks/observer-phase-64/raw/links-L.json)

A second comparison checked all legal directions with active endpoints at each input. The four dated graphs supplied 2,438 land, 430 river and 104 sea directions, counting repeated links on different dates. All 8,916 position checks and 26,748 meal quotes matched. No link in that legal sample was blocked. Separate tests cover blocked reaches, fractional days, changing ownership and same-tick weather. Five hundred seeded mixed-speed examples also checked forecast time, food and per-day cargo against exact fractions before and after adding a frozen reach.

[Browser and native parity](benchmarks/observer-phase-64/parity.json) · [Independent plan checks](benchmarks/observer-phase-64/shadow.json) · [Long replays](benchmarks/observer-phase-64/campaigns.json) · [Memory](benchmarks/observer-phase-64/memory.json) · [Local tests](benchmarks/observer-phase-64/local-L.txt)

## Complete browser turns

488 timed commands across 108 completed browser sessions, including attempts excluded by the load limits. Times are in milliseconds. A restore starts each command from the same save. A window runs five consecutive commands from that checkpoint.

### Screen

48 of 48 pairs qualified, covering 432 commands. The first-attempt columns include complete first attempts even when host load disqualified the pair.

| Turn | n per build | K median | L median | Change | First K | First L |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Restore 1 | 24 | 705.50 | 700.10 | -0.77% | 705.50 | 710.15 |
| Restore 181 | 24 | 765.40 | 738.10 | -3.57% | 765.40 | 738.10 |
| Restore 721 | 24 | 1,103.35 | 1,058.60 | -4.06% | 1,085.00 | 1,058.60 |
| Restore 736 | 24 | 1,118.55 | 1,094.40 | -2.16% | 1,118.55 | 1,094.40 |
| Window 1 | 30 | 607.15 | 609.90 | +0.45% | 607.15 | 609.90 |
| Window 181 | 30 | 827.05 | 781.15 | -5.55% | 832.00 | 777.85 |
| Window 721 | 30 | 1,207.00 | 1,096.90 | -9.12% | 1,207.00 | 1,096.90 |
| Window 736 | 30 | 1,038.85 | 989.55 | -4.75% | 1,038.10 | 989.55 |

| July 736 | Median | Mean | P95 | Maximum | Pairs won vs K |
| --- | ---: | ---: | ---: | ---: | ---: |
| K | 1,118.55 | 1,123.12 | 1,220.70 | 1,246.80 | — |
| L | 1,094.40 | 1,095.43 | 1,185.80 | 1,250.10 | 4/6 |

| July sequence | K median | L median | Change |
| --- | ---: | ---: | ---: |
| 736 | 1,175.80 | 1,133.15 | -3.63% |
| 737 | 1,034.65 | 989.45 | -4.37% |
| 738 | 1,005.30 | 980.80 | -2.44% |
| 739 | 1,221.95 | 1,187.60 | -2.81% |
| 740 | 956.50 | 918.25 | -4.00% |
| Five-turn total | 5,378.10 | 5,211.25 | -3.10% |

| Build | Sessions | Min preflight idle % | Min idle % | Median idle % | Median load | Peak load |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| K | 48 | 65.65 | 55.66 | 69.47 | 5.15 | 8.18 |
| L | 48 | 66.32 | 56.66 | 66.38 | 5.14 | 8.85 |

## Separate diagnostics

Native counts come from separate replays. Each convoy index scans the physical route catalog once. Fraction counts measure constructor calls in CPython, including a separate count of calls directly from the travel module. A segment price can serve more than one decision.

| Travel and validation | July K | July L | 20 turns K | 20 turns L |
| --- | ---: | ---: | ---: | ---: |
| `segments` | 878 | 878 | 10291 | 10291 |
| `segment_prices` | 762 | 617 | 7601 | 6169 |
| `movement` | 497 | 497 | 6512 | 6512 |
| `weather_scans` | 1610 | 962 | 28758 | 19992 |
| `travel_fractions` | 1617 | 129 | 99607 | 1443 |
| `fraction_constructors` | 13022 | 3478 | 366692 | 25867 |
| `validations` | 1 | 1 | 20 | 20 |
| `journeys` | 55 | 55 | 779 | 779 |
| `indexes` | 55 | 1 | 779 | 17 |
| `route_entries` | 32835 | 597 | 465063 | 10149 |
| `departures` | 208 | 208 | 3510 | 3510 |
| `calendar_scans` | 210 | 41 | 3554 | 610 |
| `cargo_chains` | 36 | 36 | 491 | 491 |
| `cargo_entries` | 977 | 977 | 15220 | 15220 |
| `cargo_copies` | 1013 | 0 | 15711 | 0 |

| Operation | July K | July L | 20 turns K | 20 turns L |
| --- | ---: | ---: | ---: | ---: |
| `groups` | 83 | 83 | 735 | 735 |
| `source_visits` | 1600 | 1600 | 16802 | 16802 |
| `pairs` | 4621 | 4621 | 49158 | 49158 |
| `donor_passes` | 40 | 40 | 403 | 403 |
| `donor_checks` | 1075 | 1075 | 11708 | 11708 |
| `crew_selection` | 2077 | 2077 | 23557 | 23557 |
| `after` | 384 | 384 | 3486 | 3486 |
| `trip` | 1442 | 1442 | 10388 | 10388 |
| `meal` | 230 | 230 | 7416 | 7416 |
| `ordinary` | 272 | 272 | 1578 | 1578 |
| `ordinary_constructed` | 261 | 261 | 1230 | 1230 |
| `ordinary_empty` | 145 | 145 | 547 | 547 |
| `market_candidate` | 412 | 412 | 1983 | 1983 |
| `granary_candidate` | 309 | 309 | 1866 | 1866 |
| `lane_records` | 4611 | 4611 | 49054 | 49054 |
| `rejections` | 13609 | 13609 | 145364 | 145364 |

Counts from separate supply replays. The two rows prefixed with `turn_` include all callers. Other rows count work inside fresh offer groups. No counters ran in the latency sessions.

| Work | July K | July L | 20 turns K | 20 turns L |
| --- | ---: | ---: | ---: | ---: |
| `wide_calls` | 25 | 25 | 274 | 274 |
| `small_calls` | 58 | 58 | 461 | 461 |
| `batches` | 83 | 83 | 735 | 735 |
| `projection` | 151 | 151 | 7883 | 7883 |
| `small_projection` | 14 | 14 | 229 | 229 |
| `certificate_prices` | 919 | 919 | 3791 | 3791 |
| `safe_options` | 1296 | 1296 | 11162 | 11162 |
| `physical` | 225 | 225 | 1565 | 1565 |
| `loss_profiles` | 209 | 209 | 1440 | 1440 |
| `meal` | 230 | 230 | 7416 | 7416 |
| `ration_budget` | 0 | 0 | 0 | 0 |
| `turn_receipt_scan` | 27 | 27 | 296 | 296 |
| `turn_conflicts` | 2 | 2 | 4 | 4 |
| `reason_maps` | 4611 | 4611 | 49054 | 49054 |
| `granary_sources` | 1175 | 1175 | 13222 | 13222 |
| `market_sources` | 1172 | 1172 | 13340 | 13340 |
| `offers_local` | 10 | 10 | 101 | 101 |
| `offers_ordinary` | 90 | 90 | 587 | 587 |
| `offers_granary` | 251 | 251 | 1202 | 1202 |
| `offers_regional` | 89 | 89 | 467 | 467 |

The worker profile uses three separate restores. These medians include profiling overhead. Selected phases and nested costs overlap.

| Worker measurement in ms | K | L |
| --- | ---: | ---: |
| AI queue | 24.30 | 23.50 |
| arrivals | 96.80 | 92.00 |
| convoy movement | 13.50 | 13.00 |
| diplomacy | 11.40 | 11.40 |
| domestic orders | 35.90 | 36.10 |
| economic planning | 136.10 | 136.80 |
| faction settlement | 35.20 | 35.50 |
| military provisioning | 67.90 | 49.40 |
| offensive planning | 16.80 | 17.00 |
| other Python | 28.30 | 28.70 |
| other strategic AI | 139.90 | 121.50 |
| reinforcement | 11.60 | 11.10 |
| response encoding | 51.50 | 50.70 |
| transaction snapshot | 24.50 | 24.10 |
| transport scheduling | 485.30 | 478.80 |
| validation | 100.40 | 91.00 |
| view construction | 103.80 | 105.80 |
| view packing | 3.70 | 3.80 |
| enumeration_ms | 351.80 | 349.90 |
| abi_total_ms | 39.80 | 40.20 |
| copy_ms | 7.00 | 6.60 |

One 100-command memory run per build with three reloads and a scenario switch and return. Values in MiB.

| Build | Peak command RSS | Pyodide high water | End capacity | Checks |
| --- | ---: | ---: | ---: | ---: |
| K | 2,215.66 | 281.12 | 281.12 | Pass |
| L | 2,183.30 | 281.12 | 281.12 | Pass |

## Verification

The shadow calculation independently rebuilt all 1,345 plans covering 45,272 city rows and 1,374 commitments. Both builds matched the archived 20 browser commands, including all 2,100 ordered AI entries, RNG states and draws, saves, views, 669 supply pages, 6,946 offers and rejection order. The 735 groups of fresh offers still contained 2,357 offers. Desktop and touch recovery, a scenario switch and return, three compact reloads and a 100-command final checksum matched. The 720-turn and 180-turn streams matched the archived controls with all 27 reloads.

The candidate passed the focused 158-test run. Of the 513 cases on each backend, Python passed 508 with five skips and Rust passed all 513. Rust formatting, 18 crate tests, 47 evidence tests, a reproducible WASM build and 24,689 Python reference cases passed. The retained build matched Stage 6.3 across 5,137 files except for the two build identity records. Its packaged Python and WASM hashes were unchanged.

## Development branch CI

Both technical revisions went through full verification on the development branch. The evidence-only commit adds the report, raw observations and checksums. This study has no PR or production deployment.

| Build | Revision | Workflow | Passed | Skipped |
| --- | --- | --- | ---: | ---: |
| Travel candidate | [0059ba02](https://github.com/kai987/Three-Kingdoms2-King-mainland/commit/0059ba029b7fb2c36193e67f25b8ca10e4d68ff8) | [Run 49542054337](https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/49542054337) | 34 | 3 |
| Retained runtime | [ab15dca0](https://github.com/kai987/Three-Kingdoms2-King-mainland/commit/ab15dca08c879f48fb010f0c12842bc9d338e17f) | [Run 49548170819](https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/49548170819) | 34 | 3 |

[Reproduction](benchmarks/observer-phase-64/REPRODUCE.md) · [Inputs and commits](benchmarks/observer-phase-64/revisions.json) · [Build hashes](benchmarks/observer-phase-64/exports.json) · [Retained export](benchmarks/observer-phase-64/retained.json) · [Results and gates](benchmarks/observer-phase-64/results.json) · [All sessions](benchmarks/observer-phase-64/raw/sessions.jsonl) · [SHA-256 manifest](benchmarks/observer-phase-64/SHA256SUMS)
