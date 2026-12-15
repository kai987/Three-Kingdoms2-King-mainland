# Stage 6.2 · Supply feasibility before full pricing

**Retain Stage 6.1.** All correctness checks passed. On July turn 736, the median full command after restoring the checkpoint fell from 1,227.85 ms to 1,224.40 ms. That 3.45 ms reduction (0.28%) missed the required 1.25% and the 1,200 ms milestone. The candidate won four of six pairs against the required five. Mean, P95, memory and regression guards passed. The [selection criteria](benchmarks/observer-feasibility-62/protocol.md) therefore stopped the experiment before independent confirmation.

The stronger result was in continuous play. The median total for turns 736–740 fell from 5,929.35 ms to 5,667.20 ms (262.15 ms, 4.42%). All five position medians fell. Across the same windows, the median per command improved 3.22%. The P95 of restored turn 736 fell 92.20 ms. These results warrant distinguishing continuous observation from repeated restores in future studies.

The study collected 544 timed commands. All 48 required pairs qualified, covering 432 commands. Host telemetry excluded 12 other pairs with 112 commands. All outputs, including excluded samples, passed the checksum checks. No earlier-stage timings were pooled.

The [candidate and its tests](https://github.com/kai987/Three-Kingdoms2-King-mainland/commit/39f20cc595084feadc42d4d270226158afc4d3e1) remain in development history. The [retained technical revision](https://github.com/kai987/Three-Kingdoms2-King-mainland/commit/d188a3ac99e66b423f300b8b90d680a9b10a3ebe) has the control's complete application and test tree. Of the 5,137 exported files, only two build identity records changed. The Python archive and WASM match the control byte for byte.

## Why the operation counts need context

On July 736, the candidate avoided 347 distinct batch trip prices while keeping every funded route. The amount of work per skipped call varied. Some prior calls were cache hits. Proving the rejection also raised remaining-demand lookups from 384 to 620, and route ranking still ran 1,296 times. The separate instrumented profile measured fresh enumeration at 353.5 ms for H and 329.2 ms for J. Those worker timings include instrumentation and cannot predict the change in whole-command latency. This comparison did not isolate the effect of each optimization individually.

## Candidate and control

[H](https://github.com/kai987/Three-Kingdoms2-King-mainland/commit/03b5bd48698f3a4fc981626ccc47932457f6409a) is the Stage 6.1 development tree. Its simulation and Rust sources match [the released engine](https://github.com/kai987/Three-Kingdoms2-King-mainland/commit/5d6aa17d5c9f6089a830293b7bcd1aff38f3ecaf). Both arms used the development branch's web assets, including its cloud configuration. [J](https://github.com/kai987/Three-Kingdoms2-King-mainland/commit/39f20cc595084feadc42d4d270226158afc4d3e1) changes six simulation modules and adds seven focused tests. The [protocol](benchmarks/observer-feasibility-62/protocol.md) fixes the checkpoints, host limits, pairing, retry and selection criteria.

* Each route still needs a legal outbound and return path. For regional procurement with zero spendable escort grain, J checks whether either direction could freeze or hit the forecast horizon. In those cases the full quote remains authoritative. For a proven open journey, each escort needs a positive amount of grain. Only the delivery deadline can change the rejection reason.
* The fastest eligible travel rate covers a normal day's work per day. The slowest unfrozen rate covers half. Each physical part rounds up by less than one tick. With at most one day's worth of rounding ticks per leg, the upper bound is twice the quoted days plus the leg count. If the bounds straddle the last usable meal, the outward arrival is evaluated at the applicable expected or conservative date. The return leg has already been proved possible at every departure offset within this model.
* The ordinary transport path still checks the original shortlist, weather, return provisions and gold. It skips constructing an offer when no usable grain can travel and no gold can be sent. The rejection enters the same position in the ordered counts.
* Each plan caches the grain left after commitments and ranks eligible officers by troop count and the channel's tie breaker. Absences, role restrictions, reservations and defense still apply at selection. The next plan discards these resource reads after a successful or failed order. Only the physical bounds can survive in the verified route book. Changes to the date, weather, graph, access, ownership or policy invalidate the book.

## What the checks established

The [20-turn comparison](benchmarks/observer-feasibility-62/parity.json) covered all 2,100 ordered AI entries, RNG states and draw counts, save and browser-view checksums, 1,345 economic plans, 669 pages and 6,946 offers. There were 735 fresh groups producing 2,357 offers, with 145,364 recorded rejections. Their order and multiplicity matched. July 736 still considered 1,910 offers.

The [same-state replay](benchmarks/observer-feasibility-62/raw/feasibility-J.json) independently checked the bypassed cases against full market meal calculations and dated scalar round trips. Of 5,558 zero-budget calls, 4,643 avoided full trip pricing. Of those, 3,359 failed on provisions and 1,284 were already late or covered. The remaining 915 went through full pricing. Distinct batch trips fell from 6,044 to 2,387. In July, they fell from 679 to 332. Calls shared with funded requests still count as necessary.

Ordinary pricing eliminated 547 additional empty constructions over H, including 145 on July 736. The comparison also checked every one of the 23,557 escort selections against a newly computed minimum and all 2,625 cached or fresh source balances against current commitments. Sorting and scanning have different costs. Additional date lookups and the storage for bounds and rankings are included in the timed candidate.

Full seasonal projections fell from 7,883 to 4,127. The [directed-leg audit](benchmarks/observer-feasibility-62/bounds.json) checked the interval against 42,784 forecasts across four graphs, seven departure offsets and both risk weightings. Of 3,158 directed observations, 3,056 admitted the bound and 102 required fallback. This sample does not exhaust all possible campaigns or weather combinations.

## How to read the timings

The only latency comparison is between new full Chromium commands on the same ten-core M1 Pro, allocator, Pyodide 314.0.7 and WASM. Browser startup, input restore and the final checksum reads are outside the timer. Simulation, data transfers and UI completion are included. Each five-turn window starts at the indicated checkpoint and advances consecutively. Its pooled median is per command. The five-turn total is a median of sums. Worker profiles, workload counters and memory tests were collected separately and cannot be added to the browser times.

The two-second preflight required at least 40% CPU idle and ending one-minute load at most 10. A scored session required 25% idle and peak load at most 12. Idle spread within a pair could not exceed eight percentage points and the load spread could not exceed three units. The first qualifying attempt counted. Only host telemetry could trigger a retry.

## Regression and reproduction

The [local test summary](benchmarks/observer-feasibility-62/local-J.txt) records 391 tests on each backend, with five Python skips, 47 evidence checks, Rust tests, the WASM build check and 24,689 parity vectors. A local log filter initially used the wrong grep option. The summary was extracted again from the completed log and checked against both suite counts and the final completion line. No game test was retried for that correction.

The [campaign digests](benchmarks/observer-feasibility-62/campaigns.json) match across the 720-turn continuation and 180-turn opening with a total of 27 reloads. Browser recovery matched for [desktop](benchmarks/observer-feasibility-62/raw/recovery-desktop-J.json) and [touch](benchmarks/observer-feasibility-62/raw/recovery-touch-J.json). The [independent scalar checks](benchmarks/observer-feasibility-62/differential.json) include every remaining batch trip, shipment and regional meal price.

## Complete browser turns

544 timed commands across 120 completed browser sessions, including attempts excluded by the load limits. Times are in milliseconds. A restore starts each command from the same save. A window runs five consecutive commands from that checkpoint.

### Screen

48 of 48 pairs qualified, covering 432 commands. The first-attempt columns include complete first attempts even when host load disqualified the pair.

| Turn | n per build | H median | J median | Change | First H | First J |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Restore 1 | 24 | 748.85 | 747.00 | -0.25% | 741.50 | 747.00 |
| Restore 181 | 24 | 838.75 | 832.55 | -0.74% | 838.75 | 832.55 |
| Restore 721 | 24 | 1,164.55 | 1,164.00 | -0.05% | 1,164.55 | 1,164.00 |
| Restore 736 | 24 | 1,227.85 | 1,224.40 | -0.28% | 1,230.85 | 1,224.40 |
| Window 1 | 30 | 652.35 | 652.20 | -0.02% | 658.55 | 658.95 |
| Window 181 | 30 | 894.00 | 891.70 | -0.26% | 901.40 | 894.90 |
| Window 721 | 30 | 1,283.90 | 1,252.60 | -2.44% | 1,286.45 | 1,259.35 |
| Window 736 | 30 | 1,141.15 | 1,104.45 | -3.22% | 1,141.15 | 1,120.45 |

| July 736 | Median | Mean | P95 | Maximum | Pairs won vs H |
| --- | ---: | ---: | ---: | ---: | ---: |
| H | 1,227.85 | 1,232.83 | 1,381.40 | 1,412.20 | — |
| J | 1,224.40 | 1,223.32 | 1,289.20 | 1,373.90 | 4/6 |

| July sequence | H median | J median | Change |
| --- | ---: | ---: | ---: |
| 736 | 1,272.10 | 1,250.25 | -1.72% |
| 737 | 1,137.65 | 1,104.45 | -2.92% |
| 738 | 1,076.05 | 1,030.75 | -4.21% |
| 739 | 1,329.15 | 1,280.10 | -3.69% |
| 740 | 1,069.65 | 1,020.85 | -4.56% |
| Five-turn total | 5,929.35 | 5,667.20 | -4.42% |

| Build | Sessions | Min preflight idle % | Min idle % | Median idle % | Median load | Peak load |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| H | 48 | 45.87 | 46.28 | 64.55 | 6.01 | 10.47 |
| J | 48 | 46.86 | 42.24 | 64.65 | 6.16 | 9.99 |

## Separate diagnostics

These are calls and constructed quotes from separate untimed replays. Empty ordinary quotes have neither net grain nor gold. An additional check of the remaining demand can avoid pricing an entire round trip.

| Feasibility | July H | July J | 20 turns H | 20 turns J |
| --- | ---: | ---: | ---: | ---: |
| `distinct_trips` | 679 | 332 | 6044 | 2387 |
| `only_unfunded` | 397 | 50 | 4288 | 631 |
| `shared` | 132 | 34 | 600 | 141 |
| `unfunded_calls` | 623 | 113 | 5558 | 915 |
| `unfunded_checked` | 0 | 510 | 0 | 4643 |
| `source_rations` | 0 | 419 | 0 | 3359 |
| `too_late_or_already_covered` | 0 | 91 | 0 | 1284 |
| `empty_skipped` | 11 | 156 | 344 | 891 |
| `minimum_scans` | 664 | 0 | 6451 | 0 |
| `roster_sorts` | 0 | 460 | 0 | 4405 |
| `first_balance` | 0 | 130 | 0 | 1258 |
| `reused_balance` | 0 | 276 | 0 | 1367 |

| Operation | July H | July J | 20 turns H | 20 turns J |
| --- | ---: | ---: | ---: | ---: |
| `groups` | 83 | 83 | 735 | 735 |
| `source_visits` | 1600 | 1600 | 16802 | 16802 |
| `pairs` | 4621 | 4621 | 49158 | 49158 |
| `donor_passes` | 40 | 40 | 403 | 403 |
| `donor_checks` | 1075 | 1075 | 11708 | 11708 |
| `crew_selection` | 2077 | 2077 | 23557 | 23557 |
| `after` | 384 | 620 | 3486 | 5710 |
| `trip` | 1442 | 932 | 10388 | 5745 |
| `meal` | 230 | 230 | 7416 | 2402 |
| `ordinary` | 272 | 272 | 1578 | 1578 |
| `ordinary_constructed` | 261 | 116 | 1230 | 683 |
| `ordinary_empty` | 145 | 0 | 547 | 0 |
| `market_candidate` | 412 | 412 | 1983 | 1983 |
| `granary_candidate` | 309 | 309 | 1866 | 1866 |
| `lane_records` | 4611 | 4611 | 49054 | 49054 |
| `rejections` | 13609 | 13609 | 145364 | 145364 |

Counts from separate supply replays. The two rows prefixed with `turn_` include all callers. Other rows count work inside fresh offer groups. No counters ran in the latency sessions.

| Work | July H | July J | 20 turns H | 20 turns J |
| --- | ---: | ---: | ---: | ---: |
| `wide_calls` | 25 | 25 | 274 | 274 |
| `small_calls` | 58 | 58 | 461 | 461 |
| `batches` | 83 | 83 | 735 | 735 |
| `projection` | 151 | 54 | 7883 | 4127 |
| `small_projection` | 14 | 0 | 229 | 64 |
| `certificate_prices` | 919 | 574 | 3791 | 2144 |
| `safe_options` | 1296 | 1296 | 11162 | 11162 |
| `physical` | 225 | 225 | 1565 | 1565 |
| `loss_profiles` | 209 | 209 | 1440 | 1440 |
| `meal` | 230 | 230 | 7416 | 2402 |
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

| Worker measurement in ms | H | J |
| --- | ---: | ---: |
| AI queue | 23.80 | 23.10 |
| arrivals | 105.20 | 101.10 |
| convoy movement | 15.00 | 14.70 |
| diplomacy | 12.10 | 12.50 |
| domestic orders | 60.30 | 60.50 |
| economic planning | 149.60 | 147.00 |
| faction settlement | 57.30 | 58.90 |
| military provisioning | 69.30 | 68.50 |
| offensive planning | 17.20 | 17.70 |
| other Python | 31.60 | 30.10 |
| other strategic AI | 150.00 | 151.60 |
| reinforcement | 13.80 | 13.90 |
| response encoding | 50.40 | 51.10 |
| transaction snapshot | 24.50 | 25.20 |
| transport scheduling | 492.50 | 467.70 |
| validation | 104.80 | 106.80 |
| view construction | 104.00 | 106.70 |
| view packing | 3.60 | 3.60 |
| enumeration_ms | 353.50 | 329.20 |
| abi_total_ms | 41.70 | 41.60 |
| copy_ms | 8.40 | 9.60 |

One 100-command memory run per build with three reloads and a scenario switch and return. Values in MiB.

| Build | Peak command RSS | Pyodide high water | End capacity | Checks |
| --- | ---: | ---: | ---: | ---: |
| H | 2,157.94 | 281.06 | 281.06 | Pass |
| J | 2,138.00 | 281.12 | 281.12 | Pass |

## Verification and delivery

Both technical revisions went through full verification on the development branch. The evidence-only commit adds the report, raw observations and checksums. This study has no PR or production deployment.

| Build | Revision | Workflow | Passed | Skipped |
| --- | --- | --- | ---: | ---: |
| Supply candidate | [39f20cc5](https://github.com/kai987/Three-Kingdoms2-King-mainland/commit/39f20cc595084feadc42d4d270226158afc4d3e1) | [Run 49498449800](https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/49498449800) | 34 | 3 |
| Retained runtime | [d188a3ac](https://github.com/kai987/Three-Kingdoms2-King-mainland/commit/d188a3ac99e66b423f300b8b90d680a9b10a3ebe) | [Run 49505341415](https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/49505341415) | 34 | 3 |

[Reproduction](benchmarks/observer-feasibility-62/REPRODUCE.md) · [Inputs and commits](benchmarks/observer-feasibility-62/revisions.json) · [Build hashes](benchmarks/observer-feasibility-62/exports.json) · [Retained export](benchmarks/observer-feasibility-62/retained.json) · [Results and gates](benchmarks/observer-feasibility-62/results.json) · [All sessions](benchmarks/observer-feasibility-62/raw/sessions.jsonl) · [SHA-256 manifest](benchmarks/observer-feasibility-62/SHA256SUMS)
