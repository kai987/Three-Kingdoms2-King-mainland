# Stage 6.5 · Shared supply pricing

**Retain Stage 6.3.** The combined candidate made fewer price calculations but failed four July retention checks. The full browser median for turn 736 rose from 1,127.40 to 1,143.60 ms (+1.44%). The mean rose 0.78 ms, P95 rose 11.20 ms and only two of six paired blocks favored M. Neither the 1,100 ms milestone nor the one-second goal was reached. The frozen protocol stopped before confirmation.

The experimental code and its tests are preserved in [158c799a](https://github.com/kai987/Three-Kingdoms2-King-mainland/commit/158c799a3897c0d5c8a263fc8545084dfe32c1ac). The [retained technical tree](https://github.com/kai987/Three-Kingdoms2-King-mainland/commit/cfa8466d2713f41e75a4eb04859426da5c81cee5) matches the prior accepted runtime and tests. Production is unchanged.

## Reading the timing difference

The median time for all five consecutive July turns fell from 5,707.85 to 5,619.65 ms (−1.55%). M won all six five-turn totals. The pooled median of individual commands across the same windows rose 0.32%. A median of totals measures a different quantity from the median of pooled commands. The acceptance test was the standalone restored July turn.

The instrumented worker spent 356.90 ms on fresh offers in K and 310.30 ms in M. These are separate profiled runs. A profiler adds overhead per call, so eliminating calls can lower instrumented time more than the complete uninstrumented command. The observed data cannot attribute the full-turn result to any one cost.

The following diagnostic compares the same position in each qualifying block of four restores. Each cell is a median across six sessions. M was faster on the first restore of every pair and slower on the third restore of every pair. The timer includes execution through the UI update. Startup, restoring the input and postchecks are outside the interval. All four positions counted in the preregistered result. This observation suggests checking session-dependent costs, including allocation and collection, in a separate profile. It does not establish a cause.

| Restore within session | K (ms) | M (ms) | Wins for M |
| --- | ---: | ---: | ---: |
| 1 | 1,181.40 | 1,156.15 | 6/6 |
| 2 | 1,088.05 | 1,076.30 | 4/6 |
| 3 | 1,138.50 | 1,170.05 | 0/6 |
| 4 | 1,103.15 | 1,100.20 | 4/6 |

[Recalculate this post-run table](benchmarks/observer-offers-65/positions65.py) with Python from the evidence checkout.

The same ten-core M1 Pro and Chromium 156.0.8078.4 ran both builds serially. Of 57 attempted pairs, 48 qualified. The other nine pairs (80 commands) remain in the raw evidence. Host criteria alone determined retries. Two July restore pairs required retries. First-attempt July medians favored M by 4.95 ms, which also falls short of the required 1.25% gain. No measurements were repeated based on outcome.

## What was compared

[Protocol](benchmarks/observer-offers-65/protocol.md) · [Revisions](benchmarks/observer-offers-65/revisions.json) · [Reproduction](benchmarks/observer-offers-65/REPRODUCE.md)

* **K** is the retained Stage 6.3 simulation at [4aef818e](https://github.com/kai987/Three-Kingdoms2-King-mainland/commit/4aef818e5d9028e50d5b73eda68af2f368eefd2e). Source and crates match [released main](https://github.com/kai987/Three-Kingdoms2-King-mainland/commit/d403c8bded6f49ea9d5536b6026d607a8ad9fe2a). The Stage 6.4 trial is excluded.
* **J** is a new untimed replay of K with only the [Stage 6.2 feasibility changes](https://github.com/kai987/Three-Kingdoms2-King-mainland/commit/39f20cc595084feadc42d4d270226158afc4d3e1). Its source files match the [recorded Git blobs](benchmarks/observer-offers-65/patch-blobs.json). It isolates work counts. No earlier timings enter the decision.
* **M** is the [Stage 6.5 candidate](https://github.com/kai987/Three-Kingdoms2-King-mainland/commit/158c799a3897c0d5c8a263fc8545084dfe32c1ac). It combines feasibility checks with new reuse of verified rankings, trip prices, meal charges and path summaries. Only K and M were timed. The comparison measures the whole combination on the development web configuration.

## How pricing changed

The planner still searches for a legal outward and return path. A regional purchase with no available escort grain can be rejected early when the current forecast can prove the reason. Routes with uncertain ice or duration fall back to the full calculation. Remaining need, minimum stock, gold-only transfers, usable capacity and reserved funds are checked before eliminating an empty ordinary offer. Each new plan reads the roster and commitments again.

Rankings for a completed pair can be shared by the three channels within a verified route book. Missing routes in a partial book stay local to that query. A change in the calendar, weather, roads, ownership, permissions or transport mode replaces the book. Each fresh comparison reads escort strength. The round-trip key distinguishes both directions, the grain divisor and the conservative pricing policy. The meal key preserves the individual weights of both legs and the outbound reserves. Stock, market availability, deadlines and affordability remain live.

The native forest still solves both the land and fastest modes. When every predecessor edge matches, one summary supplies both answers. Callers receive their own path, route and mode lists. Tests cover parallel roads with different earlier edges, partial books, staff changes, reserves and repeated transactions.

## Cost and correctness

July 736 still evaluated 1,910 offers. For 2,324 ranking requests, K and J each entered the route-ranking function 1,296 times. M entered it 840 times. Pass-level trip-pricing calls fell from 783 to 388 with feasibility alone, then to 256 with shared pricing. Those counts include cache lookups. They are separate from complete seasonal projections. The native path adapter returned 1,548 July path results with 1,059 summary constructions.

Across 20 turns, all three runs returned the same 13,890 native path results and 17,598 rankings. M constructed 9,635 summaries. All 6,332 batched meal charges matched independent live calculations. Direct comparisons covered 4,643 early regional rejections. Of these, 3,359 failed on source rations and 1,284 were late or already covered. The other 915 unfunded attempts used full prices. The probe checked 42,784 seasonal projections on 3,056 directed road observations. Another 102 observations were outside the proof and stayed on the fallback path.

The planner checked the same 49,158 source and demand pairs. It avoided constructing 547 empty ordinary offers. There was additional work in the feasibility test. Dated remaining-need evaluations rose from 3,486 to 5,710. Call counts alone cannot establish a latency benefit.

[Independent comparisons](benchmarks/observer-offers-65/parity.json) · [Feasibility receipts](benchmarks/observer-offers-65/raw/feasibility-M.json) · [Shared prices](benchmarks/observer-offers-65/raw/fresh-M.json) · [Forecast checks](benchmarks/observer-offers-65/bounds.json) · [Scalar checks](benchmarks/observer-offers-65/differential.json)

## Complete browser turns

512 timed commands across 114 completed browser sessions, including attempts excluded by the load limits. Times are in milliseconds. A restore starts each command from the same save. A window runs five consecutive commands from that checkpoint.

### Screen

48 of 48 pairs qualified, covering 432 commands. The first-attempt columns include complete first attempts even when host load disqualified the pair.

| Turn | n per build | K median | M median | Change | First K | First M |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Restore 1 | 24 | 710.35 | 712.90 | +0.36% | 710.35 | 712.90 |
| Restore 181 | 24 | 782.15 | 762.05 | -2.57% | 775.70 | 762.05 |
| Restore 721 | 24 | 1,114.05 | 1,092.10 | -1.97% | 1,114.05 | 1,092.10 |
| Restore 736 | 24 | 1,127.40 | 1,143.60 | +1.44% | 1,146.45 | 1,141.50 |
| Window 1 | 30 | 639.40 | 650.15 | +1.68% | 639.40 | 650.15 |
| Window 181 | 30 | 879.55 | 855.05 | -2.79% | 881.15 | 853.70 |
| Window 721 | 30 | 1,294.50 | 1,213.70 | -6.24% | 1,294.50 | 1,213.70 |
| Window 736 | 30 | 1,101.35 | 1,104.85 | +0.32% | 1,110.50 | 1,091.85 |

| July 736 | Median | Mean | P95 | Maximum | Pairs won vs K |
| --- | ---: | ---: | ---: | ---: | ---: |
| K | 1,127.40 | 1,132.58 | 1,190.20 | 1,255.50 | — |
| M | 1,143.60 | 1,133.36 | 1,201.40 | 1,269.20 | 2/6 |

| July sequence | K median | M median | Change |
| --- | ---: | ---: | ---: |
| 736 | 1,228.85 | 1,217.25 | -0.94% |
| 737 | 1,091.10 | 1,104.85 | +1.26% |
| 738 | 1,074.65 | 1,050.40 | -2.26% |
| 739 | 1,314.30 | 1,275.00 | -2.99% |
| 740 | 1,005.05 | 972.65 | -3.22% |
| Five-turn total | 5,707.85 | 5,619.65 | -1.55% |

| Build | Sessions | Min preflight idle % | Min idle % | Median idle % | Median load | Peak load |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| K | 48 | 56.18 | 37.92 | 52.31 | 7.61 | 11.48 |
| M | 48 | 53.35 | 40.61 | 52.05 | 7.31 | 11.08 |

## Separate diagnostics

J uses the feasibility checks alone on this control. M adds sharing of verified route rankings, trip and meal prices and native path summaries. Only K and M were timed. Pass trip calls include lookups that can hit an existing cache. Summary counts cover native forest output across the complete command.

| Operation | July K | July J | July M | 20 turns K | 20 turns J | 20 turns M |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| paths | 1548 | 1548 | 1548 | 13890 | 13890 | 13890 |
| summaries | 1548 | 1548 | 1059 | 13890 | 13890 | 9635 |
| rankings | 2324 | 2324 | 2324 | 17598 | 17598 | 17598 |
| safe_options | 1296 | 1296 | 840 | 11162 | 11162 | 7330 |
| trip | 783 | 388 | 256 | 6828 | 2702 | 1973 |
| seasonal_meals | 1322 | 975 | 263 | 10403 | 6746 | 2487 |
| unit_reads | 2335 | 1593 | 621 | 24647 | 11850 | 5938 |
| certificate_prices | 919 | 574 | 574 | 3791 | 2144 | 2144 |
| projection | 151 | 54 | 54 | 7883 | 4127 | 4127 |
| reason_maps | 4611 | 4611 | 4611 | 49054 | 49054 | 49054 |

| Feasibility | July K | July M | 20 turns K | 20 turns M |
| --- | ---: | ---: | ---: | ---: |
| distinct_trips | 679 | 332 | 6044 | 2387 |
| only_unfunded | 397 | 50 | 4288 | 631 |
| unfunded_calls | 623 | 113 | 5558 | 915 |
| unfunded_checked | 0 | 510 | 0 | 4643 |
| source_rations | 0 | 419 | 0 | 3359 |
| too_late_or_already_covered | 0 | 91 | 0 | 1284 |
| empty_skipped | 11 | 156 | 344 | 891 |
| first_balance | 0 | 130 | 0 | 1258 |
| reused_balance | 0 | 276 | 0 | 1367 |

| Operation | July K | July M | 20 turns K | 20 turns M |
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

| Work | July K | July M | 20 turns K | 20 turns M |
| --- | ---: | ---: | ---: | ---: |
| `wide_calls` | 25 | 25 | 274 | 274 |
| `small_calls` | 58 | 58 | 461 | 461 |
| `batches` | 83 | 83 | 735 | 735 |
| `projection` | 151 | 54 | 7883 | 4127 |
| `small_projection` | 14 | 0 | 229 | 64 |
| `certificate_prices` | 919 | 574 | 3791 | 2144 |
| `safe_options` | 1296 | 840 | 11162 | 7330 |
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

| Worker measurement in ms | K | M |
| --- | ---: | ---: |
| AI queue | 22.90 | 22.80 |
| arrivals | 96.80 | 93.30 |
| convoy movement | 14.00 | 13.70 |
| diplomacy | 11.70 | 12.20 |
| domestic orders | 36.40 | 34.70 |
| economic planning | 135.80 | 139.00 |
| faction settlement | 36.10 | 35.90 |
| military provisioning | 65.90 | 66.10 |
| offensive planning | 16.40 | 17.00 |
| other Python | 28.00 | 27.10 |
| other strategic AI | 140.40 | 139.00 |
| reinforcement | 11.60 | 11.40 |
| response encoding | 51.70 | 50.10 |
| transaction snapshot | 24.70 | 24.20 |
| transport scheduling | 489.60 | 441.50 |
| validation | 102.70 | 101.20 |
| view construction | 108.30 | 100.90 |
| view packing | 3.60 | 3.80 |
| enumeration_ms | 356.90 | 310.30 |
| abi_total_ms | 40.20 | 40.00 |
| copy_ms | 7.30 | 6.20 |

One 100-command memory run per build with three reloads and a scenario switch and return. Values in MiB.

| Build | Peak command RSS | Pyodide high water | End capacity | Checks |
| --- | ---: | ---: | ---: | ---: |
| K | 2,289.03 | 281.12 | 281.12 | Pass |
| M | 2,170.80 | 281.12 | 281.12 | Pass |

## Regression checks

All 2,100 ordered AI entries, RNG states and draws, save and browser-view checksums matched across the 20-command browser audit. The two workers returned the same 669 pages, 6,946 offers and 735 groups with 2,357 fresh offers. Independent replay preserved 145,364 rejection occurrences and their order. A fresh calculation matched all 1,345 economic plans across 45,272 city entries and 1,374 commitments. Desktop and touch recovery matched. Both long runs matched the archived 720-turn and 180-turn streams through 27 reloads.

One 100-command browser run per build included three compact reloads and switching scenarios and back. End checksums matched. Peak command process memory was 5.17% lower in M, with equal Pyodide high-water capacity. The candidate's local backend checks passed 514 tests on Python with five skips and all 519 tests on Rust. Rust formatting, 18 crate tests, 47 evidence tests, a reproducible WASM build and 24,689 reference cases passed. The final export matches K across 5,137 files except for the two build identity records.

[Campaign receipts](benchmarks/observer-offers-65/campaigns.json) · [Independent economic plans](benchmarks/observer-offers-65/shadow.json) · [Memory](benchmarks/observer-offers-65/memory.json) · [Local checks](benchmarks/observer-offers-65/local-M.txt) · [Profiles](benchmarks/observer-offers-65/profiles.json)

## Verification and delivery

Both technical revisions went through full verification on the development branch. The evidence-only commit adds the report, raw observations and checksums. This study has no PR or production deployment.

| Build | Revision | Workflow | Passed | Skipped |
| --- | --- | --- | ---: | ---: |
| Supply candidate | [158c799a](https://github.com/kai987/Three-Kingdoms2-King-mainland/commit/158c799a3897c0d5c8a263fc8545084dfe32c1ac) | [Run 49557096322](https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/49557096322) | 34 | 3 |
| Retained runtime | [cfa8466d](https://github.com/kai987/Three-Kingdoms2-King-mainland/commit/cfa8466d2713f41e75a4eb04859426da5c81cee5) | [Run 49564692605](https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/49564692605) | 34 | 3 |

[Reproduction](benchmarks/observer-offers-65/REPRODUCE.md) · [Inputs and commits](benchmarks/observer-offers-65/revisions.json) · [Build hashes](benchmarks/observer-offers-65/exports.json) · [Retained export](benchmarks/observer-offers-65/retained.json) · [Results and gates](benchmarks/observer-offers-65/results.json) · [All sessions](benchmarks/observer-offers-65/raw/sessions.jsonl) · [SHA-256 manifest](benchmarks/observer-offers-65/SHA256SUMS)
