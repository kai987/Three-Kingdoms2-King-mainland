# Stage 6.7 · Transport scheduling and repeated source decisions

**Keep the accepted engine.** The candidate reduced source classifications by 65.9% in July. Its full-browser restore median fell from 1,050.50 to 1,037.45 ms. That is a 1.2423% gain, just under the [predeclared 1.25% minimum](benchmarks/observer-scheduling-67/protocol.md). The candidate is available at [bf2ff703](https://github.com/kai987/Three-Kingdoms2-King-mainland/commit/bf2ff7031c673b84f817e1e5cd8518c961421b0f), including its regression tests.

## Decision and scope

K is the accepted Stage 6.3 runtime from [development b13f94e5](https://github.com/kai987/Three-Kingdoms2-King-mainland/commit/b13f94e5e242304d622ff11285edb710b374a9b3). Its simulation sources, Rust crates, WASM and worker match [main d403c8bd](https://github.com/kai987/Three-Kingdoms2-King-mainland/commit/d403c8bded6f49ea9d5536b6026d607a8ad9fe2a). Both builds use the same development web configuration. The web build script, cloud-save UI and public cloud-save configuration differ from main.

P cuts repeated donor eligibility calculations after successful city orders. To qualify, its restored July median needed to be at most 1,037.36875 ms. The 0.08125 ms difference is smaller than the variation between runs. It determines the protocol outcome and provides little evidence about the size of a real performance difference. This was the only failed screen criterion. The rule stopped the experiment before the additional eight-pair confirmation. Both builds reached the 1,100 ms milestone and missed the 1,000 ms July goal. Both met the other three checkpoint targets.

- P won five of six July restore pairs, reduced the mean by 30.30 ms and reduced P95 by 25.60 ms. Eight of its 24 samples came in below one second, compared with two on K.
- In fresh browsers, P won ten of twelve July pairs. Pooled medians were essentially tied at 1,097.00 ms on K and 1,097.10 ms on P. Pair counts and pooled medians summarize different aspects of the same samples.
- In five-turn windows starting at 736, the median total fell by 127.70 ms. The individual July 736 median was 1,068.05 ms on P. The pooled median of 954.60 ms includes four other turns.
- Over 30 consecutive turns from 736, P won both pairs. The pooled median fell 2.08%, the mean fell from 1,127.30 to 1,116.41 ms and P95 fell by 95.30 ms. The opening 30-turn median rose by 17.00 ms. The sequence from 721 rose by 5.85 ms. These increases were within the stability limits. Two sessions per checkpoint provide limited evidence about variability across longer games.

## Why source work changed

Across ordinary dispatches, strategic granaries and regional purchases, the recovery planner repeatedly classified the same donor when any one order changed resources. P keeps only the source calculations for unaffected cities within that scheduler phase. A local purchase or ordinary, regional or granary dispatch invalidates both endpoints. Changes in city budgets, forecasts and granary holds invalidate their affected cities. A partial purchase, failed order, personnel move or military relief order clears the cached source decisions. Replanning without a known city transaction also discards them. A new route book, weather snapshot or change in faction duties resets reuse.

Each channel still applies its own constraints, including reserve release and market stock protection. The planner checks current dispatch availability at affected sources and still checks books, conflicts, destination room and delivery deadlines. The final operation revalidates resources before any debit. Detailed channel observers retain their original evaluation path. A sparse invalidation removes affected directed pairs from a large lane table without rebuilding the entire table.

| Work inside fresh groups | July K | July P | 20 turns K | 20 turns P |
| --- | ---: | ---: | ---: | ---: |
| Ordinary source classifications | 1,075 | 323 | 11,708 | 4,639 |
| Granary source classifications | 1,175 | 423 | 13,222 | 6,235 |
| Regional source classifications | 1,172 | 422 | 13,340 | 6,318 |
| **All source classifications** | **3,422** | **1,168** | **38,270** | **17,192** |
| Crew selections | 2,077 | 723 | 23,557 | 10,980 |
| Eligibility helper calls | 476 | 154 | 4,829 | 1,885 |

Crew and eligibility calls are nested. The instrumented worker measured 320.90 to 287.50 ms for fresh supply evaluation and 438.60 to 406.80 ms for transport scheduling. Both builds invalidated 1,635 existing lanes across the same 27 refreshes. Profiling adds work and these spans overlap. Only the uninstrumented browser commands determine retention. Forecasting, directed searches, full supply pricing and settlement remain substantial costs.

## Evidence of equivalence

The [parity audit](benchmarks/observer-scheduling-67/parity.json) checked every ordered AI entry, RNG state and draw count, save checksum and browser-view digest for 20 turns. The 2,100 entries, 669 ranked pages, 6,946 offers and ordered rejections matched the prior baseline. July still evaluated 1,910 offers. No candidate coverage was cut.

The [independent planner probe](benchmarks/observer-scheduling-67/reprice67.py) rebuilt each of 735 fresh groups from the current state and plan, with no cached donor rows or earlier route visits. It checked 49,158 source–target combinations, 2,357 fresh offers and 145,364 rejection occurrences. Both [K](benchmarks/observer-scheduling-67/raw/reprice-K.json) and [P](benchmarks/observer-scheduling-67/raw/reprice-P.json) gave identical results. The run covered 96 local purchases, 95 granary dispatches, four regional purchases and three army orders. An ordinary dispatch is covered separately in the targeted test.

A complete rebuild can visit failure keys in a different order from a planner that starts with cached lanes. The dispatch test checks a fresh rebuild for results and uses the original page history for the exact ordering comparison. Five counters in the scalar check fell because fewer source helpers ran. The [additional check](benchmarks/observer-scheduling-67/recheck67.py) disables only cross-order source reuse. Both reruns reproduced the entire historical scalar ledger. No gameplay or timing criteria were changed.

The [720-turn and 180-turn campaigns](benchmarks/observer-scheduling-67/campaigns.json) matched byte for byte through 27 reloads. Desktop and touch recovery matched. The [100-turn memory checks](benchmarks/observer-scheduling-67/memory.json) produced the same final checksum after three compact reloads and a scenario switch and return. Peak sampled process memory rose 0.21% in this single run and peak Pyodide heap capacity was unchanged. [Local checks](benchmarks/observer-scheduling-67/local-P.txt) included 511 tests on each backend with five skips on Python and none on Rust, 47 evidence tests, Rust formatting and crate tests, the reproducible WASM build and 24,689 parity vectors.

## Timing conditions

Chromium 156.0.8078.4 ran serially on a ten-core M1 Pro with matching private checkpoint hashes. The timer covers command execution, worker transfers and UI completion. Startup, checkpoint loading, postchecks and separate instrumented runs are excluded. All 104 planned pairs qualified. Host telemetry alone disqualified three additional attempts, covering 14 commands. Their data remain in the archive. Restore sessions check each resulting save. Five-turn sessions also compare each view. A fresh or uninterrupted session verifies each logical turn and the final save, RNG and view. AI order comparisons are made separately in the 20-turn parity suite.

July results by restore position follow. Each median covers six sessions. The pooled July median and the paired block wins above are the prespecified measures.

| Restore within session | K (ms) | P (ms) | Wins for P |
| --- | ---: | ---: | ---: |
| 1 | 1,105.20 | 1,063.85 | 6/6 |
| 2 | 1,005.00 | 956.25 | 6/6 |
| 3 | 1,071.00 | 1,048.30 | 5/6 |
| 4 | 1,037.35 | 974.45 | 6/6 |

## Complete browser turns

1,022 timed commands across 214 completed browser sessions, including attempts excluded by the load limits. Times are in milliseconds. A restore starts each command from the same save. A window runs five consecutive commands with checks between turns. Cold uses one command per fresh browser. Continuous runs 30 turns with a single final check.

### Screen

104 of 104 pairs qualified, covering 1008 commands. The first-attempt columns include complete first attempts even when host load disqualified the pair.

| Turn | n per build | K median | P median | Change | First K | First P |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Cold 1 | 12 | 764.35 | 756.50 | -1.03% | 764.35 | 756.50 |
| Cold 181 | 12 | 770.90 | 763.15 | -1.01% | 772.10 | 761.05 |
| Cold 721 | 12 | 1,163.40 | 1,145.20 | -1.56% | 1,163.40 | 1,145.20 |
| Cold 736 | 12 | 1,097.00 | 1,097.10 | +0.01% | 1,097.00 | 1,097.10 |
| Continuous 1 | 60 | 447.35 | 464.35 | +3.80% | 447.35 | 464.35 |
| Continuous 181 | 60 | 695.75 | 692.75 | -0.43% | 695.75 | 692.75 |
| Continuous 721 | 60 | 1,094.65 | 1,100.50 | +0.53% | 1,094.65 | 1,100.50 |
| Continuous 736 | 60 | 1,130.15 | 1,106.65 | -2.08% | 1,130.15 | 1,106.65 |
| Restore 1 | 24 | 667.40 | 659.05 | -1.25% | 667.40 | 659.05 |
| Restore 181 | 24 | 714.15 | 707.35 | -0.95% | 714.15 | 707.35 |
| Restore 721 | 24 | 1,014.55 | 999.80 | -1.45% | 1,014.55 | 999.80 |
| Restore 736 | 24 | 1,050.50 | 1,037.45 | -1.24% | 1,050.50 | 1,037.45 |
| Window 1 | 30 | 567.25 | 578.40 | +1.97% | 567.25 | 578.40 |
| Window 181 | 30 | 753.50 | 761.55 | +1.07% | 753.50 | 761.55 |
| Window 721 | 30 | 1,103.40 | 1,093.40 | -0.91% | 1,103.40 | 1,093.40 |
| Window 736 | 30 | 988.55 | 954.60 | -3.43% | 988.55 | 954.60 |

| July 736 | Median | Mean | P95 | Maximum | Pairs won vs K |
| --- | ---: | ---: | ---: | ---: | ---: |
| K | 1,050.50 | 1,054.18 | 1,134.00 | 1,158.00 | — |
| P | 1,037.45 | 1,023.87 | 1,108.40 | 1,132.30 | 5/6 |

| July sequence | K median | P median | Change |
| --- | ---: | ---: | ---: |
| 736 | 1,105.20 | 1,068.05 | -3.36% |
| 737 | 973.80 | 942.55 | -3.21% |
| 738 | 966.95 | 912.55 | -5.63% |
| 739 | 1,136.75 | 1,133.55 | -0.28% |
| 740 | 893.25 | 889.45 | -0.43% |
| Five-turn total | 5,064.90 | 4,937.20 | -2.52% |

| Build | Sessions | Min preflight idle % | Min idle % | Median idle % | Median load | Peak load |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| K | 104 | 80.72 | 67.12 | 75.27 | 4.11 | 8.34 |
| P | 104 | 80.30 | 68.64 | 75.36 | 4.23 | 8.72 |

## Uninterrupted spectating

Two sessions per build and starting point. Each advances 30 turns with one load and one final digest. These distributions cover different game dates, including July 736 when starting at 721.

| First turn | K median | P median | K P95 | P P95 | K max | P max |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 447.35 | 464.35 | 647.20 | 647.30 | 777.40 | 789.00 |
| 181 | 695.75 | 692.75 | 801.10 | 833.60 | 869.20 | 869.70 |
| 721 | 1,094.65 | 1,100.50 | 1,237.30 | 1,269.50 | 1,343.90 | 1,322.50 |
| 736 | 1,130.15 | 1,106.65 | 1,448.20 | 1,352.90 | 1,537.30 | 1,477.20 |

## Startup and collection traces

July command GC time in milliseconds, averaged at each position over two instrumented sessions. Restore requests a save between commands. Nosave only exports after the last restored command. Continuous loads once and advances through 740. The last column includes collection time during load and save.

| Build | Mode | 1 | 2 | 3 | 4 | 5 | Session GC |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| K | restore | 0.35 | 0.15 | 51.30 | 91.90 | — | 285.55 |
| K | nosave | 0.30 | 0.15 | 100.05 | 0.10 | — | 247.75 |
| K | continuous | 0.10 | 83.00 | 0.05 | 67.00 | 44.10 | 231.05 |
| P | restore | 0.20 | 0.25 | 59.30 | 41.65 | — | 289.35 |
| P | nosave | 0.30 | 0.40 | 105.20 | 0.55 | — | 228.10 |
| P | continuous | 0.10 | 89.00 | 0.30 | 77.20 | 49.60 | 253.45 |

K and P alternated order in these separate instrumented sessions. Nested spans overlap. Worker time includes execution, allocation, garbage collection and conversion. Outside covers the rest of the complete browser command. Startup measures the start click through the first usable view.

| Arm | Mode | Start | Load | Save | Worker | Encode | Convert | Outside |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| K | restore | 3,338.93 | 594.45 | 163.46 | 999.15 | 51.20 | 0.60 | 88.25 |
| K | nosave | 3,339.83 | 599.16 | 183.75 | 986.70 | 53.30 | 0.65 | 84.35 |
| K | continuous | 3,343.03 | 795.80 | 147.80 | 927.15 | 50.05 | 0.60 | 88.60 |
| P | restore | 3,330.96 | 585.77 | 170.53 | 951.45 | 52.10 | 0.70 | 95.95 |
| P | nosave | 3,329.02 | 591.90 | 152.40 | 953.95 | 52.05 | 0.70 | 85.40 |
| P | continuous | 3,342.39 | 787.25 | 146.20 | 903.20 | 50.50 | 0.65 | 87.35 |

Heap values in MiB. Allocator samples bracket requests and exclude any intervening peak. JS totals cover MajorGC and MinorGC events on their marked threads in the 26 command intervals per build.

| Arm | Start capacity | Max growth | Start in use | Max sampled | End in use | Worker JS GC ms | Page JS GC ms |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| K | 195.19 | 0.00 | 49.94 | 95.60 | 81.70 | 0.00 | 107.11 |
| P | 195.19 | 0.00 | 49.95 | 95.93 | 86.79 | 0.00 | 144.15 |

## Separate diagnostics

| Operation | July K | July P | 20 turns K | 20 turns P |
| --- | ---: | ---: | ---: | ---: |
| `groups` | 83 | 83 | 735 | 735 |
| `source_visits` | 1600 | 1600 | 16802 | 16802 |
| `pairs` | 4621 | 4621 | 49158 | 49158 |
| `donor_passes` | 40 | 27 | 403 | 296 |
| `donor_checks` | 1075 | 323 | 11708 | 4639 |
| `crew_selection` | 2077 | 723 | 23557 | 10980 |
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

| Work | July K | July P | 20 turns K | 20 turns P |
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
| `granary_sources` | 1175 | 423 | 13222 | 6235 |
| `market_sources` | 1172 | 422 | 13340 | 6318 |
| `offers_local` | 10 | 10 | 101 | 101 |
| `offers_ordinary` | 90 | 90 | 587 | 587 |
| `offers_granary` | 251 | 251 | 1202 | 1202 |
| `offers_regional` | 89 | 89 | 467 | 467 |

The worker profile uses three separate restores. These medians include profiling overhead. Selected phases and nested costs overlap.

| Worker measurement in ms | K | P |
| --- | ---: | ---: |
| AI queue | 21.50 | 21.30 |
| arrivals | 88.50 | 87.90 |
| convoy movement | 12.30 | 12.30 |
| diplomacy | 10.60 | 11.00 |
| domestic orders | 33.10 | 33.20 |
| economic planning | 120.30 | 122.70 |
| faction settlement | 32.30 | 32.30 |
| military provisioning | 61.40 | 63.30 |
| offensive planning | 15.70 | 15.80 |
| other Python | 26.00 | 26.40 |
| other strategic AI | 129.00 | 128.50 |
| reinforcement | 11.20 | 11.00 |
| response encoding | 47.40 | 47.80 |
| transaction snapshot | 24.30 | 24.70 |
| transport scheduling | 438.60 | 406.80 |
| validation | 95.00 | 97.10 |
| view construction | 93.40 | 94.70 |
| view packing | 3.30 | 3.40 |
| enumeration_ms | 320.90 | 287.50 |
| abi_total_ms | 37.00 | 36.80 |
| copy_ms | 5.50 | 5.90 |

One 100-command memory run per build with three reloads and a scenario switch and return. Values in MiB.

| Build | Peak command RSS | Pyodide high water | End capacity | Checks |
| --- | ---: | ---: | ---: | ---: |
| K | 2,105.62 | 281.12 | 281.12 | Pass |
| P | 2,109.97 | 281.12 | 281.12 | Pass |

## Verification and delivery

Both technical revisions went through full verification on the development branch. The evidence-only commit adds the report, raw observations and checksums. This study has no PR or production deployment.

| Build | Revision | Workflow | Passed | Skipped |
| --- | --- | --- | ---: | ---: |
| Scheduling candidate | [bf2ff703](https://github.com/kai987/Three-Kingdoms2-King-mainland/commit/bf2ff7031c673b84f817e1e5cd8518c961421b0f) | [Run 49638746754](https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/49638746754) | 34 | 3 |
| Retained runtime | [29153e01](https://github.com/kai987/Three-Kingdoms2-King-mainland/commit/29153e01b9e0ef613a58c023708d5d181f92e504) | [Run 49649679433](https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/49649679433) | 34 | 3 |

[Reproduction](benchmarks/observer-scheduling-67/REPRODUCE.md) · [Inputs and commits](benchmarks/observer-scheduling-67/revisions.json) · [Build hashes](benchmarks/observer-scheduling-67/exports.json) · [Retained export](benchmarks/observer-scheduling-67/retained.json) · [Results and gates](benchmarks/observer-scheduling-67/results.json) · [All sessions](benchmarks/observer-scheduling-67/raw/sessions.jsonl) · [SHA-256 manifest](benchmarks/observer-scheduling-67/SHA256SUMS)
