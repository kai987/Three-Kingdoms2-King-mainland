# Stage 6.8 · Replaying supply offers and rejections by destination

**Decision — keep the accepted Stage 6.3 engine.** The July 736 restore median fell from 1,078.40 to 1,075.30 ms. That gain of 0.29% and four wins in six pairs missed the [predeclared minimums](benchmarks/observer-lanes-68/protocol.md) of 1.25% and five wins. The remaining screen criteria passed. The separate eight-pair confirmation required a successful screen and did not run. The candidate is 75.30 ms above the one-second goal.

## What was compared

| Build | Source | Role |
| --- | --- | --- |
| K | [Development baseline df4ba7be](https://github.com/kai987/Three-Kingdoms2-King-mainland/commit/df4ba7be9536405e6779b48e69f9b3f85748e79d) | Accepted engine, primary control |
| P | [Stage 6.7 prototype bf2ff703](https://github.com/kai987/Three-Kingdoms2-King-mainland/commit/bf2ff7031c673b84f817e1e5cd8518c961421b0f) | Rebuilt independently to isolate the destination index |
| Q | [Stage 6.8 candidate 35ae0bbf](https://github.com/kai987/Three-Kingdoms2-King-mainland/commit/35ae0bbfb585d96d2eb4566886272a43b01b0f3f) | Source reuse from P plus ordered reuse by destination |

K matches the simulation source, crates, WASM and browser worker in [main d403c8bd](https://github.com/kai987/Three-Kingdoms2-King-mainland/commit/d403c8bded6f49ea9d5536b6026d607a8ad9fe2a). The web build script and two cloud-save files differ on the development branch. All three builds use the development web configuration and the same private inputs. Q differs from P outside documentation in two transport modules and the coordination tests. The [retained technical revision](https://github.com/kai987/Three-Kingdoms2-King-mainland/commit/0b7ca2bcbb3d07ee33d216e03d3b2dd96c2c2699) restores K. Its 5,137 exported files match K except for commit identity in two manifests.

## What the browser showed

- Restores at turns 1, 181 and 721 met their respective 700, 750 and 1,050 ms targets on Q. Both builds cleared 1,100 ms in July. The primary July comparison needed a median at or below 1,064.92 ms on Q to qualify for confirmation.
- On July's first complete attempts the median was 1,072.30 ms on K and 1,075.30 ms on Q. The direction of this small difference changes after applying host limits. That makes the 3.10 ms qualified gain weak evidence of a repeatable speedup. Only four of the six eligible block medians improved.
- In the separate fresh-browser comparison Q won ten of twelve July pairs. Its median fell 4.10%, while its P95 rose from 1,325.90 to 1,462.10 ms. Median five-turn totals starting at 736 fell 107.30 ms and all six paired totals improved.
- Across the 30-turn sessions starting at 736, the median fell just 1.30 ms and P95 fell 88.90 ms. The slowest sample rose from 1,671.70 to 1,733.50 ms. The sequence starting at 721 improved 4.32% at the median, while the one starting at 181 slowed 1.84%. Each sequence uses two independent sessions per build. They cover changing game states.

### Isolating the new lookup

A new July comparison after the primary study used P and Q, alternating the same restored input. All six pairs qualified on their first attempt. Each build ran 24 complete commands. The times below come from their own measurement window and cannot be combined with the primary K versus Q results.

| July restore | Median ms | Mean ms | P95 ms | Maximum ms |
| --- | ---: | ---: | ---: | ---: |
| P, source reuse alone | 1,121.35 | 1,108.33 | 1,202.40 | 1,216.80 |
| Q, with destination index | 1,105.20 | 1,098.39 | 1,150.40 | 1,153.80 |

The added index reduced the pooled median by 16.15 ms, or 1.44%. The median paired difference was 4.18 ms in favor of Q and Q won four pairs. This comparison was diagnostic only. [Isolation results](benchmarks/observer-lanes-68/isolation.json) · [Raw observations](benchmarks/observer-lanes-68/raw/isolation.jsonl)

## What changed in the experiment

P preserves unaffected source classifications across successful city orders in one synchronous recovery phase. Q also groups the results by destination. Each bit represents the original budget position of one source. The planner stores viable offers and groups identical ordered sequences of rejection reasons. The first surviving contributor determines the order in which reasons enter the ledger. Repeated reasons count separately, including rejected alternatives on a lane with a usable offer.

Changed economic inputs, holds and the endpoints of a paid order invalidate the affected sources and destinations. A change in a pending order or reverse shipment removes the affected direction. A different demand or command-book gate requires a fresh column. Route, weather and faction staffing changes clear derived data. A failed or broader order drops reuse. A prepopulated ledger or change of source order uses the original per-source lookup. An interrupted quote batch discards the partial index. All candidate generation and final payment checks remain in place.

| Work checked | July 736 | 20 turns |
| --- | ---: | ---: |
| Direct cached-lane lookups on K and P, per build | 22,395 | 177,168 |
| Previously empty lanes replayed without individual lookup on Q | 17,160 | 125,973 |
| Ordered rejection sequences read on Q | 4,230 | 28,953 |
| Cached rejection occurrences reproduced | 52,617 | 381,568 |
| Cached offers reproduced | 1,470 | 4,574 |
| Fresh offers evaluated | 440 | 2,357 |
| Source classifications on K | 3,422 | 38,270 |
| Source classifications on Q | 1,168 | 17,192 |

The [read-only probe](benchmarks/observer-lanes-68/lanes68.py) compared each indexed answer against a direct scan of the live flat ledger, including the identity and order of offers, missing sources and seeded counters. The same page digests were obtained on [K](benchmarks/observer-lanes-68/raw/lanes-K.json), [P](benchmarks/observer-lanes-68/raw/lanes-P.json) and [Q](benchmarks/observer-lanes-68/raw/lanes-Q.json). The new path performed zero individual dictionary reads during indexed lookups in these replays. Invalidation, grouping and fresh source pricing still have costs.

The instrumented July worker spent 476.00 ms on transport scheduling on K and 432.40 ms on Q. Within that phase, fresh supply enumeration fell from 347.20 to 309.10 ms. All 1,635 invalidated lanes still expired. The profiles include instrumentation and separate collection histories. Their nested phase medians cannot be added to infer a saving for an uninstrumented turn.

## Correctness and experimental limits

The [parity checks](benchmarks/observer-lanes-68/parity.json) covered all 2,100 ordered AI entries, RNG states and draw counts, saves, logical browser views, 669 ranked pages and 6,946 offers on the four checkpoints. Of the offers, 6,931 were city offers. July still evaluated all 1,910 offers. Independent repricing of the 735 fresh groups checked 49,158 candidate pairs and the order and multiplicity of 145,364 fresh rejections. Source-level helper counts can fall. Disabling cross-order source reuse in a separate replay reproduced the historical scalar check ledger.

The first targeted run exposed a missing invalidation for a flat ledger populated before the destination index was created. The corrected fallback passed the original test. Additional tests cover 130 ordered sources, simultaneous positive and negative results, changed gates and installments, first-contributor removal, source reordering, staff, weather, held grain and interrupted retry. The focused Python run completed 81 tests with four skips. [Local checks](benchmarks/observer-lanes-68/local-Q.txt) included 512 tests per backend with five skips on Python and none on Rust, 47 evidence tests, Rust formatting and crate checks, reproducible WASM and 24,689 parity vectors. The [720-turn and 180-turn campaigns](benchmarks/observer-lanes-68/campaigns.json) matched byte for byte across 27 reloads. Desktop and touch recovery matched. The 100-command memory runs produced identical final checksums through three compact reloads and a scenario switch and return.

All timings use Chromium 156.0.8078.4 on the same ten-core M1 Pro. A command includes the worker, conversion and visible UI update. The timer excludes startup, checkpoint restore and postchecks. Host load varied substantially, with long pauses before eligible sessions. Of 104 primary pairs, 74 qualified on the first try. Telemetry excluded 76 additional attempts covering 518 commands, all preserved. Three fresh-browser pairs needed the second pass. The primary table excludes the separate P versus Q comparison. Including both experiments, the archive contains 1,574 timed commands across 372 sessions. No diagnostic traces contributed to the decision.

### July restore position

Each position includes one sample from each of six eligible blocks. Block wins for the primary decision compare the median of four restores in each block.

| Restore within session | K (ms) | Q (ms) | Wins for Q |
| --- | ---: | ---: | ---: |
| 1 | 1,114.75 | 1,101.50 | 5/6 |
| 2 | 1,015.20 | 993.65 | 5/6 |
| 3 | 1,103.00 | 1,109.05 | 3/6 |
| 4 | 1,073.85 | 1,028.05 | 6/6 |

## Complete browser turns

1,526 timed commands across 360 completed browser sessions, including attempts excluded by the load limits. Times are in milliseconds. A restore starts each command from the same save. A window runs five consecutive commands with checks between turns. Cold uses one command per fresh browser. Continuous runs 30 turns with a single final check.

### Screen

104 of 104 pairs qualified, covering 1008 commands. The first-attempt columns include complete first attempts even when host load disqualified the pair.

| Turn | n per build | K median | Q median | Change | First K | First Q |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Cold 1 | 12 | 813.35 | 810.20 | -0.39% | 827.05 | 821.40 |
| Cold 181 | 12 | 824.15 | 837.40 | +1.61% | 842.60 | 833.40 |
| Cold 721 | 12 | 1,283.85 | 1,283.40 | -0.04% | 1,283.90 | 1,260.80 |
| Cold 736 | 12 | 1,209.85 | 1,160.30 | -4.10% | 1,220.00 | 1,175.30 |
| Continuous 1 | 60 | 462.55 | 462.15 | -0.09% | 462.55 | 462.15 |
| Continuous 181 | 60 | 734.45 | 748.00 | +1.84% | 734.45 | 748.00 |
| Continuous 721 | 60 | 1,177.35 | 1,126.45 | -4.32% | 1,177.35 | 1,126.45 |
| Continuous 736 | 60 | 1,233.80 | 1,232.50 | -0.11% | 1,260.45 | 1,281.05 |
| Restore 1 | 24 | 697.60 | 688.60 | -1.29% | 697.60 | 688.60 |
| Restore 181 | 24 | 761.30 | 740.20 | -2.77% | 761.30 | 740.20 |
| Restore 721 | 24 | 1,070.85 | 1,038.40 | -3.03% | 1,103.70 | 1,016.20 |
| Restore 736 | 24 | 1,078.40 | 1,075.30 | -0.29% | 1,072.30 | 1,075.30 |
| Window 1 | 30 | 656.50 | 658.40 | +0.29% | 664.10 | 658.40 |
| Window 181 | 30 | 895.20 | 900.65 | +0.61% | 894.60 | 911.30 |
| Window 721 | 30 | 1,298.45 | 1,282.90 | -1.20% | 1,286.45 | 1,287.75 |
| Window 736 | 30 | 1,132.85 | 1,124.05 | -0.78% | 1,222.90 | 1,163.85 |

| July 736 | Median | Mean | P95 | Maximum | Pairs won vs K |
| --- | ---: | ---: | ---: | ---: | ---: |
| K | 1,078.40 | 1,096.37 | 1,255.60 | 1,273.10 | — |
| Q | 1,075.30 | 1,084.98 | 1,243.60 | 1,254.40 | 4/6 |

| July sequence | K median | Q median | Change |
| --- | ---: | ---: | ---: |
| 736 | 1,267.90 | 1,213.80 | -4.27% |
| 737 | 1,126.45 | 1,101.20 | -2.24% |
| 738 | 1,085.90 | 1,057.55 | -2.61% |
| 739 | 1,306.70 | 1,252.65 | -4.14% |
| 740 | 1,036.30 | 1,018.35 | -1.73% |
| Five-turn total | 5,786.60 | 5,679.30 | -1.85% |

| Build | Sessions | Min preflight idle % | Min idle % | Median idle % | Median load | Peak load |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| K | 104 | 40.68 | 25.61 | 54.56 | 7.40 | 11.54 |
| Q | 104 | 41.03 | 26.68 | 56.18 | 7.96 | 11.46 |

## Uninterrupted spectating

Two sessions per build and starting point. Each advances 30 turns with one load and one final digest. These distributions cover different game dates, including July 736 when starting at 721.

| First turn | K median | Q median | K P95 | Q P95 | K max | Q max |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 462.55 | 462.15 | 646.80 | 645.30 | 797.40 | 792.10 |
| 181 | 734.45 | 748.00 | 851.10 | 858.60 | 872.40 | 931.80 |
| 721 | 1,177.35 | 1,126.45 | 1,347.30 | 1,296.40 | 1,371.40 | 1,300.40 |
| 736 | 1,233.80 | 1,232.50 | 1,584.80 | 1,495.90 | 1,671.70 | 1,733.50 |

## Startup and collection traces

July command GC time in milliseconds, averaged at each position over two instrumented sessions. Restore requests a save between commands. Nosave only exports after the last restored command. Continuous loads once and advances through 740. The last column includes collection time during load and save.

| Build | Mode | 1 | 2 | 3 | 4 | 5 | Session GC |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| K | restore | 0.35 | 0.25 | 51.95 | 91.05 | — | 291.70 |
| K | nosave | 0.25 | 0.25 | 105.20 | 0.15 | — | 250.90 |
| K | continuous | 0.25 | 79.85 | 0.30 | 57.00 | 43.80 | 217.90 |
| Q | restore | 0.20 | 0.20 | 60.95 | 43.60 | — | 291.50 |
| Q | nosave | 0.35 | 0.30 | 104.70 | 0.45 | — | 228.25 |
| Q | continuous | 0.15 | 98.30 | 0.70 | 75.25 | 50.40 | 262.00 |

K and Q alternated order in these separate instrumented sessions. Nested spans overlap. Worker time includes execution, allocation, garbage collection and conversion. Outside covers the rest of the complete browser command. Startup measures the start click through the first usable view.

| Arm | Mode | Start | Load | Save | Worker | Encode | Convert | Outside |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| K | restore | 3,346.73 | 602.11 | 162.38 | 1,019.70 | 54.10 | 0.60 | 85.50 |
| K | nosave | 3,342.07 | 601.11 | 176.10 | 988.55 | 54.00 | 0.60 | 84.25 |
| K | continuous | 3,341.82 | 782.00 | 145.20 | 938.65 | 50.90 | 0.60 | 83.85 |
| Q | restore | 3,335.51 | 583.69 | 170.59 | 943.80 | 51.80 | 0.60 | 83.40 |
| Q | nosave | 3,339.72 | 608.38 | 154.45 | 966.80 | 52.60 | 0.55 | 85.10 |
| Q | continuous | 3,343.76 | 774.70 | 145.40 | 972.80 | 54.20 | 0.60 | 86.45 |

Heap values in MiB. Allocator samples bracket requests and exclude any intervening peak. JS totals cover MajorGC and MinorGC events on their marked threads in the 26 command intervals per build.

| Arm | Start capacity | Max growth | Start in use | Max sampled | End in use | Worker JS GC ms | Page JS GC ms |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| K | 195.19 | 0.00 | 49.94 | 95.60 | 81.69 | 0.00 | 115.13 |
| Q | 195.19 | 0.00 | 49.95 | 96.04 | 86.88 | 0.00 | 108.64 |

## Separate diagnostics

| Operation | July K | July Q | 20 turns K | 20 turns Q |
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

| Work | July K | July Q | 20 turns K | 20 turns Q |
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

| Worker measurement in ms | K | Q |
| --- | ---: | ---: |
| AI queue | 23.80 | 23.60 |
| arrivals | 93.80 | 95.20 |
| convoy movement | 13.70 | 13.30 |
| diplomacy | 11.70 | 11.80 |
| domestic orders | 36.20 | 35.60 |
| economic planning | 135.30 | 138.30 |
| faction settlement | 35.90 | 35.90 |
| military provisioning | 67.60 | 67.20 |
| offensive planning | 16.90 | 18.30 |
| other Python | 30.30 | 28.60 |
| other strategic AI | 139.50 | 140.60 |
| reinforcement | 11.40 | 12.00 |
| response encoding | 50.20 | 51.20 |
| transaction snapshot | 24.70 | 24.30 |
| transport scheduling | 476.00 | 432.40 |
| validation | 103.10 | 103.20 |
| view construction | 104.80 | 100.50 |
| view packing | 3.70 | 3.80 |
| enumeration_ms | 347.20 | 309.10 |
| abi_total_ms | 41.20 | 40.20 |
| copy_ms | 7.50 | 7.90 |

One 100-command memory run per build with three reloads and a scenario switch and return. Values in MiB.

| Build | Peak command RSS | Pyodide high water | End capacity | Checks |
| --- | ---: | ---: | ---: | ---: |
| K | 2,136.83 | 281.12 | 281.12 | Pass |
| Q | 2,094.36 | 281.12 | 281.12 | Pass |

## Verification and delivery

Both technical revisions went through full verification on the development branch. The evidence-only commit adds the report, raw observations and checksums. This study has no PR or production deployment.

| Build | Revision | Workflow | Passed | Skipped |
| --- | --- | --- | ---: | ---: |
| Destination cache candidate | [35ae0bbf](https://github.com/kai987/Three-Kingdoms2-King-mainland/commit/35ae0bbfb585d96d2eb4566886272a43b01b0f3f) | [Run 49718151700](https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/49718151700) | 34 | 3 |
| Retained runtime | [0b7ca2bc](https://github.com/kai987/Three-Kingdoms2-King-mainland/commit/0b7ca2bcbb3d07ee33d216e03d3b2dd96c2c2699) | [Run 49751432859](https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/49751432859) | 34 | 3 |

[Reproduction](benchmarks/observer-lanes-68/REPRODUCE.md) · [Inputs and commits](benchmarks/observer-lanes-68/revisions.json) · [Build hashes](benchmarks/observer-lanes-68/exports.json) · [Retained export](benchmarks/observer-lanes-68/retained.json) · [Results and gates](benchmarks/observer-lanes-68/results.json) · [All sessions](benchmarks/observer-lanes-68/raw/sessions.jsonl) · [SHA-256 manifest](benchmarks/observer-lanes-68/SHA256SUMS)
