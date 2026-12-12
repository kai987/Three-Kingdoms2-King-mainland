# Stage 4.8 · Fresh supply quotes and strategic planning

**Stage 4.8 passed timing and failed the memory limit.** The development branch keeps the Stage 4.6 runtime. Peak aggregate browser RSS reached 2,116.19 MiB compared with 1,734.58 MiB, an increase of 22.00%. The ceiling was 10%. Both builds reached exactly 281 MiB of WASM capacity and ended at the same save checksum.

**The speedup was measurable.** The independent 24-restore July comparison lowered the full-turn median from 1,464.35 to 1,441.80 ms, a 22.55 ms or 1.54% gain. Seven of eight paired sessions favored the candidate. The mean dropped 43.45 ms, P95 dropped 9.50 ms and the maximum dropped 7.90 ms. The screen had shown a larger 3.81% gain. Use the independent result for the estimate.

**The 1,350 ms goal remains open.** The confirmed median was 91.80 ms above that target. Reaching one second would require saving another 441.80 ms, about 31% of the remaining time. The candidate’s five-turn window starting in July measured 1,280.50 ms. It includes different commands on turns 737–740 and cannot establish the isolated turn 736 result.

The same host ran both builds with the same private inputs. All paired observations are included. The machine was under heavy load during the subsequent recovery checks. Concurrent applications could have affected the last timed session, so small differences should be interpreted cautiously. No sample was excluded or repeated based on its latency.

## Complete browser measurements

Counterbalanced five-turn windows. Each median covers ten commands per build at each checkpoint. Positive savings mean a shorter median. The window starting at 736 also includes turns 737 through 740.

| First turn | Control ms | Candidate ms | Time saved | Window gate |
| ---: | ---: | ---: | ---: | --- |
| 1 | 676.00 | 668.10 | +1.17% | Pass |
| 181 | 966.60 | 947.60 | +1.97% | Pass |
| 721 | 1405.95 | 1342.25 | +4.53% | Pass |
| 736 | 1356.10 | 1280.50 | +5.57% | Pass |

For an additional check, pair each command with the same block and turn on the other build. Positive differences favor the candidate. The table below takes the median after pairing, so it can differ from subtracting the two medians above.

| First turn | Faster commands | Median paired saving in ms |
| ---: | ---: | ---: |
| 1 | 8/10 | +7.00 |
| 181 | 8/10 | +16.00 |
| 721 | 10/10 | +77.00 |
| 736 | 10/10 | +56.40 |

The isolated July test restores the same save before each command. The clock includes simulation, validation, response processing, view reconstruction and rendering. Loading and checking the result take place outside the timing interval. All samples are included. At 12 observations nearest-rank P95 is the maximum.

| July stage | Build | n | Median ms | Mean ms | P95 ms | Maximum ms | Paired wins |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Screen | Control | 12 | 1528.30 | 1567.03 | 1830.40 | 1830.40 | — |
| Screen | Candidate | 12 | 1470.10 | 1485.78 | 1795.20 | 1795.20 | 4/4 |
| Confirm | Control | 24 | 1464.35 | 1484.24 | 1623.30 | 1640.20 | — |
| Confirm | Candidate | 24 | 1441.80 | 1440.79 | 1613.80 | 1632.30 | 7/8 |

The two loopback exports used the same Apple M1 Pro, Chromium 156.0.8078.4, stock Pyodide 314.0.7 with CPython 3.14.2 and the same game WASM. Only five modules in the Python package differed. Outside the ZIP, only the two manifests changed. [Frozen gates](benchmarks/observer-fresh-quotes/protocol.txt) · [Build hashes](benchmarks/observer-fresh-quotes/builds.json) · [Recomputed results](benchmarks/observer-fresh-quotes/results.json)

## What changed in the candidate

1. The route lookup identifies an immutable directed leg from the same fields as the catalog’s parts cache, plus rest region, path and river reach order. Cargo quotes and army provision forecasts can reuse the same clipped physical inputs and public weather within one snapshot. A new date, weather settings, snow, cold or ice observation starts a new snapshot. New offsets and risk assumptions still price distinct journeys. Troop counts, commitments, permissions and stock stay outside those inputs.
2. Each city forecast batch computes the agricultural and risk multipliers once per region. A new batch always reads the current outlook. The forecast copies its mutable balance arrays before reuse across batches and rebuilds per-plan receipts. A separate test changes one region at the same tick and checks the affected cities against independent forecasts.
3. Rolling cargo loss uses one integer loop with the existing daily cap and remainder. Seasonal projections apply the extra units of exposure to the earliest days. Actual daily settlement still uses the original single-day function.
4. Fresh and reused supply offers accumulate the original rejection reasons in source order. Consecutive entries from an already matched immutable request can skip a repeat equality check. Each lane still checks the command-book thresholds. There is no secondary block index or persistent page summary.

