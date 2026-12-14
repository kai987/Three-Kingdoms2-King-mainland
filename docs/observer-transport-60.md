# Stage 6.0 · Transport scheduling and fresh supply enumeration

**July turn 736 fell from 1,312.15 to 1,278.30 ms in the separate controlled benchmark.** The candidate won all six July pairs but missed the one-second goal. The median five-turn total improved by 181.00 ms. Turn 721 took 17.00 ms longer on restore. The benchmark ran after the original stop decision and does not change it.

**Runtime decision — keep E.** G passed the correctness checks and reduced the work required to price fresh supply. The scored timing preflight expired before launching a browser. The maximum idle CPU across 3,589 two-second checks was 13.09%, below the required 40%. Zero timed turns qualified in the original screen. The [predeclared stop rule](benchmarks/observer-transport-60/protocol.md) prevents adoption and a July confirmation. The retained build at [a2a6e0ac](https://github.com/kai987/Three-Kingdoms2-King-mainland/commit/a2a6e0ac8a61f1d6164e672e157a61054aa96ef8) matches E across all 5,137 exported files except the two build identity records.

July pricing required 151 full seasonal projections instead of 359, a 57.9% reduction. Small repricings accounted for the full reduction, going from 222 to 14. Cargo-loss profiles fell from 573 to 209, and the whole command scanned reverse shipments 27 times instead of 110. All 1,492 regional meal quotes still ran. During calm travel only the cumulative meal charge was needed, so those quotes could avoid constructing intermediate budgets.

Across 20 turns full projections fell from 8,260 to 7,883 (4.6%). The large July reduction does not generalize to every season. The separate instrumented July worker profile measured transport scheduling at 696.1 ms for E and 665.2 ms for G. Its nested fresh enumeration component measured 514.0 and 484.0 ms. These observations include instrumentation and cannot establish a full-turn latency improvement.

## Controlled full-turn diagnostic

After the retained export had been verified, the [separate diagnostic](benchmarks/observer-transport-60/diagnostic60.py) waited for one minute of quiet. It used the same build IDs, four inputs, paired order, full browser boundary, load checks and retry limits. All 48 pairs qualified, with 24 restores and 30 consecutive turns per build per checkpoint. All 528 completed commands passed checksum verification. Of these, 432 commands in 96 sessions met the load rules. The other 20 sessions were excluded on telemetry alone. The log preserves them. This comparison has no winner-selection or confirmation step.

Each row shows milliseconds. The first-attempt columns include original complete pairs before any load exclusions. Each win compares paired session medians.

| Checkpoint | Control E | Candidate G | Change | G wins | First E | First G |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Restore 1 | 755.55 | 756.25 | +0.09% | 2/6 | 755.55 | 756.25 |
| Restore 181 | 880.40 | 866.60 | -1.57% | 4/6 | 879.20 | 866.60 |
| Restore 721 | 1,200.30 | 1,217.30 | +1.42% | 1/6 | 1,200.30 | 1,217.30 |
| Restore 736 | 1,312.15 | 1,278.30 | -2.58% | 6/6 | 1,314.40 | 1,280.05 |
| Window 1 | 671.20 | 671.80 | +0.09% | 3/6 | 674.30 | 667.95 |
| Window 181 | 946.90 | 941.95 | -0.52% | 4/6 | 946.90 | 941.95 |
| Window 721 | 1,329.20 | 1,319.25 | -0.75% | 5/6 | 1,339.65 | 1,322.05 |
| Window 736 | 1,229.40 | 1,183.30 | -3.75% | 6/6 | 1,242.10 | 1,210.90 |

Window medians above pool all individual commands. Below are the medians of five-turn totals and the individual July positions. A median of totals can differ from a sum of medians.

| Sequence | E (ms) | G (ms) | Change |
| --- | ---: | ---: | ---: |
| 1–5 | 3,368.55 | 3,360.00 | -0.25% |
| 181–185 | 4,724.30 | 4,682.60 | -0.88% |
| 721–725 | 6,750.80 | 6,700.60 | -0.74% |
| 736–740 | 6,329.25 | 6,148.25 | -2.86% |
| Turn 736 | 1,364.35 | 1,307.70 | -4.15% |
| Turn 737 | 1,222.75 | 1,183.30 | -3.23% |
| Turn 738 | 1,180.35 | 1,143.60 | -3.11% |
| Turn 739 | 1,414.00 | 1,370.20 | -3.10% |
| Turn 740 | 1,145.80 | 1,142.20 | -0.31% |

July restore P95 improved from 1,414.30 to 1,337.10 ms. Pooled July window P95 rose from 1,415.50 to 1,430.20 ms. The +0.70 ms change on turn 1 was small. All four five-turn totals fell, with the largest saving on the July sequence. These are paired local observations. Background activity varied during collection, so compare only within the measured pairs.

| Build | Lowest preflight idle | Lowest session idle | Median session idle | Peak one-minute load |
| --- | ---: | ---: | ---: | ---: |
| E | 41.03% | 26.28% | 32.70% | 11.78 |
| G | 40.25% | 25.65% | 32.65% | 10.72 |

[Diagnostic results](benchmarks/observer-transport-60/postdecision.json) · [All 116 sessions](benchmarks/observer-transport-60/raw/postdecision.jsonl) · [Original preflight](benchmarks/observer-transport-60/raw/sessions.jsonl)

## Scope and controls

[Control E](https://github.com/kai987/Three-Kingdoms2-King-mainland/commit/ec164ee4fbf0b6ffbe96b2cf34e05a6217f22fa0) is the accepted development runtime at Stage 5.9 close. [Candidate G](https://github.com/kai987/Three-Kingdoms2-King-mainland/commit/b31355ec957a6e02709102df31e1d77434c443b1) changes the transport scheduler, its supply calculations and regression tests. Both builds use the same saves, allocator, WASM and Chromium 156.0.8078.4. The [protocol](benchmarks/observer-transport-60/protocol.md) fixed the comparison and decision criteria before measuring G. The earlier Stage 5.9 prototype is excluded.

* The existing route book owns the reusable physical data. Small groups repricing one or two sources can reuse the same route stages, dated forecasts, clear-weather bounds, capacity profiles and loss weights as larger groups. A new turn, changed calendar or weather, active roads, ownership, transit permission, mode policy or grain scale replaces the book. The book expires with the AI phase. Every departure offset is checked, including a delayed return. Uncertified periods use the full seasonal model.
* Each pricing group keeps its own trip quotes and rechecks escort availability, actual troops, free capacity, commitments, stock, money, demand and command books. For calm regional routes, the trip and port wait consume one cumulative rounded amount. The remaining strength and current ration scale determine the bill. Seasonal disruptions retain the full calculation.
* Fresh comparisons use the existing plan-level index of reverse deliveries and pending procurement orders. A new plan or dirty endpoint refreshes it. Failed compound actions discard the cached resource rows. Eviction from the bounded receipt history can reopen a previously blocked lane. Actual purchases and departures still perform their own legality checks.
* Each newly quoted lane stores the first-seen sequence and number of rejections per reason. Later pages combine these in source order, with cached lanes before repriced ones. The scheduler still orders and compares every resulting offer.

## Behavioral evidence

The [20-turn audit](benchmarks/observer-transport-60/parity.json) compares both builds with the archived E control on each of the four inputs. It matches ordered digests of all 2,100 AI entries, decisions, RNG states and draw counts, saves, browser views, 669 supply pages, 6,946 offers, 735 groups of fresh lanes, 2,357 fresh offers and the sequence and multiplicity of rejection reasons. The July opening turn still includes 1,910 offers. All 1,345 economic plans covering 45,272 city rows matched. Both desktop and touch recovery exercises passed.

The [scalar comparison](benchmarks/observer-transport-60/differential.json) independently checked 10,388 trip prices, 12,778 regional meals, 6,499 capacity profiles, 3,511 shipments and 20,694 outlooks on G. The [forecast audit](benchmarks/observer-transport-60/raw/reference-G.json) compared 5,715 certified prices with both full forecast weightings, including 2,286 delayed departure checks. The 1,347 fallbacks delegated to ordinary forecasts.

The 720-turn continuation and 180-turn opening matched byte for byte through [27 reloads](benchmarks/observer-transport-60/campaigns.json). Each local backend ran 379 tests. Python skipped five and Rust skipped none. All 47 evidence tests, Rust checks and 24,689 WASM reference vectors passed. See the [local results](benchmarks/observer-transport-60/local-G.txt) and [preflight corrections](benchmarks/observer-transport-60/preflight.md).

## Separate diagnostics

Counts from separate supply replays. The turn rows include all callers. Other rows count work inside fresh offer groups. No counters ran in the latency sessions.

| Work | July E | July G | 20 turns E | 20 turns G |
| --- | ---: | ---: | ---: | ---: |
| `wide_calls` | 25 | 25 | 274 | 274 |
| `small_calls` | 58 | 58 | 461 | 461 |
| `batches` | 25 | 83 | 274 | 735 |
| `projection` | 359 | 151 | 8260 | 7883 |
| `small_projection` | 222 | 14 | 606 | 229 |
| `certificate_prices` | 1135 | 919 | 4924 | 3791 |
| `safe_options` | 1344 | 1296 | 11428 | 11162 |
| `physical` | 378 | 225 | 2582 | 1565 |
| `loss_profiles` | 573 | 209 | 2248 | 1440 |
| `meal` | 1492 | 1492 | 12778 | 12778 |
| `ration_budget` | 1492 | 0 | 12778 | 6910 |
| `turn_receipt_scan` | 110 | 27 | 1031 | 296 |
| `turn_conflicts` | 117 | 2 | 559 | 4 |
| `reason_maps` | 4611 | 4611 | 49054 | 49054 |
| `granary_sources` | 1175 | 1175 | 13222 | 13222 |
| `market_sources` | 1172 | 1172 | 13340 | 13340 |
| `offers_local` | 10 | 10 | 101 | 101 |
| `offers_ordinary` | 90 | 90 | 587 | 587 |
| `offers_granary` | 251 | 251 | 1202 | 1202 |
| `offers_regional` | 89 | 89 | 467 | 467 |

The worker profile uses three separate restores. These medians include profiling overhead. Selected phases and nested costs overlap.

| Worker measurement in ms | E | G |
| --- | ---: | ---: |
| AI queue | 32.60 | 27.90 |
| arrivals | 122.60 | 127.00 |
| convoy movement | 18.50 | 18.10 |
| diplomacy | 16.10 | 16.60 |
| domestic orders | 77.20 | 76.10 |
| economic planning | 185.60 | 183.70 |
| faction settlement | 70.40 | 71.40 |
| military provisioning | 82.10 | 86.10 |
| offensive planning | 21.00 | 21.20 |
| other Python | 37.50 | 38.70 |
| other strategic AI | 188.70 | 186.70 |
| reinforcement | 16.40 | 16.90 |
| response encoding | 58.80 | 63.00 |
| transaction snapshot | 31.10 | 29.80 |
| transport scheduling | 696.10 | 665.20 |
| validation | 123.70 | 128.70 |
| view construction | 126.00 | 128.80 |
| view packing | 4.30 | 4.20 |
| enumeration_ms | 514.00 | 484.00 |
| abi_total_ms | 55.70 | 52.60 |
| copy_ms | 11.20 | 11.30 |

One 100-command memory run per build with three reloads and a scenario switch and return. Values in MiB.

| Build | Peak command RSS | Pyodide high water | End capacity | Checks |
| --- | ---: | ---: | ---: | ---: |
| E | 2,008.66 | 281.06 | 281.06 | Pass |
| G | 1,736.36 | 281.06 | 281.06 | Pass |

## Verification and delivery

Both technical revisions went through full verification on the development branch. The evidence-only commit adds the report, raw observations and checksums. This study has no PR or production deployment.

| Build | Revision | Workflow | Passed | Skipped |
| --- | --- | --- | ---: | ---: |
| Transport candidate | [b31355ec](https://github.com/kai987/Three-Kingdoms2-King-mainland/commit/b31355ec957a6e02709102df31e1d77434c443b1) | [Run 49234574576](https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/49234574576) | 34 | 3 |
| Retained runtime | [a2a6e0ac](https://github.com/kai987/Three-Kingdoms2-King-mainland/commit/a2a6e0ac8a61f1d6164e672e157a61054aa96ef8) | [Run 49271488845](https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/49271488845) | 34 | 3 |

[Reproduction](benchmarks/observer-transport-60/REPRODUCE.md) · [Inputs and commits](benchmarks/observer-transport-60/revisions.json) · [Build hashes](benchmarks/observer-transport-60/exports.json) · [Retained export](benchmarks/observer-transport-60/retained.json) · [Results and gates](benchmarks/observer-transport-60/results.json) · [All sessions](benchmarks/observer-transport-60/raw/sessions.jsonl) · [SHA-256 manifest](benchmarks/observer-transport-60/SHA256SUMS)
