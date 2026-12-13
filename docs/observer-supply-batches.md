# Stage 5.3 · Batched city supply offers

**Keep the Stage 5.2 runtime on the development branch.** In the initial July screen, the full-turn median moved from 1,514.00 to 1,457.30 ms (-3.75%). The candidate won 4 of 4 matched browser pairs.

July's large batches used less time and the complete command saved 56.70 ms at the median. However, the median was above the 1,350 ms retention ceiling and P95 rose 86.50 ms. The turn 181 window regressed 6.41%, and the fresh-restore medians for turns 1 and 181 exceeded their allowed increases. No confirmation or 100-turn memory series was run. All 96 restores and 80 consecutive commands are included.

**Timing limitation.** The one-minute system load on this 10-core host rose from 5.94 before the windows to 20.52 before the July screen. It reached 101.29 at the boundary between turns 181 and 1. Local campaign checks and profiling had already finished. Host contention limits attribution. In particular, the first five turns never invoked the new wide-group evaluator, yet the opening restore and consecutive results moved in opposite directions. No samples were replaced. The run cannot establish the size of a quiet-host speedup or attribute the early slowdowns to batching.

[Protocol](https://github.com/kai987/Three-Kingdoms2-King-mainland/blob/652a4b78e7449d4906449ac093f026d3ea843fd7/docs/benchmarks/observer-supply-batches/protocol.md) · [Measured engine](https://github.com/kai987/Three-Kingdoms2-King-mainland/commit/17706b2cbd4d328a5786a067017c4d844dbce339) · [Evidence snapshot](https://github.com/kai987/Three-Kingdoms2-King-mainland/tree/2615958c1bb7db39066f35d4c27533831e5a9328/docs/benchmarks/observer-supply-batches) · [Reproduce](benchmarks/observer-supply-batches/REPRODUCE.md)

## Whole browser turns

A is the development control with the released engine. B is the batched candidate. Times in milliseconds include the command through UI update, including transfer and conversion. Startup, restoring the input, output hashing and diagnostic probes are outside the interval. The screen includes 12 restores per build and checkpoint. Each pair compares two three-restore session medians. Negative changes indicate lower latency. P95 uses the nearest rank and equals the maximum for 12 samples.

| Turn | Median A | Median B | Change | Mean A → B | P95 A → B | Max A → B | B wins |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| [1](benchmarks/observer-supply-batches/raw/1/screen.json) | 871.25 | 929.95 | +6.74% | 901.44 → 970.82 | 995.30 → 1,458.00 | 995.30 → 1,458.00 | 0/4 |
| [181](benchmarks/observer-supply-batches/raw/181/screen.json) | 1,017.90 | 1,068.25 | +4.95% | 1,015.87 → 1,088.43 | 1,138.80 → 1,388.40 | 1,138.80 → 1,388.40 | 2/4 |
| [721](benchmarks/observer-supply-batches/raw/721/screen.json) | 1,463.20 | 1,356.90 | -7.26% | 1,465.19 → 1,414.56 | 1,748.80 → 1,641.00 | 1,748.80 → 1,641.00 | 3/4 |
| [736](benchmarks/observer-supply-batches/raw/736/screen.json) | 1,514.00 | 1,457.30 | -3.75% | 1,537.36 → 1,494.45 | 1,818.90 → 1,905.40 | 1,818.90 → 1,905.40 | 4/4 |

July finished 207.30 ms above the 1,250 ms milestone and 457.30 ms above one second. The retention criteria use the Stage 5.2 ceiling of 1,350 ms as well as relative improvement, mean, P95, paired wins and regression limits. The absolute goals are reported separately.

## Consecutive commands

The two reversed-order blocks each contain five commands per build. The savings column uses the median of paired differences within blocks. It can differ from subtracting the two pooled medians.

| Starting turn | A median | B median | Change | Paired saving | B faster | Inside allowance |
| ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 1 | 842.85 | 695.10 | -17.53% | +40.90 | 6/10 | Yes |
| 181 | 1,054.05 | 1,121.65 | +6.41% | -55.30 | 3/10 | No |
| 721 | 1,479.50 | 1,480.95 | +0.10% | -38.40 | 4/10 | Yes |
| 736 | 1,698.00 | 1,634.10 | -3.76% | +90.40 | 6/10 | Yes |

The 721 restore improved 7.26% but its five-command window was nearly flat. Both comparisons at 181 slowed. A future study should predefine host isolation and compare the shared direction and loading work separately from the calendar shortcut, especially on winter dates where the full projection still runs.

[All 80 commands](benchmarks/observer-supply-batches/raw/windows.jsonl) · [Host conditions](benchmarks/observer-supply-batches/raw/host.jsonl) · [Source and build digests](benchmarks/observer-supply-batches/builds.json)

## What changed

The release and control match outside documentation. The [candidate](https://github.com/kai987/Three-Kingdoms2-King-mainland/commit/17706b2cbd4d328a5786a067017c4d844dbce339) shares calculations while the scheduler prices a group of at least three fresh sources. Eligibility depends on the input width, the existing coordinated route path and seasonal forecasting. Groups with one or two sources use the scalar path. The direct enumerator used by independent channel observers also stays available.

1. Ordinary transfers, strategic granaries and regional purchases reuse the legal directions of each pair from the same policy book. Origins and destinations stay ordered. Each direction keeps its own access, river flow and return alternatives. The batch also shares physical capacity and stages. Each offer separately checks its own stock, personnel, reservations, deadline, affordability and load limit.
2. The quote for the same escort, outbound route, return route and risk mode is calculated once within the read. A new read builds a fresh batch. Neither a failed enumeration nor an actual debit leaves the batch attached to the next plan.
3. A single clear outcome across all relevant calendar slots permits exact composition of the same physical leg several times. The calculation includes the published ice trajectory, each fractional section and the overnight stop. It checks the actual start offset on the return. Snow, movement restrictions, changing forecast distributions and unproven intervals use the existing full projection. Partial journeys stay on their original path.
4. Integer shipment searches use one daily loss vector, retaining daily rounding and the carried remainder. Regional voyages with hazards retain the original risk adjustment. No new worker message, Rust operation, save field, rule switch or RNG draw is required.

The earlier [clear itinerary prototype](observer-coherent-supply-quotes.md) failed full-turn timing. This implementation shares work across channels in the same group, with a fallback for any unproven date. It does not assume a whole season, an entire round trip or every July route has uniform weather. The [Stage 5.1 transfer experiment](observer-dated-routing.md) had reduced bytes without reliable full-turn gains. There was no new evidence justifying another transfer boundary.

## How much work was removed

The first July command made 83 fresh group requests, covering 4,621 source-demand combinations. The 25 wide groups accounted for 4,237 combinations and 431 fresh offers. The other 58 groups produced nine. These counts precede page ranking and the reuse of prior offers. They cannot be added to the 1,910 offers in the July page replay.

| Operation | July wide A → B | July small A → B | All 20 commands A → B |
| --- | ---: | ---: | ---: |
| Legal direction checks | 2,134 → 1,154 | 190 → 190 | 17,598 → 11,428 |
| Physical capacity evaluations | 987 → 335 | 43 → 43 | 6,499 → 2,582 |
| Calls to the existing trip evaluator | 1,333 → 700 | 109 → 109 | 10,388 → 6,956 |
| Full seasonal projections | 1,206 → 137 | 198 → 222 | 12,635 → 8,290 |
| Stage decompositions | 6,631 → 2,193 | 596 → 621 | 43,797 → 15,772 |
| Load limit checks | 987 → 987 | 43 → 43 | 6,499 → 6,499 |
| Integer shipment searches | 514 → 514 | 14 → 14 | 2,664 → 2,664 |
| Regional source evaluations | 1,124 → 1,124 | 48 → 48 | 13,340 → 13,340 |
| Granary personnel checks | 1,039 → 1,039 | 37 → 37 | 12,150 → 12,150 |

A shared price still has to be obtained for each offer. The first three rows count calls to the corresponding existing calculations. Fewer full forecasts on wide groups left some later small groups with colder caches. The 24 extra small-group projections in July are included in the total of 359, down from 1,404. Across both builds, the first July command still made 38 route searches, ran 528 shipment searches and applied 1,832 daily loss vectors.

### Instrumented observations

| July group | A, three observations in ms | B, three observations in ms | Median A → B |
| --- | --- | --- | --- |
| Wide | 512.6, 297.9, 350.6 | 280.5, 258.4, 257.2 | 350.6 → 258.4 |
| Small | 51.2, 45.3, 53.7 | 59.5, 67.5, 52.5 | 51.2 → 59.5 |
| All fresh groups | 563.8, 343.2, 404.3 | 340.0, 325.9, 309.7 | 404.3 → 325.9 |

The first control observation was unusually high. All observations are included. This probe times the generator between yields. The separate owner profile measured 418.1 → 387.7 ms for all candidate pages in one July command. A third, exclusive phase profile measured transport at 471.4 → 423.0 ms for July and 524.7 → 555.8 ms for turn 721. These measurements overlap, include instrumentation and come from different launches. Only the uninstrumented paired series determines retention.

## Determinism and resource accounting

The fresh work trace matched every ordered candidate digest for 735 groups, including empty groups. Across 274 wide groups there were 2,293 new offers. The 461 smaller groups produced 64. The standard page replay separately checks ordering, rejections and alternatives. Every step matched the archived Stage 5.2 B receipts.

| Starting turn | Steps | Ordered actions | Pages | Offers | New city offers |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 5 | 510 | 29 | 15 | 0 |
| 181 | 5 | 533 | 112 | 383 | 241 |
| 721 | 5 | 534 | 257 | 2,564 | 991 |
| 736 | 5 | 523 | 271 | 3,984 | 1,125 |
| **Total** | **20** | **2,100** | **669** | **6,946** | **2,357** |

Both builds matched the ordered AI decision digests, RNG state and draw count, full save and canonical browser-view checksum at each step. July 736 retained 107 actions, 70 pages and 1,910 offers. The sequences cover related campaign states, so the results cannot establish frequencies across independent campaigns.

A separate [differential replay](benchmarks/observer-supply-batches/differential.py) used CPython with the native Rust library through the worker-style JSON interface. It checked every optimized forecast field against the scalar estimate, every shipment against gross and delivered amounts and each physical bottleneck against the original capacity function. [Per-turn counts](benchmarks/observer-supply-batches/differential.json) cover 9,208 forecasts inside the verified interval, 2,264 calendar fallbacks, 6,263 capacity checks, 3,390 shipments, 5,068 strict and 4,865 ordinary trip prices and 12,136 escort meal quotes. These are calls in a separate instrumented run, including cache hits.

### Problems found during testing

- A catalog-wide comparison caught an object identity collision in development when a temporary route was freed. The initial implementation returned 29 base days for a 30-day road. The batch now holds references to keys for its lifetime. The test checks both legal directions and the last eligible and first ineligible offsets. Other new cases check cold or frozen trips, overnight rounding, changed balances, shared personnel, small groups and interrupted pricing.
- The [first focused Python suite](benchmarks/observer-supply-batches/initial-python-failure.txt) exposed an outdated test double for granary repricing. The [test-only correction](https://github.com/kai987/Three-Kingdoms2-King-mainland/commit/20cecb71abb178fd0928b064dcc8ae3519ec4a37) checks that the scalar case receives no batch. No engine input changed between the measured revision and the CI revision.

[Local checks](benchmarks/observer-supply-batches/local-checks.txt) passed Cargo formatting, crate tests, WASM build verification, 47 evidence checks and 24,689 Rust/WASM reference vectors. The complete rerun of the focused suites covered 223 tests per backend, four skipped on Python and none on Rust. Five new tests cover the batch logic and fallback boundaries.

The [native campaign streams](benchmarks/observer-supply-batches/campaigns.json) matched the published controls for 720 continued turns and a 180-turn cold opening, including 27 reloads. Desktop and touch emulation matched on clean commands, three injected response failures and a compact restart. Each injected failure required one full read and advanced the simulation once.

## Memory

The prerequisite timing criteria failed, so the scheduled 100-turn memory comparison did not run. Peak memory acceptance remains unverified for this candidate.

## Delivery

[Full candidate CI](https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/49079817651) on [20cecb71](https://github.com/kai987/Three-Kingdoms2-King-mainland/commit/20cecb71abb178fd0928b064dcc8ae3519ec4a37) passed 34 jobs with 3 conditional skips. [Job records](benchmarks/observer-supply-batches/candidate-ci.json) preserve the individual results.

[Full retained-build CI](https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/49081463496) passed 34 jobs with 3 skips. [Static comparison](benchmarks/observer-supply-batches/retained.json) verifies the restored engine. The candidate remains reproducible at its own pinned revision.

The [control](https://github.com/kai987/Three-Kingdoms2-King-mainland/commit/43cb4163aa3b4833597bda072db7386123c2a29e) matched [main](https://github.com/kai987/Three-Kingdoms2-King-mainland/commit/99fcb7fe85ff42c923fa13a13cb8e755cbe6e925) outside documentation. Both 5,137-file exports were rebuilt from pinned revisions. Only Python and the two build metadata files differed between the measured exports. [SHA-256 manifest](benchmarks/observer-supply-batches/SHA256SUMS) covers the evidence directory. The input saves stay private. Delivery is limited to the development branch.