## July work counts

Each diagnostic worker restores the same starting save. The four variants change one component at a time. These counts are for the first command. The combined latency test has no probes.

| Variant | Leg part lookups | Clipped route builds | Yield factor reads | Daily loss helper calls | Demand comparisons | Bulk counter updates |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Control | 20,030 | 2,171 | 9,561 | 76,258 | 17,774 | 22,083 |
| Routes | 7,282 | 1,686 | 9,561 | 76,258 | 17,774 | 22,083 |
| Cargo | 20,030 | 2,171 | 9,561 | 1,116 | 17,774 | 22,083 |
| Economy | 20,030 | 2,171 | 5,412 | 76,258 | 17,774 | 22,083 |
| Receipts | 20,030 | 2,171 | 9,561 | 76,258 | 2,480 | 0 |

The 9,890 leg references from registered quotes included 355 distinct directed descriptions. The 1,807 city schedules spanned 20 regional calendars over the turn. Only identical observations inside their permitted lifetime can be reused. The number of route lookup requests actually rose from 12,117 to 14,288 as army and supply projections checked for prepared inputs. Loss helper calls and bulk counter updates drop because the inner loops do that arithmetic directly.

Both builds priced 1,442 trips, ran 1,800 seasonal projections, visited 20,513 rate intervals, evaluated 421 military provisioning requests and ran 252 army ration plans. The same 82 economic plans ran in both builds. Fresh pricing still saw the same ordered source groups.

July allocation requests including resizes went from 3,394,999 to 3,305,696. Across the four windows they went from 46,506,845 to 45,458,780. These include temporary objects. Browser process and linear memory are reported separately.

## Profile and remaining costs

The following exclusive timer readings come from a separate instrumented offer replay per build. They locate work within supply pages. Probe overhead and other local checks can affect these readings. Only the complete uninstrumented sessions above determine the decision.

| Work inside supply pages | Control ms | Candidate ms |
| --- | ---: | ---: |
| source personnel and policy | 62.0 | 72.1 |
| route search and preparation | 46.4 | 54.4 |
| legal route alternatives | 23.6 | 26.1 |
| seasonal projection/expected | 31.0 | 34.6 |
| seasonal projection/conservative | 13.2 | 16.0 |
| physical input construction | 13.6 | 17.3 |
| lane cache and page assembly | 69.0 | 43.2 |
| cargo delivery | 43.1 | 40.2 |
| route shape lookup | 28.9 | 18.5 |
| granary quote assembly | 43.5 | 47.9 |

The profiles overlapped other diagnostic work. The timings above cannot assign a reliable share of any complete-turn change to a component. [Work counts](benchmarks/observer-fresh-quotes/profiles.json) · [Control requests](benchmarks/observer-fresh-quotes/raw/work-736-A.json) · [Candidate requests](benchmarks/observer-fresh-quotes/raw/work-736-B.json)

## Correctness and limits

July retained 70 decision pages, 1,910 offers and 107 AI actions. Across 20 browser turns, all 2,100 ordered AI actions, 669 supply pages and 6,946 offers matched, including alternatives and rejection receipts. RNG state, draw count, saves and reconstructed browser views matched exactly. Baseline receipts also matched the Stage 4.6 archive. All 80 consecutive timed commands matched expected saves and views. Each restored July observation matched the expected save.

A [synthetic comparison](benchmarks/observer-fresh-quotes/differential.json) ran both committed implementations through 1,024 pages and 4,172 destination evaluations. All 90,290 returned offers and 37,548 rejection entries matched in order. It varied budgets, reservations, reverse blocks, deadlines, failed orders, source order and book thresholds. Real AI outcomes were checked separately.

[Catalog and arithmetic comparisons](benchmarks/observer-fresh-quotes/physical.json) covered 6,832 cases across four synthetic weather snapshots, including 3,416 partial routes, 6,013 delayed comparisons and 29 blocked cases. All 81,088 cumulative meal entries matched. Another 4,096 cargo profiles covered 579,341 daily loss steps with matching final grain and fractional credit.

