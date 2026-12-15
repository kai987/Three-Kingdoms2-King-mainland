# Stage 6.3 · Shared strategic planning

**Keep the candidate on the development branch.** In fresh confirmation, July turn 736 took a median **1,155.50 ms**, down from **1,234.90 ms**. It won all eight pairs. The P95 fell from 1,289.10 to 1,195.00 ms. That saves 79.40 ms at the median (6.43%) and leaves another 155.50 ms to reach one second.

The initial comparison reached 1,122.90 ms, below the 1,130 ms milestone. Confirmation missed that milestone by 25.50 ms. Both runs passed the [predeclared retention criteria](benchmarks/observer-planning-63/protocol.md). Neither establishes a sub-second July turn.

All four restored medians and all four consecutive-turn medians improved. For turns 736–740 the median five-turn total fell by 485.65 ms (8.32%). Each of the five individual positions improved. The pooled median of 1,031.20 ms mixes five different turns, so it should not be used as a turn 736 result.

Peak process memory rose from 2,069.78 to 2,163.45 MiB (+4.53%) in one 100-command run per build. Pyodide high-water capacity grew by 64 KiB. The end checksums matched across three compact reloads and a scenario change and return. The 720-turn and 180-turn campaign streams also matched the archive through 27 reloads. These checks cover four specific saves and one machine. They do not guarantee the same performance on another device or an unrelated campaign.

## Measurement limits

The test used Chromium 156.0.8078.4 on the same ten-core M1 Pro. Each paired block ran one build at a time in separate browser processes. It timed the complete observer command, including the worker, data transfer and UI completion. Boot, loading the input and subsequent checks were outside the timer. The independent workload and profile runs supplied no latency samples.

Of 66 attempted pairs, 56 qualified. The other 10 pairs (84 commands) remain available with their telemetry. The test waited when preflight load was high and retried only on the predeclared host criteria. It kept 432 initial commands and 48 confirmation commands. The tables below also report the first attempts. A win compares the median within each matched pair.

## What changed

