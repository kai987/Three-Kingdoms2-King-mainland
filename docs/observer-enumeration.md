# Stage 5.8 · Faster supply candidate enumeration

**Retain E on the development branch.** In eight fresh July 736 confirmation pairs, E won all eight. Median full browser latency fell from 1,300.6 to 1,209.1 ms (7.04%). P95 fell from 1,401.3 to 1,286.7 ms. The initial comparison met all four timing milestones. The independent July median missed 1,200 ms by about 9 ms. The remaining gap to one second is about 209 ms, or 17.3% of the confirmed median.

The [predeclared decision](benchmarks/observer-enumeration/protocol.md) required separate checks for the combined strategic AI changes and the incremental cost of enumeration. All three builds started from the same four private saves on the same Mac and Chromium version. This run used no latency observations from earlier stages.

| Arm | Measured commit | Purpose |
|---|---|---|
| A | [79d8c23d](https://github.com/kai987/Three-Kingdoms2-King-mainland/commit/79d8c23d044739f7f5eb30288e1cff3a1bbba418) | Accepted development runtime at the start of this study |
| D | [6861c8a1](https://github.com/kai987/Three-Kingdoms2-King-mainland/commit/6861c8a1b094439158b51bc04e83fdbb6c2fade0) | Stage 5.7 with shared supply quotes and dependency-checked city plans |
| E | [41a8b41e](https://github.com/kai987/Three-Kingdoms2-King-mainland/commit/41a8b41ef7931e67cd135b24e7edf0ffeb0a4250) | D plus regional page reuse and certified clear intervals |

## What the comparison shows

- The incremental July saving from D to E was 40.5 ms (3.30%) in the initial screen. E won five of six matched blocks against D. The independent confirmation compared E with A. Its 7.04% reduction includes both sets of changes.
- In the July sequence, the median total for five commands fell by 436.1 ms (6.91%) against A. E won all six blocks on total time. Turn 738 improved by 85.9 ms against A and 87.5 ms against D. The previous slowdown at this position did not recur in the current screen.
- E was slower than D at 721 by 1.51% for restores and 1.69% across the window. The opening window was 0.57% slower than D. All were within the predeclared tolerance and faster than A. At 721 the weather required the full projection. At the first opening command there were no fresh city groups. Small differences there cannot establish the cause of a speed change.
- All 48 screen blocks and eight confirmation pairs met the quiet-host and matching limits. The fifth window block at 721 needed one whole-block retry because the load spread exceeded three. All three original sessions are in the [raw stream](benchmarks/observer-enumeration/raw/sessions.jsonl) with their counter samples. No block was repeated for being slow.

## Where work was removed

Regional procurement now filters the changed donor subset once before walking the destinations of a page. It preserves the order of the faction's holdings. During that read it can use the exact candidate list and directed route books prepared for that destination. A different list uses the normal lookup. Each order discards the planner. The operation still checks transport slots, officers, money, stock, commitments and the target's remaining need.

For a wide calm batch, the forecast code prices a complete directed leg once and checks the published interval during which both forecast weightings have a single clear outcome. It retains the per-section work rounding, overnight wait at each stop, food and cargo loss, and verifies the entire leg at the proposed offset. The conservative return uses its own departure date. Ice observations, uncertain intervals, active weather and incomplete routes can force the ordinary forecast. Only bounded, pure arithmetic on immutable parts and published slot inputs survives the enumeration. Eligibility and payment remain live. This builds on the earlier [calendar experiment](observer-supply-isolation.md).

| Enumeration work | D | E |
|---|---:|---:|
| July 736 source entries examined, including the initial filter | 22,395 | 8,817 |
| July route group lookups | 143 | 13 |
| July full seasonal projections in fresh offer groups | 1,404 | 359 |
| Source entries over 20 turns | 176,566 | 79,678 |
| Route group lookups over 20 turns | 1,022 | 159 |
| Full seasonal projections over 20 turns in fresh groups | 12,605 | 8,260 |

The [reference replay](benchmarks/observer-enumeration/raw/reference-E.json) checked 6,558 certified prices against the original uncached estimate under both weightings, including 2,590 delayed departures and 1,281 overnight adjustments. There were 1,619 fallbacks. A fallback can still use the ordinary weather cache. The whole July command needed 364 route projections and 391 meal projections on E. The 359 above cover only fresh supply comparisons. In the instrumented July command the median time for enumerating candidates fell from 473.4 to 383.2 ms versus D. The remaining cost is concentrated in candidate generation. Final allocation selection took about 1.3 ms.

## Uninstrumented browser measurements

Across all attempts the study checked 711 completed commands from 163 browser sessions. Negative changes indicate lower latency. The timer starts at the observer command and includes the UI update. It excludes startup, loading the save, post-command checks and profiling.

### Screen

48 of 48 blocks qualified, covering 648 commands. Each block used every build in its assigned order. The raw observations include every failed host check.

Median milliseconds. Each window pools the individual commands over five consecutive turns.

| Checkpoint | n per arm | A | D | E | E vs A | E vs D |
|---|---:|---:|---:|---:|---:|---:|
| restore 1 | 24 | 725.9 | 702.7 | 688.5 | -5.14% | -2.01% |
| restore 181 | 24 | 856.6 | 814.2 | 812.2 | -5.18% | -0.25% |
| restore 721 | 24 | 1,187.1 | 1,116.1 | 1,133.0 | -4.55% | +1.51% |
| restore 736 | 24 | 1,297.5 | 1,226.4 | 1,186.0 | -8.60% | -3.30% |
| window 1 | 30 | 643.5 | 609.4 | 612.9 | -4.76% | +0.57% |
| window 181 | 30 | 869.5 | 846.9 | 828.2 | -4.75% | -2.21% |
| window 721 | 30 | 1,292.7 | 1,219.5 | 1,240.1 | -4.07% | +1.69% |
| window 736 | 30 | 1,219.5 | 1,182.2 | 1,127.7 | -7.53% | -4.61% |

July turn 736 distribution in milliseconds. Each win compares two session medians in the same block.

| Arm | Median | Mean | P95 | Max | Wins vs A | Checks |
|---|---:|---:|---:|---:|---:|---:|
| A | 1,297.5 | 1,286.8 | 1,395.8 | 1,409.5 | — | control |
| D | 1,226.4 | 1,219.7 | 1,342.9 | 1,366.8 | 5/6 | passed |
| E | 1,186.0 | 1,182.9 | 1,242.3 | 1,248.9 | 6/6 | passed |

E beat D on 5 of 6 July blocks.

First attempts, before host exclusions. Restored medians in milliseconds.

| Turn | A | D | E |
|---|---:|---:|---:|
| 1 | 725.9 | 702.7 | 688.5 |
| 181 | 856.6 | 814.2 | 812.2 |
| 721 | 1,187.1 | 1,116.1 | 1,133.0 |
| 736 | 1,297.5 | 1,226.4 | 1,186.0 |

July sequence. Each position is the median at that position across sessions. The last row takes the median of complete session totals.

| Turn | A | D | E | E vs A | E vs D |
|---|---:|---:|---:|---:|---:|
| 736 | 1,389.2 | 1,330.1 | 1,270.9 | -118.4 | -59.2 |
| 737 | 1,218.8 | 1,166.1 | 1,127.7 | -91.1 | -38.4 |
| 738 | 1,180.5 | 1,182.2 | 1,094.6 | -85.9 | -87.5 |
| 739 | 1,365.4 | 1,326.6 | 1,307.9 | -57.5 | -18.7 |
| 740 | 1,141.8 | 1,091.5 | 1,056.5 | -85.2 | -35.0 |
| Total | 6,307.3 | 6,075.5 | 5,871.2 | -436.1 | -204.2 |

Idle CPU percentages and one-minute load across qualifying sessions.

| Arm | Sessions | Min preflight idle | Min session idle | Median idle | Median load | Max load |
|---|---:|---:|---:|---:|---:|---:|
| A | 48 | 84.21 | 73.85 | 76.26 | 3.74 | 9.87 |
| D | 48 | 82.19 | 73.70 | 76.37 | 3.79 | 8.00 |
| E | 48 | 83.47 | 69.41 | 76.51 | 3.73 | 8.76 |

### Confirmation

8 of 8 blocks qualified, covering 48 commands. Each block used every build in its assigned order. The raw observations include every failed host check.

Median milliseconds. Each window pools the individual commands over five consecutive turns.

| Checkpoint | n per arm | A | E | E vs A |
|---|---:|---:|---:|---:|
| confirm 736 | 24 | 1,300.6 | 1,209.1 | -7.04% |

July turn 736 distribution in milliseconds. Each win compares two session medians in the same block.

| Arm | Median | Mean | P95 | Max | Wins vs A | Checks |
|---|---:|---:|---:|---:|---:|---:|
| A | 1,300.6 | 1,300.8 | 1,401.3 | 1,403.8 | — | control |
| E | 1,209.1 | 1,208.1 | 1,286.7 | 1,288.6 | 8/8 | passed |

First attempts, before host exclusions. Restored medians in milliseconds.

| Turn | A | E |
|---|---:|---:|
| 736 | 1,300.6 | 1,209.1 |

Idle CPU percentages and one-minute load across qualifying sessions.

| Arm | Sessions | Min preflight idle | Min session idle | Median idle | Median load | Max load |
|---|---:|---:|---:|---:|---:|---:|
| A | 8 | 86.31 | 73.35 | 77.31 | 4.10 | 5.16 |
| E | 8 | 87.65 | 75.16 | 77.06 | 3.96 | 5.73 |

## Separate worker profiles

Three runs per build followed July turns 736–740. These probes include instrumentation overhead. Timers are nested and GC can overlap other work. Do not add these numbers to the uninstrumented turn times.

| Turn | A enumeration ms | D enumeration ms | E enumeration ms | E vs D | All E projections |
|---|---:|---:|---:|---:|---:|
| 736 | 516.5 | 473.4 | 383.2 | -19.05% | 755 |
| 737 | 294.2 | 282.8 | 213.8 | -24.40% | 547 |
| 738 | 341.4 | 341.3 | 265.2 | -22.30% | 639 |
| 739 | 455.2 | 434.5 | 358.7 | -17.45% | 705 |
| 740 | 240.6 | 236.8 | 182.6 | -22.89% | 647 |

| July 736 component (ms) | A | D | E |
|---|---:|---:|---:|
| Transport scheduling | 651.3 | 613.9 | 512.8 |
| Economic planning | 199.2 | 142.2 | 132.1 |
| Other strategic AI | 141.4 | 142.3 | 136.9 |
| Candidate enumeration | 516.5 | 473.4 | 383.2 |
| Offer cache refresh | 7.2 | 9.4 | 8.0 |
| Allocation selection | 1.0 | 1.1 | 1.3 |
| Seasonal projections | 54.0 | 59.1 | 25.0 |
| Preparing projection inputs | 33.5 | 34.2 | 12.4 |
| Validation | 97.8 | 103.0 | 96.3 |
| View construction | 127.6 | 138.4 | 96.4 |
| Python through WASM | 38.6 | 40.6 | 39.0 |
| WASM execution | 13.6 | 14.0 | 13.5 |
| GC overlap | 30.9 | 32.6 | 0.4 |

## Process memory

One serial 100-turn run per build, in A, E, D order. Limits apply to peak command RSS for the browser process tree and to the Pyodide heap high-water mark. One trial cannot establish the long-run distribution.

| Arm | Peak RSS MiB | Ratio to A | Heap MiB | Ratio to A | Passed |
|---|---:|---:|---:|---:|---:|
| A | 2,136.5 | 1.000 | 281.1 | 1.000 | True |
| D | 2,137.6 | 1.001 | 281.1 | 1.000 | True |
| E | 2,162.7 | 1.012 | 281.1 | 1.000 | True |

## Correctness and delivery

The [parity audit](benchmarks/observer-enumeration/parity.json) covers 2,100 ordered AI actions across four five-turn sequences, random states and draw counts, all save and full browser-view checksums, 669 supply pages, 6,946 evaluated offers, 735 fresh groups and 2,357 offers generated in those groups. July retained all 1,910 evaluations. The [native page check](benchmarks/observer-enumeration/enumeration.py) independently hashes ordered candidates and failure details. A, D and E matched the same reference.

The [economic shadow](benchmarks/observer-enumeration/shadow.json) matched 1,345 plans with 45,272 city entries and 1,374 observations of active commitments. The [scalar supply replay](benchmarks/observer-enumeration/differential.json) rechecked capacities, cargo, escorts and order of exclusions. The [campaign checks](benchmarks/observer-enumeration/campaigns.json) matched the archived 720- and 180-turn streams byte for byte with 27 reloads per build. Desktop and emulated touch recovery passed. The three [memory runs](benchmarks/observer-enumeration/memory.json) reached the same checksum after 100 turns, three compact reloads, switching scenarios and returning to the saved campaign.

Two issues surfaced during development. The [first page comparison](benchmarks/observer-enumeration/probe-diagnosis.json) included the memory address of a live army relief planner on turns 3 and 5. Only this address was removed from the comparison, and both controls were rerun. The [initial donor test](benchmarks/observer-enumeration/fixture-failure.txt) inherited a disabled transport policy. The fixture now enables the donor and exercises an actual prepared book before checking fallback. [Final local checks](benchmarks/observer-enumeration/local-E.txt) ran 277 tests per backend with four Python skips and no Rust skips, 47 evidence tests, Rust formatting, 18 Rust tests and a reproducible WASM build with 24,689 reference vectors.

| Revision | Commit | Full CI | Passed | Skipped |
|---|---|---|---:|---:|
| Enumeration candidate | [41a8b41e](https://github.com/kai987/Three-Kingdoms2-King-mainland/commit/41a8b41ef7931e67cd135b24e7edf0ffeb0a4250) | [Run 49149877354](https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/49149877354) | 34 | 3 |
| Retained runtime | [092a0e07](https://github.com/kai987/Three-Kingdoms2-King-mainland/commit/092a0e076a60559f748b477bb7c8e7db610525ec) | [Run 49155218268](https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/49155218268) | 34 | 3 |

The [first final gate](https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/49155218268/job/151216794960) could not find build/web/runtime/build.json in the runner's download directory. All 33 build and test jobs had already passed. The [failed-job retry](https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/49155218268/job/151217610648) downloaded and verified the same artifact ID 16693318139 on the same revision. The 33 successful jobs retained their original execution timestamps. Only the final gate reran. The [verification evidence](benchmarks/observer-enumeration/ci-verification-retry.json) contains the original error, artifact digest and verified candidate record for attempt 2.

Full mode conditionally skips the documentation-only, offline evidence and scoped jobs. Per-job links are in [candidate CI](benchmarks/observer-enumeration/ci-E.json) and [retained CI](benchmarks/observer-enumeration/ci-final.json). Across the [5,137 exported files](benchmarks/observer-enumeration/retained.json) only two build identity records changed between measured E and the retained revision. The final evidence commit adds reporting and receipts only. No PR, merge or production deployment.

[Reproduce the study](benchmarks/observer-enumeration/REPRODUCE.md) · [Timing decisions](benchmarks/observer-enumeration/results.json) · [Profiles](benchmarks/observer-enumeration/profiles.json) · [File hashes](benchmarks/observer-enumeration/SHA256SUMS)