The Rust backend passed all 205 focused tests. The Python backend passed 201 with four skips. The browser WASM passed all 24,689 Python reference vectors. [Local checks](benchmarks/observer-fresh-quotes/local-checks.txt)

Both builds matched after 100 consecutive memory-test turns, compact reloads and a scenario switch. Peak aggregate browser process RSS was 1734.6 MiB on A and 2116.2 MiB on B. Maximum WASM capacity was 281.0 and 281.0 MiB. Desktop and touch-emulated recovery passed following a worker restart and three injected response failures.

## Memory decision

The browser process group already differed by 302.36 MiB at the ready snapshot, before loading the checkpoint. After loading, before advancing, it differed by 296.08 MiB. The full peak difference was 381.61 MiB. Control peaked during command 2, candidate during command 12. At command 100 the candidate RSS was 1,080.59 MiB and the control was 1,096.88 MiB. The median of individual command peaks also fell, from 1,487.48 to 1,174.55 MiB.

This pattern does not establish a leak or identify the code responsible. The process group includes the browser, renderer and other Chromium processes. The two independent worker heaps, host pressure and process residency can differ. The registered limit uses all 100 raw peaks without a baseline adjustment. It failed. No second attempt or alternate gate was used. [Recomputed memory comparison](benchmarks/observer-fresh-quotes/memory-review.json)

A follow-up should isolate startup and resident memory on a quiet host with counterbalanced fresh browser pairs, then compare peak process memory and post-load growth separately. Keep the original ceiling in place.

The [two native campaigns](benchmarks/observer-fresh-quotes/campaigns.json) matched for all 720 and 180 turns, including 27 annual or final reloads. Each scenario has one archived copy of its two byte-identical streams. This host used loopback browser builds and native campaign replays. Public network startup and physical phones were outside the experiment.

## Delivery

[Initial full run](https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/48982126478) failed to locate the historical observer’s source marker after the projection input change. The new dispatch superseded the first workflow. Its remaining executor matrix was cancelled, and the original aggregate checks rejected the incomplete run. The fix recognizes both exact call forms and records the actual weather options sent to the projection. The new test checks a miss followed by a hit and identical projection results. It passed against the earlier and updated forecast. All 47 offline evidence checks passed locally. The fix changed only the offline tool, its tests and their registry. The candidate CI revision kept the benchmarked runtime intact. [First run record](benchmarks/observer-fresh-quotes/initial-ci.json)

[Candidate CI](https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/48982550214) tested the prototype and the corrected observer tool at `e02c4d2b94af8a2e6d71d9e17121be81292801e1` with 34 successful jobs and 3 conditional skips. [Candidate job receipts](benchmarks/observer-fresh-quotes/candidate-ci.json)

The memory decision restored all game modules and runtime tests to the control. The improvement to the offline forecast observer and its test remain. All 47 offline tests also passed against this combination.

[Full development-branch CI](https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/48984527459) tested the restored Stage 4.6 runtime at `5e8a133d0bd350d066e41fb454317e74f0941e09` with 34 successful jobs and 3 conditional skips. Later changes contain documentation and evidence only. No production deployment was requested.

- [Baseline `0f6d83f7`](https://github.com/kai987/Three-Kingdoms2-King-mainland/commit/0f6d83f78dc75493ba0550cc703c29c8c0238cfa) · [Candidate `69542701`](https://github.com/kai987/Three-Kingdoms2-King-mainland/commit/69542701077c227d0f0f14127c269955c2b958f4)
- [Technical commit `5e8a133d`](https://github.com/kai987/Three-Kingdoms2-King-mainland/commit/5e8a133d0bd350d066e41fb454317e74f0941e09) · [CI job receipts](benchmarks/observer-fresh-quotes/ci.json)
- [Evidence `4bab3e8e`](https://github.com/kai987/Three-Kingdoms2-King-mainland/tree/4bab3e8eea89e83b6e07b3db316c04ea5e4e43e6/docs/benchmarks/observer-fresh-quotes) · [Reproduction instructions](benchmarks/observer-fresh-quotes/REPRODUCE.md) · [SHA-256 manifest](benchmarks/observer-fresh-quotes/SHA256SUMS)
