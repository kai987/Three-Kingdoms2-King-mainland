# Stage 6.6 · Observer memory and turn stability

**Keep K, the accepted Stage 6.3 runtime.** Sharing the scenario previews reduced memory, but the third replay improved at the expense of the first two. July 736 missed one second. The candidate lost all 12 fresh-browser July pairs and was slower on average across turns 736–765.

## Decision

- K is the engine at [cf5d886b](https://github.com/kai987/Three-Kingdoms2-King-mainland/commit/cf5d886b18f6ebf621ff7ef9bb5aff9a424ef4bd). It matches the source, crates, WASM and worker at [main d403c8bd](https://github.com/kai987/Three-Kingdoms2-King-mainland/commit/d403c8bded6f49ea9d5536b6026d607a8ad9fe2a). Three files under game differ for the web build and cloud saves. The two scored builds use the same development checkout as their base.
- [N at 9ab97ea6](https://github.com/kai987/Three-Kingdoms2-King-mainland/commit/9ab97ea626a08ea58bcaacc8975332f4cd7e0ab3) gives the browser worker a private snapshot of the opening previews. The decoder validates each row and charges every reference against the expansion limit. One detached copy per pool slot is reused during locked JSON encoding. Ordinary callers still get independent Python containers. The experiment changes no simulation logic, garbage collector settings, input saves or browser flags.
- The [protocol](benchmarks/observer-stability-66/protocol.md) preceded the candidate. An improvement of 1.25% in the July restore median required at most 1,082.89 ms on this control. N took 1,105.05 ms, had a higher mean and P95 and won 3 of 6 pairs against a requirement of 5. Its fresh-browser median rose 59.70 ms against an allowed increase of 34.91 ms. All other median guards and both memory limits passed. The failed screen precluded the independent confirmation round.
- Against the four restore targets of 700, 750, 1,050 and 1,000 ms, K met the first two. N met the first three. K was 96.60 ms over the July goal, just below the 1,100 ms milestone. Neither build produced a sub-second July restore median.
- From turn 736, the candidate improved the pooled 30-turn median by 27.65 ms. Its mean increased from 1,211.67 to 1,230.22 ms. The two sessions took 36.72 and 35.98 seconds on K and 36.29 and 37.52 seconds on N, summing command intervals only. A sequence pools different dates. The smaller median does not establish a faster complete session.

## Why replay position matters

| Restore within session | K (ms) | N (ms) | Wins for N |
| --- | ---: | ---: | ---: |
| 1 | 1,159.40 | 1,198.10 | 0/6 |
| 2 | 1,047.95 | 1,115.15 | 1/6 |
| 3 | 1,117.95 | 1,068.15 | 6/6 |
| 4 | 1,096.10 | 1,092.75 | 2/6 |

In the six qualified four-restore pairs, N improved the third command every time. The first command lost every time and the total of all four commands increased in all six pairs. Counting the third command alone would reverse the decision.

In two separate diagnostic runs per condition, the accepted engine and both earlier candidates L (Stage 6.4) and M (Stage 6.5) spent less than 1 ms on Python collection on average at each of the first two restore positions. The third averaged 65.50, 59.90 and 112.65 ms respectively. Omitting the intervening save requests left a spike on the third restore for all three. After one load with continuous play, the spikes instead tended to occur on the second and fourth commands. Different allocation histories can change which command pays for collection. The tracers affect allocations, so these observations cannot assign a precise fraction of any prior uninstrumented loss to collection.

The later paired traces show why less retained data alone was insufficient. N moved much of the cost into earlier commands. Collection across the complete restore session, including save and load, fell by 58.20 ms on average. Under repeated loads without intermediate saves it rose by 20.00 ms. In the two continuous five-turn traces it fell by 34.20 ms. The paired restore medians for JSON encoding stayed near 58 ms. Converting the response inside the worker took about 0.6 ms, and roughly 90 ms elapsed outside the worker. The July command still returned 5,323,138 bytes. No worker MajorGC or MinorGC duration was observed within those command intervals. These observations cannot exclude other V8 work or compilation.

## Memory and correctness

- A complete 29-scenario preview used 161,607 fewer distinct lists and dictionaries, down 90.6%. A second encoded response avoided creating 5,595 preview containers. The full opening response and preview digests match. See [K](benchmarks/observer-stability-66/raw/layout-K.json) and [N](benchmarks/observer-stability-66/raw/layout-N.json).
- One [100-command memory test](benchmarks/observer-stability-66/memory.json) per build yielded the same final checksum after three compact reloads and switching scenarios and back. Peak sampled process RSS fell 18.2% and Pyodide high water fell 12.0%. In these runs the heap grew earlier on N, including on the initial load. Worker GC callback totals from the restored snapshot through command 100 were 11,370.2 ms on K and 10,805.9 ms on N. The probe includes its own instrumentation overhead. These are observations from one run per build.
- [Exact parity](benchmarks/observer-stability-66/parity.json) spans 20 browser commands across four saves. All 2,100 ordered AI entries, RNG states and draw counts, save and browser-view digests matched the previous control. The checks cover 669 pages, 6,946 supply offers including 1,910 in July, 735 fresh groups, 2,357 fresh offers, rejection order, full economic recomputation, scalar cross-checks and desktop and touch recovery. [Both campaign logs](benchmarks/observer-stability-66/campaigns.json) matched their archived references across 720 and 180 turns with 27 reloads.
- [Local verification](benchmarks/observer-stability-66/local-N.txt) includes Rust formatting, 18 crate tests, reproducible WASM, 47 evidence tests, 555 tests per backend with 5 Python skips and no Rust skips, and 24,689 parity vectors. A new isolation test initially mutated its own expected fixture through the input to the packer. A JSON round trip isolated the payload before mutation. All 46 focused tests then passed. The candidate commit retains those tests alongside the experimental implementation.
- The retained export matched all 5,137 files except for commit identity in two manifests. Both the WASM and Python bundle digests matched K. No private checkpoint or full game save is in this evidence package.

## How to read the measurements

On one ten-core M1 Pro, Chromium 156.0.8078.4 ran both builds serially. All 104 planned comparison pairs qualified, including 78 on the first try. The archive also includes the 31 disqualified attempts. Qualification used host counters alone. All 1,276 commands were checked for turn progression. Restore checks cover each save checksum, five-turn windows cover each save and view, and the fresh and 30-turn sessions check final save, RNG and view identity across attempts and builds. Only the 20-turn instrumented parity suite compares individual AI orders.

The timer covers the complete user-facing observe command through UI completion. It excludes startup, loading the checkpoint and postchecks. The 30-turn sequences have no intervening test saves. The first screen and the alternate modes use separate samples. Raw first attempts, including those failing host qualification, remain visible. The allocation traces and detailed function profiles ran separately under varying background load and never entered the latency screen.

## Complete browser turns

1,276 timed commands across 270 completed browser sessions, including attempts excluded by the load limits. Times are in milliseconds. A restore starts each command from the same save. A window runs five consecutive commands with checks between turns. Cold uses one command per fresh browser. Continuous runs 30 turns with a single final check.

### Screen

104 of 104 pairs qualified, covering 1008 commands. The first-attempt columns include complete first attempts even when host load disqualified the pair.

| Turn | n per build | K median | N median | Change | First K | First N |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Cold 1 | 12 | 792.55 | 779.05 | -1.70% | 789.15 | 780.85 |
| Cold 181 | 12 | 808.60 | 821.25 | +1.56% | 803.75 | 821.20 |
| Cold 721 | 12 | 1,241.25 | 1,273.05 | +2.56% | 1,250.60 | 1,277.30 |
| Cold 736 | 12 | 1,163.80 | 1,223.50 | +5.13% | 1,156.90 | 1,221.35 |
| Continuous 1 | 60 | 464.75 | 481.05 | +3.51% | 464.75 | 481.05 |
| Continuous 181 | 60 | 737.70 | 737.50 | -0.03% | 751.85 | 784.80 |
| Continuous 721 | 60 | 1,158.80 | 1,170.15 | +0.98% | 1,158.80 | 1,170.15 |
| Continuous 736 | 60 | 1,212.85 | 1,185.20 | -2.28% | 1,212.85 | 1,185.20 |
| Restore 1 | 24 | 689.45 | 695.95 | +0.94% | 701.95 | 695.95 |
| Restore 181 | 24 | 745.15 | 708.15 | -4.97% | 758.45 | 687.95 |
| Restore 721 | 24 | 1,072.55 | 1,037.00 | -3.31% | 1,061.45 | 1,037.00 |
| Restore 736 | 24 | 1,096.60 | 1,105.05 | +0.77% | 1,097.75 | 1,123.70 |
| Window 1 | 30 | 617.05 | 591.10 | -4.21% | 611.00 | 587.80 |
| Window 181 | 30 | 852.15 | 840.15 | -1.41% | 852.80 | 838.25 |
| Window 721 | 30 | 1,213.75 | 1,244.05 | +2.50% | 1,208.30 | 1,236.70 |
| Window 736 | 30 | 1,059.25 | 1,043.85 | -1.45% | 1,099.25 | 1,041.75 |

| July 736 | Median | Mean | P95 | Maximum | Pairs won vs K |
| --- | ---: | ---: | ---: | ---: | ---: |
| K | 1,096.60 | 1,101.36 | 1,164.60 | 1,173.20 | — |
| N | 1,105.05 | 1,119.60 | 1,214.60 | 1,221.60 | 3/6 |

| July sequence | K median | N median | Change |
| --- | ---: | ---: | ---: |
| 736 | 1,203.15 | 1,221.80 | +1.55% |
| 737 | 1,042.35 | 1,009.05 | -3.19% |
| 738 | 1,025.75 | 1,027.55 | +0.18% |
| 739 | 1,232.30 | 1,242.20 | +0.80% |
| 740 | 969.20 | 965.70 | -0.36% |
| Five-turn total | 5,497.30 | 5,565.90 | +1.25% |

| Build | Sessions | Min preflight idle % | Min idle % | Median idle % | Median load | Peak load |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| K | 104 | 53.35 | 30.07 | 70.19 | 5.50 | 10.33 |
| N | 104 | 49.07 | 34.03 | 68.22 | 5.65 | 10.63 |

## Uninterrupted spectating

Two sessions per build and starting point. Each advances 30 turns with one load and one final digest. These distributions cover different game dates, including July 736 when starting at 721.

| First turn | K median | N median | K P95 | N P95 | K max | N max |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 464.75 | 481.05 | 639.30 | 693.00 | 790.70 | 811.10 |
| 181 | 737.70 | 737.50 | 887.60 | 829.70 | 973.30 | 902.70 |
| 721 | 1,158.80 | 1,170.15 | 1,396.60 | 1,333.30 | 1,495.70 | 1,513.20 |
| 736 | 1,212.85 | 1,185.20 | 1,547.60 | 1,496.50 | 1,658.70 | 1,685.50 |

## Startup and collection traces

| Preview layout | K | N |
| --- | ---: | ---: |
| Distinct preview lists and dictionaries | 178,325 | 16,718 |
| New preview containers in a second encoded view | 5,595 | 0 |

July command GC time in milliseconds, averaged at each position over two instrumented sessions. Restore requests a save between commands. Nosave only exports after the last restored command. Continuous loads once and advances through 740. The last column includes collection time during load and save.

| Build | Mode | 1 | 2 | 3 | 4 | 5 | Session GC |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| K | restore | 0.35 | 0.30 | 65.50 | 128.60 | — | 390.25 |
| K | nosave | 0.55 | 0.65 | 152.90 | 0.50 | — | 339.80 |
| K | continuous | 0.45 | 109.60 | 0.55 | 96.50 | 52.35 | 300.15 |
| M | restore | 0.80 | 0.35 | 112.65 | 54.40 | — | 343.50 |
| M | nosave | 0.45 | 0.20 | 140.15 | 0.40 | — | 306.65 |
| M | continuous | 0.75 | 109.05 | 0.55 | 65.15 | 63.40 | 282.70 |
| L | restore | 0.50 | 0.40 | 59.90 | 60.95 | — | 356.25 |
| L | nosave | 0.55 | 0.45 | 127.35 | 0.60 | — | 306.85 |
| L | continuous | 0.30 | 112.75 | 0.75 | 92.65 | 45.85 | 295.30 |
| K paired | restore | 0.30 | 0.60 | 57.90 | 116.35 | — | 367.05 |
| K paired | nosave | 0.35 | 0.20 | 124.70 | 0.40 | — | 308.15 |
| K paired | continuous | 0.40 | 128.05 | 0.40 | 100.50 | 52.75 | 324.15 |
| N | restore | 56.30 | 84.80 | 28.70 | 40.60 | — | 308.85 |
| N | nosave | 52.60 | 75.00 | 49.00 | 0.85 | — | 328.15 |
| N | continuous | 54.10 | 34.35 | 58.40 | 58.50 | 70.80 | 289.95 |

K paired and N ran in alternating order after the two earlier experiments. The remaining trace tables use only these two builds. Nested spans overlap. Worker time includes execution, allocation, garbage collection and conversion. Outside covers the rest of the complete browser command. Startup measures the start click through the first usable view.

| Arm | Mode | Start | Load | Save | Worker | Encode | Convert | Outside |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| K | restore | 3,591.24 | 648.67 | 174.94 | 1,141.45 | 57.15 | 0.60 | 94.40 |
| K | nosave | 3,565.78 | 645.85 | 190.45 | 1,104.10 | 56.80 | 0.65 | 87.40 |
| K | continuous | 3,539.70 | 824.35 | 160.45 | 1,109.05 | 56.10 | 0.70 | 95.10 |
| N | restore | 3,379.41 | 608.85 | 179.81 | 1,106.70 | 58.25 | 0.60 | 91.20 |
| N | nosave | 3,383.54 | 627.20 | 216.45 | 1,093.25 | 58.15 | 0.70 | 90.35 |
| N | continuous | 3,369.79 | 798.75 | 173.65 | 1,061.60 | 55.90 | 0.60 | 91.50 |

Heap values in MiB. Allocator samples bracket requests and exclude any intervening peak. JS totals cover MajorGC and MinorGC events on their marked threads in the 26 command intervals per build.

| Arm | Start capacity | Max growth | Start in use | Max sampled | End in use | Worker JS GC ms | Page JS GC ms |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| K | 195.19 | 0.00 | 49.94 | 95.60 | 81.70 | 0.00 | 148.60 |
| N | 143.12 | 28.62 | 37.68 | 80.38 | 72.63 | 0.00 | 140.62 |

## Separate diagnostics

| Operation | July K | July N | 20 turns K | 20 turns N |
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

| Work | July K | July N | 20 turns K | 20 turns N |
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

| Worker measurement in ms | K | N |
| --- | ---: | ---: |
| AI queue | 27.50 | 30.60 |
| arrivals | 109.20 | 131.90 |
| convoy movement | 16.70 | 17.80 |
| diplomacy | 14.40 | 16.10 |
| domestic orders | 45.00 | 48.50 |
| economic planning | 173.70 | 186.50 |
| faction settlement | 43.00 | 43.50 |
| military provisioning | 78.50 | 83.20 |
| offensive planning | 20.10 | 20.90 |
| other Python | 34.70 | 37.40 |
| other strategic AI | 168.70 | 190.20 |
| reinforcement | 13.20 | 15.90 |
| response encoding | 58.90 | 60.90 |
| transaction snapshot | 30.50 | 32.30 |
| transport scheduling | 591.50 | 753.60 |
| validation | 128.80 | 156.60 |
| view construction | 120.70 | 142.30 |
| view packing | 4.00 | 3.90 |
| enumeration_ms | 424.40 | 554.30 |
| abi_total_ms | 51.50 | 53.00 |
| copy_ms | 7.20 | 8.10 |

One 100-command memory run per build with three reloads and a scenario switch and return. Values in MiB.

| Build | Peak command RSS | Pyodide high water | End capacity | Checks |
| --- | ---: | ---: | ---: | ---: |
| K | 2,084.84 | 281.12 | 281.12 | Pass |
| N | 1,706.39 | 247.38 | 247.38 | Pass |

## CI history

The candidate's [first attempt](benchmarks/observer-stability-66/ci-N-attempt-1.json) timed out on a utility-menu click in [touch Chromium, shard 2](https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/49575686470/job/152654826421). The aggregate gate also failed. The [timeout excerpt](benchmarks/observer-stability-66/ci-N-attempt-1-failure.txt) records the visible, enabled control. The [same shard on retry](https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/49575686470/job/152667713948) and its gate passed on the original SHA with unchanged checks. The original local CI watcher retained its failure exit. A separate check confirmed the successful retry before the decision and final build. The table gives final workflow outcomes.

## Verification and delivery

Both technical revisions went through full verification on the development branch. The evidence-only commit adds the report, raw observations and checksums. This study has no PR or production deployment.

| Build | Revision | Workflow | Passed | Skipped |
| --- | --- | --- | ---: | ---: |
| Preview candidate | [9ab97ea6](https://github.com/kai987/Three-Kingdoms2-King-mainland/commit/9ab97ea626a08ea58bcaacc8975332f4cd7e0ab3) | [Run 49575686470](https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/49575686470) | 34 | 3 |
| Retained runtime | [8ea79009](https://github.com/kai987/Three-Kingdoms2-King-mainland/commit/8ea7900930c86b3cfb3fae18cfa1cc64d72c6287) | [Run 49591338879](https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/49591338879) | 34 | 3 |

[Reproduction](benchmarks/observer-stability-66/REPRODUCE.md) · [Inputs and commits](benchmarks/observer-stability-66/revisions.json) · [Build hashes](benchmarks/observer-stability-66/exports.json) · [Retained export](benchmarks/observer-stability-66/retained.json) · [Results and gates](benchmarks/observer-stability-66/results.json) · [All sessions](benchmarks/observer-stability-66/raw/sessions.jsonl) · [SHA-256 manifest](benchmarks/observer-stability-66/SHA256SUMS)
