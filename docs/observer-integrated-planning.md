# Stage 5.7 · Integrated strategic AI planning

**Keep the Stage 5.2 runtime on the development branch.** The [combined candidate](https://github.com/kai987/Three-Kingdoms2-King-mainland/commit/6861c8a1b094439158b51bc04e83fdbb6c2fade0) was fastest by restored median across all four checkpoints in the completed diagnostic comparison. July turn 736 fell from 1,305.2 to 1,245.1 ms (4.60%). D won seven of eight matched blocks. July missed the 1,200 ms stage target by about 45 ms. Reaching one second from that diagnostic median would require another 19.7% improvement. The 750, 850 and 1,250 ms targets for turns 1, 181 and 721 were met by D in these samples.

**The original screen stopped eligibility on host conditions.** Of 48 scheduled blocks, the first July restore block and the first opening window each exhausted five attempts. No independent confirmation was authorized by the [frozen protocol](benchmarks/observer-integrated-planning/protocol.md). The [original results](benchmarks/observer-integrated-planning/results.json) remain separate. For the seven originally qualifying July blocks, A measured 1,302.1 ms and D 1,246.0 ms per restored command, 21 samples each. All first attempts gave 1,318.0 and 1,265.6 ms respectively.

The [coverage procedure](benchmarks/observer-integrated-planning/diagnostic-coverage.md) locked the first failed block by hash and filled just those two missing blocks. Both passed on the first supplemental attempt with the original load limits. This brought coverage to 24 quiet restores and 20 consecutive commands per checkpoint per build. The [completed comparison](benchmarks/observer-integrated-planning/coverage.json) is evidence for a future independent check. A diagnostic entry of "none" under misses means those numerical checks passed on the pooled data. It does not reopen eligibility.

## What was tested

| Arm | Source | Change |
|---|---|---|
| A | [92969815](https://github.com/kai987/Three-Kingdoms2-King-mainland/commit/92969815d3ec4edc23df2b72f38124460ce71ac5) | Accepted runtime on the development branch |
| B | [af3a0a83](https://github.com/kai987/Three-Kingdoms2-King-mainland/commit/af3a0a8379d50ac302a40f089b108f9adc8de511) | Stage 5.5. Share directed quotes, escort and capacity inputs within a read, then recheck live affordability. |
| C | [20d81fb8](https://github.com/kai987/Three-Kingdoms2-King-mainland/commit/20d81fb816475a0b25546ca73c7f07768780547a) | Stage 5.6. Reuse city prices and forecasts after checking production, weather, commitments and current resources. |
| D | [6861c8a1](https://github.com/kai987/Three-Kingdoms2-King-mainland/commit/6861c8a1b094439158b51bc04e83fdbb6c2fade0) | Both changes plus an integration regression using an actual dispatch. |

The production changes touch disjoint files. The verifier checks their exact union and the archived Python bundle hashes for A, B and C. All four use the same runtime dependencies, browser UI and Rust/WASM binary. The simulation at the start of the study matched main at 1bf4e39b. The comparison excludes unrelated cloud and UI changes.

The 10-core M1 Pro ran Chromium 156.0.8078.4 with the same allocator and save hashes. Timing sessions ran serially after local builds, simulations, tracing and memory trials. Each timer included the production command through the UI update. Startup, restore and checksums ran outside the timer. Each block counterbalanced build order. CPU and load telemetry alone selected an attempt. The [raw records](benchmarks/observer-integrated-planning/raw/) include every attempt.

## Interpretation

- The supply and economic savings were partly redundant in July. Adding economic reuse to B reduced the restored median by about 5 ms. The median interaction across matched blocks was +49.6 ms. It measures non-additivity under these conditions and cannot identify its cause.
- Each five-turn July sequence took a median of 6,272.1 ms on A and 6,036.8 ms on D, a reduction of 3.75%. B had the fastest median sequence total. Turn 738 took 7.8 ms longer on D by marginal median, although D won three matched comparisons and lost the other by 60.1 ms. At 739, D was faster in all four comparisons. Four observations per position are too few to establish a repeatable cause for the 738 result.
- D reduced forecast rows across the 20-command audit from 34,310 to 6,504. July preparation took 314 AI rows plus 147 more for the four session view reports. The 147 rows were unchanged in every build. The counts are taken before lower-level numerical caching.
- Transport remained the largest instrumented July phase. Candidate enumeration inside it measured 514.6 ms on D. Selection after pricing took about 1 ms. The 70 pages still evaluated 1,910 offers. The 83 fresh groups produced 440 offers. Sharing reduced calls to the forecast API inside those groups from 3,335 to 2,176, while their full projections stayed at 1,404.
- The whole July command included 1,409 route and 391 meal cache misses. The separate native check found no identical conservative route and meal inputs computed on both paths within any of these five turns. Combining just those cache keys has no demonstrated payoff here. The 73 Python-to-WASM calls including serialization measured about 43 ms on D. The larger opportunity is reducing work inside candidate enumeration while retaining ordering, live resource checks and full candidate coverage.
- Timing instrumentation changes absolute costs. View, garbage collection, bridge and function measurements provide context. The profiler counts forecast copies, heap capacity and collected objects. It does not capture the size or lifetime of every allocation.

## Full browser turns

The original screen accepted 46 of 48 blocks. The diagnostic comparison has 48 blocks and 704 quiet commands. All 1088 commands from 296 sessions were checked, including repeated blocks. These measurements are diagnostic.

Median latency in milliseconds from issuing the command until the interface update. Restores start from identical save bytes. The window rows pool individual commands over five consecutive turns.

| Checkpoint | A | B | C | D | n per arm | D vs A |
|---|---:|---:|---:|---:|---:|---:|
| restore 736 | 1,305.2 | 1,250.1 | 1,262.7 | 1,245.1 | 24 | -4.60% |
| restore 721 | 1,220.0 | 1,182.1 | 1,175.1 | 1,147.5 | 24 | -5.94% |
| restore 181 | 854.8 | 856.4 | 827.9 | 813.1 | 24 | -4.88% |
| restore 1 | 768.6 | 766.6 | 726.7 | 726.6 | 24 | -5.46% |
| window 736 | 1,214.1 | 1,229.2 | 1,190.8 | 1,178.5 | 20 | -2.93% |
| window 721 | 1,289.6 | 1,281.8 | 1,258.0 | 1,243.1 | 20 | -3.60% |
| window 181 | 911.9 | 884.1 | 841.5 | 829.1 | 20 | -9.09% |
| window 1 | 645.1 | 652.4 | 617.8 | 620.8 | 20 | -3.77% |

### July 736 restores

| Build | Median | Mean | P95 | Max | Wins | Diagnostic misses |
|---|---:|---:|---:|---:|---:|---:|
| A | 1,305.2 | 1,318.7 | 1,415.6 | 1,454.6 | - | control |
| B | 1,250.1 | 1,264.1 | 1,388.9 | 1,410.9 | 8/8 | none |
| C | 1,262.7 | 1,262.0 | 1,358.4 | 1,369.9 | 7/8 | none |
| D | 1,245.1 | 1,256.8 | 1,344.5 | 1,373.7 | 7/8 | none |

First attempts and interaction. Negative interaction means more time saved than the sum of the separate changes. Each interaction uses matched block medians in the order D − B − C + A. Values are milliseconds.

| Turn | First A | First B | First C | First D | Quiet interaction |
|---|---:|---:|---:|---:|---:|
| 736 | 1,318.0 | 1,269.6 | 1,277.6 | 1,265.6 | +49.6 |
| 721 | 1,220.0 | 1,182.1 | 1,186.9 | 1,147.5 | +16.3 |
| 181 | 854.8 | 856.4 | 827.9 | 813.1 | -16.7 |
| 1 | 764.2 | 766.2 | 731.3 | 734.5 | -2.5 |

### Consecutive July commands

| Turn | A | B | C | D | D wins out of 4 |
|---|---:|---:|---:|---:|---:|
| 736 | 1,374.3 | 1,284.6 | 1,326.3 | 1,312.4 | 4 |
| 737 | 1,203.4 | 1,141.1 | 1,140.5 | 1,153.4 | 4 |
| 738 | 1,170.7 | 1,205.5 | 1,167.2 | 1,178.5 | 3 |
| 739 | 1,382.5 | 1,300.9 | 1,316.7 | 1,307.5 | 4 |
| 740 | 1,129.4 | 1,084.5 | 1,076.9 | 1,085.0 | 3 |
| Session total | 6,272.1 | 6,008.8 | 6,028.8 | 6,036.8 | 3 |

### Host controls

Preflight and session telemetry for the matched diagnostic samples. The idle columns are system-wide percentages. Load is the peak one-minute load observed within each session.

| Build | Sessions | Min preflight idle | Min session idle | Median idle | Median load | Max load |
|---|---:|---:|---:|---:|---:|---:|
| A | 48 | 75.43 | 65.76 | 74.71 | 4.43 | 9.04 |
| B | 48 | 60.30 | 63.55 | 75.36 | 4.38 | 8.30 |
| C | 48 | 73.85 | 62.86 | 75.84 | 4.16 | 9.57 |
| D | 48 | 74.11 | 64.66 | 75.48 | 4.39 | 8.30 |

## Where time went

Three independent instrumented workers per build started at 736. Each continued through 740. Values are medians within a build and turn. These probes add overhead. Nested function, GC and bridge times overlap. Do not add them to the phase times or substitute them for full browser latency.

| July 736 | A | B | C | D |
|---|---:|---:|---:|---:|
| Transport scheduling (ms) | 722.2 | 678.2 | 719.0 | 666.8 |
| Economic planning (ms) | 218.9 | 227.8 | 152.4 | 152.9 |
| Other strategic AI (ms) | 158.5 | 158.8 | 157.4 | 154.5 |
| Validation (ms) | 108.8 | 114.0 | 109.1 | 107.0 |
| View construction (ms) | 154.8 | 153.3 | 150.7 | 142.0 |
| Candidate enumeration (ms) | 569.0 | 522.8 | 568.7 | 514.6 |
| Allocation selection (ms) | 1.0 | 1.0 | 1.1 | 1.0 |
| Offer cache refresh (ms) | 9.1 | 9.9 | 9.9 | 10.2 |
| Seasonal projection (ms) | 64.9 | 59.6 | 59.1 | 64.6 |
| Economic signature checks (ms) | 0.0 | 0.0 | 11.4 | 11.2 |
| Forecast copies (ms) | 9.2 | 8.7 | 9.7 | 9.5 |
| GC overlap (ms) | 39.8 | 43.8 | 40.6 | 34.0 |
| Python through WASM (ms) | 44.4 | 44.7 | 42.3 | 43.4 |
| Python JSON (ms) | 19.0 | 19.0 | 18.3 | 18.7 |
| JS encode, buffer copy and decode (ms) | 2.3 | 2.4 | 1.9 | 2.0 |
| WASM call (ms) | 15.0 | 15.2 | 15.0 | 14.4 |
| Bridge calls | 73 | 73 | 73 | 73 |
| Request bytes | 199,858 | 199,858 | 199,858 | 199,858 |
| Reply bytes | 945,102 | 945,102 | 945,102 | 945,102 |
| Full dependency checks | 0 | 0 | 1,660 | 1,660 |
| AI forecast rows | 1,660 | 1,660 | 314 | 314 |
| Additional view rows | 147 | 147 | 147 | 147 |
| Supply batches | 0 | 25 | 0 | 25 |
| Sum of lane counts before refresh | 19,409 | 19,409 | 19,409 | 19,409 |
| Lanes invalidated at refresh | 1,635 | 1,635 | 1,635 | 1,635 |
| Route misses | 1,409 | 1,409 | 1,409 | 1,409 |
| Route hits | 0 | 0 | 0 | 0 |
| Meal misses | 391 | 391 | 391 | 391 |
| Meal hits | 371 | 371 | 371 | 371 |
| Same full key missed in both | 0 | 0 | 0 | 0 |

July sequence, A → D. Projection counts include all callers, including meal profiles. The offer count includes the full ordered page stream.

| Turn | Offers | Transport ms | Economy ms | Enumeration ms | GC ms | Projections |
|---|---:|---:|---:|---:|---:|---:|
| 736 | 1910 | 722.2 → 666.8 | 218.9 → 152.9 | 569.0 → 514.6 | 39.8 → 34.0 | 1800 |
| 737 | 605 | 409.2 → 370.8 | 262.3 → 177.8 | 335.9 → 298.5 | 55.0 → 50.2 | 1409 |
| 738 | 560 | 483.5 → 466.6 | 245.8 → 163.0 | 381.6 → 365.0 | 59.3 → 52.2 | 1545 |
| 739 | 806 | 643.6 → 602.2 | 241.8 → 174.8 | 506.4 → 461.3 | 60.2 → 51.6 | 1567 |
| 740 | 103 | 302.6 → 301.0 | 245.9 → 163.3 | 258.5 → 258.2 | 0.3 → 77.2 | 1317 |

## Memory over 100 turns

One serial browser run per arm in A, D, C, B order. Peak command RSS covers the browser process tree. Heap is Pyodide high-water capacity. Memory pass limits use ratios of 1.10 and 1.20 respectively. A single measurement does not establish a permanent change in memory use.

| Build | Command RSS MiB | vs A | Heap MiB | vs A | Passed |
|---|---:|---:|---:|---:|---:|
| A | 2206.0 | 1.000 | 268.6 | 1.000 | True |
| B | 2155.2 | 0.977 | 281.1 | 1.046 | True |
| C | 2180.4 | 0.988 | 281.1 | 1.046 | True |
| D | 2170.0 | 0.984 | 281.1 | 1.046 | True |

## Correctness and delivery

- The [four-build parity audit](benchmarks/observer-integrated-planning/parity.json) matched all 2,100 ordered AI entries, RNG states and draw counts, saves, full browser views, 669 supply pages, 6,946 offer evaluations, 735 groups and 2,357 fresh offers against the archived control. Every build also matched the desktop and emulated touch recovery checks.
- The [economic shadow](benchmarks/observer-integrated-planning/shadow.json) repriced all 1,345 plans on the same live state, covering 45,272 city entries and 1,374 observations of held commitments. The [scalar supply checks](benchmarks/observer-integrated-planning/differential.json) included 274 batches and 3,390 shipment comparisons. The [integration regression](https://github.com/kai987/Three-Kingdoms2-King-mainland/blob/6861c8a1b094439158b51bc04e83fdbb6c2fade0/tests/test_remake_economic_dependencies.py) checks actual grain and command-book debits, refreshes the two changed endpoints, compares offers and rejection records to a fresh search, and verifies that the escort cannot be spent again.
- All four [campaign comparisons](benchmarks/observer-integrated-planning/campaigns.json) matched the 720-turn continuation and the 180-turn opening byte for byte, with 27 reloads per build. The [memory checks](benchmarks/observer-integrated-planning/memory.json) produced the same final checksum after 100 commands, three compact reloads, a scenario change and a return to the saved campaign.
- [Local D checks](benchmarks/observer-integrated-planning/local-D.txt) included 274 tests per backend, four Python skips, no Rust skips, 47 evidence tests, Rust formatting and 18 crate tests, reproducible WASM and 24,689 reference vectors.

| Revision | Commit | Full CI | Passed | Skipped |
|---|---|---|---:|---:|
| Integrated candidate | [6861c8a1](https://github.com/kai987/Three-Kingdoms2-King-mainland/commit/6861c8a1b094439158b51bc04e83fdbb6c2fade0) | [Run 49136238366](https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/49136238366) | 34 | 3 |
| Retained runtime | [916fb368](https://github.com/kai987/Three-Kingdoms2-King-mainland/commit/916fb368acc6858a6917bc0eb4925b33304d7a4c) | [Run 49145248371](https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/49145248371) | 34 | 3 |

The full workflows conditionally skip the docs-only, offline-only and scoped jobs. Individual links are in [D CI](benchmarks/observer-integrated-planning/ci-D.json) and [retained CI](benchmarks/observer-integrated-planning/ci-final.json). The [retained export](benchmarks/observer-integrated-planning/retained.json) matched A across 5,137 files except the two build identity records. The final evidence commit only adds study records. No PR or deployment.

[Reproduce](benchmarks/observer-integrated-planning/REPRODUCE.md) · [Profiles](benchmarks/observer-integrated-planning/attribution.json) · [Exports](benchmarks/observer-integrated-planning/exports.json) · [SHA-256](benchmarks/observer-integrated-planning/SHA256SUMS)