The [frozen comparison](benchmarks/observer-planning-63/protocol.md) starts with H, the released Stage 6.1 simulation at development commit [6cd1b7c9](https://github.com/kai987/Three-Kingdoms2-King-mainland/commit/6cd1b7c996cf9677efc7b2cb163f22d156462782). The source and crates match main at 5d6aa17d. The Stage 6.2 trial is excluded. [K](https://github.com/kai987/Three-Kingdoms2-King-mainland/commit/29e56a467ff54fb71e4fd0b5e88fbee0c925ad66) changes how the Python planner prepares data while keeping the same compiled core and browser runtime.

* The economic planner reads the owner's convoys and marching officers during the budget scan. An outbound quantity is priced once within the plan. Current delivery risk, dates and holds are read again on the next decision.
* A base city price is borrowed inside the planner. A mutable result takes a private copy before enrichment or takes a copy of the prior complete row. Forecasts use slots and private lists and dictionaries. Only cities with actual risk or conditional receipts get those details attached.
* Recruitment and end-of-turn allocation each use a fresh roster of available, paid officials. Transfers, appointments and dispatches separate those reads. Troop counts, resources and command books remain live.
* Physical route quotes can be shared across filtered graphs for the same catalog leg, direction and month. Graph membership, travel conditions and permissions remain separate. Ice-free observations expire at the end of a quotation pass. Quoted river geometry remains detached from catalog data.

The trial reuses selected personnel and directed route changes from [7784b802](https://github.com/kai987/Three-Kingdoms2-King-mainland/commit/7784b802) alongside the new budget changes. The benchmark measures this combination. It cannot attribute milliseconds to any one change.

## Decision and state checks

July 736 priced 1,910 offers and processed 2,964 city entries in 78 plans in both builds. The number of fresh numerical forecast rows stayed at 314. The candidate reduced roster scans by 607 and dictionary copies directly inside budget and plan functions by 2,650. Some work increased. The planner called dictionary lookups 4,074 more times and checked individual officer eligibility 1,173 more times, while simulation-wide dictionary lookups fell by 105,155.

Across four five-turn browser replays, all 2,100 ordered AI entries, random states and draw counts, save checksums, browser-view checksums, 669 pages, 6,946 offers and ordered rejections matched. The 735 fresh groups produced the same 2,357 offers. A separate read rebuilt 1,345 plans covering 45,272 city rows with fresh calculations, including 1,374 commitments. The candidate shared each of these base rows internally and returned private results. Tests mutate those results, change escorts and troop movements, change route filters, change ice on the same tick and retry planning after a partially completed order. Desktop and touch recovery matched the control.

[Parity and counts](benchmarks/observer-planning-63/parity.json) · [Fresh plan digests](benchmarks/observer-planning-63/shadow.json) · [Local tests](benchmarks/observer-planning-63/local-K.txt) · [Long campaigns](benchmarks/observer-planning-63/campaigns.json) · [Memory](benchmarks/observer-planning-63/memory.json)

## Complete browser turns

564 timed commands across 132 completed browser sessions, including attempts excluded by the load limits. Times are in milliseconds. A restore starts each command from the same save. A window runs five consecutive commands from that checkpoint.

### Screen

48 of 48 pairs qualified, covering 432 commands. The first-attempt columns include complete first attempts even when host load disqualified the pair.

| Turn | n per build | H median | K median | Change | First H | First K |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Restore 1 | 24 | 755.15 | 719.65 | -4.70% | 755.15 | 719.65 |
| Restore 181 | 24 | 836.80 | 780.55 | -6.72% | 836.80 | 786.55 |
| Restore 721 | 24 | 1,181.25 | 1,086.45 | -8.03% | 1,187.10 | 1,117.50 |
| Restore 736 | 24 | 1,213.45 | 1,122.90 | -7.46% | 1,213.45 | 1,122.90 |
| Window 1 | 30 | 644.40 | 615.75 | -4.45% | 644.40 | 615.75 |
| Window 181 | 30 | 884.55 | 836.75 | -5.40% | 884.55 | 836.75 |
| Window 721 | 30 | 1,272.80 | 1,215.20 | -4.53% | 1,272.80 | 1,215.20 |
| Window 736 | 30 | 1,125.85 | 1,031.20 | -8.41% | 1,127.70 | 1,019.65 |

| July 736 | Median | Mean | P95 | Maximum | Pairs won vs H |
| --- | ---: | ---: | ---: | ---: | ---: |
| H | 1,213.45 | 1,207.80 | 1,307.70 | 1,321.70 | — |
| K | 1,122.90 | 1,122.17 | 1,191.70 | 1,222.70 | 6/6 |

| July sequence | H median | K median | Change |
| --- | ---: | ---: | ---: |
| 736 | 1,241.00 | 1,157.55 | -6.72% |
| 737 | 1,118.70 | 1,016.85 | -9.10% |
| 738 | 1,086.15 | 992.20 | -8.65% |
| 739 | 1,314.20 | 1,207.40 | -8.13% |
| 740 | 1,064.40 | 943.90 | -11.32% |
| Five-turn total | 5,835.60 | 5,349.95 | -8.32% |

| Build | Sessions | Min preflight idle % | Min idle % | Median idle % | Median load | Peak load |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| H | 48 | 51.58 | 49.11 | 66.92 | 6.39 | 11.26 |
| K | 48 | 65.32 | 47.12 | 65.95 | 6.70 | 11.26 |

### Fresh July confirmation

8 of 8 pairs qualified, covering 48 commands. The first-attempt columns include complete first attempts even when host load disqualified the pair.

| Turn | n per build | H median | K median | Change | First H | First K |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Confirm 736 | 24 | 1,234.90 | 1,155.50 | -6.43% | 1,234.90 | 1,155.50 |

| July 736 | Median | Mean | P95 | Maximum | Pairs won vs H |
| --- | ---: | ---: | ---: | ---: | ---: |
| H | 1,234.90 | 1,226.25 | 1,289.10 | 1,315.10 | — |
| K | 1,155.50 | 1,145.58 | 1,195.00 | 1,197.50 | 8/8 |

| Build | Sessions | Min preflight idle % | Min idle % | Median idle % | Median load | Peak load |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| H | 8 | 74.85 | 69.02 | 70.05 | 5.73 | 6.36 |
| K | 8 | 81.11 | 64.62 | 69.67 | 5.82 | 6.36 |

## Separate diagnostics

Untimed native replay counts. Dictionary rows count direct Python calls from simulation modules. Plan copies count dictionary copies from the budget and plan functions only. A borrowed base row is private before the result leaves the planner.

| Planning operation | July H | July K | 20 turns H | 20 turns K |
| --- | ---: | ---: | ---: | ---: |
| `plans` | 78 | 78 | 1345 | 1345 |
| `priced_rows` | 2964 | 2964 | 45272 | 45272 |
| `borrowed_rows` | 0 | 2964 | 0 | 45272 |
| `private_rows` | 2964 | 2964 | 45272 | 45272 |
| `plan_copies` | 5928 | 3278 | 90544 | 51776 |
| `dict_copies` | 46296 | 40432 | 749263 | 659995 |
| `dict_lookups` | 862992 | 757837 | 14052235 | 12384801 |
| `plan_lookups` | 32609 | 36683 | 509003 | 580881 |
| `eligibility_checks` | 12631 | 13804 | 184982 | 195508 |
| `roster_scans` | 632 | 25 | 15332 | 435 |
| `official_checks` | 623 | 0 | 15206 | 0 |
| `governor_checks` | 13037 | 1757 | 213472 | 48825 |
| `generated_ref_checks` | 31871 | 22396 | 461249 | 308588 |
| `city_defaults` | 2100 | 0 | 39713 | 0 |
| `march_reads` | 2195 | 899 | 45119 | 19666 |
| `base_leg_quotes` | 2140 | 1744 | 33790 | 32074 |
| `normalization_calls` | 52177 | 27266 | 893231 | 504030 |

| Operation | July H | July K | 20 turns H | 20 turns K |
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

| Work | July H | July K | 20 turns H | 20 turns K |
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

| Worker measurement in ms | H | K |
| --- | ---: | ---: |
| AI queue | 24.20 | 23.00 |
| arrivals | 102.90 | 99.80 |
| convoy movement | 15.10 | 14.10 |
| diplomacy | 13.80 | 12.20 |
| domestic orders | 61.50 | 36.30 |
| economic planning | 163.80 | 138.00 |
| faction settlement | 63.80 | 33.50 |
| military provisioning | 70.90 | 74.40 |
| offensive planning | 18.60 | 17.10 |
| other Python | 32.10 | 28.50 |
| other strategic AI | 163.10 | 143.80 |
| reinforcement | 14.40 | 12.40 |
| response encoding | 52.50 | 52.40 |
| transaction snapshot | 25.40 | 24.40 |
| transport scheduling | 531.70 | 477.30 |
| validation | 110.00 | 103.40 |
| view construction | 110.40 | 107.40 |
| view packing | 3.60 | 3.80 |
| enumeration_ms | 384.30 | 348.10 |
| abi_total_ms | 45.80 | 41.40 |
| copy_ms | 10.00 | 6.70 |

One 100-command memory run per build with three reloads and a scenario switch and return. Values in MiB.

| Build | Peak command RSS | Pyodide high water | End capacity | Checks |
| --- | ---: | ---: | ---: | ---: |
| H | 2,069.78 | 281.06 | 281.06 | Pass |
| K | 2,163.45 | 281.12 | 281.12 | Pass |

## Test coverage and build identity

* The local Python run passed 460 tests and skipped five. The same suites passed all 465 tests through Rust. The 47 separate evidence tests passed, along with Rust formatting, 18 crate tests, a reproducible WASM build and 24,689 Python reference vectors. An early ice test had no matching river segment in its fixture. It now exercises an actual river in the 184 campaign on both backends.
* Rebuilding the technical revision matched the tested candidate across 5,137 exported files except for the two build identity records. The Python package, WASM, engine data and browser implementation matched byte for byte.

## Verification and delivery

Both technical revisions went through full verification on the development branch. The evidence-only commit adds the report, raw observations and checksums. This study has no PR or production deployment.

| Build | Revision | Workflow | Passed | Skipped |
| --- | --- | --- | ---: | ---: |
| Planning candidate | [29e56a46](https://github.com/kai987/Three-Kingdoms2-King-mainland/commit/29e56a467ff54fb71e4fd0b5e88fbee0c925ad66) | [Run 49513780992](https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/49513780992) | 34 | 3 |
| Retained runtime | [dc9d595a](https://github.com/kai987/Three-Kingdoms2-King-mainland/commit/dc9d595a4f4e4f74360cc1c13c2ba15ad3cb7354) | [Run 49527296945](https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/49527296945) | 34 | 3 |

[Reproduction](benchmarks/observer-planning-63/REPRODUCE.md) · [Inputs and commits](benchmarks/observer-planning-63/revisions.json) · [Build hashes](benchmarks/observer-planning-63/exports.json) · [Retained export](benchmarks/observer-planning-63/retained.json) · [Results and gates](benchmarks/observer-planning-63/results.json) · [All sessions](benchmarks/observer-planning-63/raw/sessions.jsonl) · [SHA-256 manifest](benchmarks/observer-planning-63/SHA256SUMS)
