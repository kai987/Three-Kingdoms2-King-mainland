# Stage 4.6 · Supply source, route and seasonal forecast reuse

**Retain the candidate on the development branch.** For July turn 736, the independent comparison reduced median latency by 44.80 ms (3.03%), mean latency by 47.01 ms and P95 by 77.50 ms. Seven of eight paired sessions favored the candidate. The initial screen showed a larger 9.43% gain against a slower control. Use the 24-restore confirmation for the performance estimate.

**The improvement was uneven.** Turn 1's window slowed by 20.45 ms (3.07%), within its 25 ms tolerance. Turn 721's window slowed by 32.00 ms (2.22%), within its 3% tolerance. The windows at 181 and 736 were faster. The candidate median was lower at each of the three restore positions in confirmation. No restored July command finished in under a second. Reaching that goal still requires a reduction of more than 433.85 ms from the 1,433.85 ms median, about 30.26%.

## Complete browser measurements

Counterbalanced five-turn windows. Each median covers ten commands per build at each checkpoint. Positive savings mean a shorter median. The window starting at 736 also includes turns 737 through 740.

| First turn | Control ms | Candidate ms | Time saved | Window gate |
| ---: | ---: | ---: | ---: | --- |
| 1 | 665.05 | 685.50 | -3.07% | Pass |
| 181 | 969.95 | 967.25 | +0.28% | Pass |
| 721 | 1438.40 | 1470.40 | -2.22% | Pass |
| 736 | 1478.55 | 1361.60 | +7.91% | Pass |

The isolated July test restores the same save before each command. The clock includes simulation, validation, response processing, view reconstruction and rendering. Loading and checking the result take place outside the timing interval. All samples are included. At 12 observations nearest-rank P95 is the maximum.

| July stage | Build | n | Median ms | Mean ms | P95 ms | Maximum ms | Paired wins |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Screen | Control | 12 | 1586.95 | 1568.04 | 1795.40 | 1795.40 | — |
| Screen | Candidate | 12 | 1437.25 | 1463.37 | 1640.20 | 1640.20 | 4/4 |
| Confirm | Control | 24 | 1478.65 | 1501.72 | 1661.70 | 1830.90 | — |
| Confirm | Candidate | 24 | 1433.85 | 1454.71 | 1584.20 | 1633.40 | 7/8 |

The two loopback exports used the same Apple M1 Pro, Chromium 156.0.8078.4, stock Pyodide 314.0.7 with CPython 3.14.2 and the same game WASM. Only eight modules in the Python package differed. Outside the ZIP, only the two manifests changed. [Frozen gates](benchmarks/observer-supply-reuse/protocol.txt) · [Build hashes](benchmarks/observer-supply-reuse/builds.json) · [Recomputed results](benchmarks/observer-supply-reuse/results.json)

## What changed in the candidate

1. Within one unchanged plan, ordinary shipments and regional purchases share automatic escort eligibility. Granary, ordinary and regional channels can reuse the source dispatch blocker. Each quote still applies its own absence list, reservations, capacity and tie order. Guard strength can only fall as a larger escort leaves. Testing the lightest eligible escort therefore establishes whether any of the remaining escorts can pass. Replanning discards these shared facts, including after a partial transaction.
2. Direct routes consult the existing ordered adjacency for the current graph. Water transport batches derive the two orientations of each active water link once per graph. A new graph is used for changed road sets, dates or movement conditions. Each query checks direction, current ownership, policy and permission. The return route is still priced separately.
3. Seasonal calculations reuse immutable clipped route sections, weighted rates for equal public distributions, and pure arithmetic on remaining work, time until the boundary and the complete rate. Only unchanged, unfrozen steps use the last shortcut. Current snow and ice, conservative weighting and the actual return start day are evaluated before reuse. Visible changes and frozen conditions take the original calculation. Caches have explicit limits of 1,024 clipped sections, 2,048 rate entries and 4,096 arithmetic steps.

## July work counts

| Operation | Control | Candidate |
| --- | ---: | ---: |
| Dispatch blockers | 3,526 | 1,558 |
| Basic officer eligibility | 677 | 764 |
| Reserved-for-war lookups | 826 | 768 |
| Escort defence checks | 2,008 | 687 |
| Policy checks on routes | 5,928 | 3,088 |
| Route batches searched | 38 | 38 |
| Safe alternative requests | 2,334 | 2,334 |
| Seasonal projections | 1,800 | 1,800 |
| Seasonal interval visits | 20,513 | 20,513 |

Basic eligibility calls increased because the shared source scan can happen before a channel rejects a small roster. The fall in guard checks is larger. These counts measure different work and should not be added as if each call had equal cost.

| Pure lookup | Hits | Misses | Hit rate |
| --- | ---: | ---: | ---: |
| `_normal_step` | 16,145 | 4,099 | 79.8% |
| `_clipped_parts` | 9,153 | 290 | 96.9% |
| `_rates` | 1,593 | 203 | 88.7% |

All 20,513 interval visits were preserved. Of those, 269 used visible adjustments and 20,244 used the unfrozen normal step. July allocation requests including resizes fell from 3,553,926 to 3,393,901. Across the four windows they fell from 48,731,594 to 46,502,176. The request count does not measure live memory.

## Profile and remaining costs

The following exclusive timer readings come from a separate instrumented offer replay per build. They locate work within supply pages. Probe overhead and other local checks can affect these readings. Only the complete uninstrumented sessions above determine the decision.

| Work inside supply pages | Control ms | Candidate ms |
| --- | ---: | ---: |
| source personnel and policy | 65.2 | 62.5 |
| route search and preparation | 48.2 | 46.5 |
| legal route alternatives | 24.1 | 24.5 |
| seasonal projection/expected | 47.6 | 31.8 |
| seasonal projection/conservative | 21.4 | 14.4 |
| physical input construction | 17.3 | 13.2 |
| lane cache and page assembly | 66.6 | 70.3 |
| cargo delivery | 44.7 | 46.2 |
| granary quote assembly | 36.1 | 39.1 |

The largest remaining candidate-page costs include assembling offers and checking source personnel and policy. The regional, ordinary and granary rules remain distinct. The joint experiment does not establish how much of the end-to-end gain came from any one change. [Probe details](benchmarks/observer-supply-reuse/profiles.json) · [Control work](benchmarks/observer-supply-reuse/raw/work-A.json) · [Candidate work](benchmarks/observer-supply-reuse/raw/work-B.json)

## Correctness and limits

July retained 70 decision pages, 1,910 offers and 107 AI actions. Across 20 browser turns, all 2,100 ordered AI actions, 669 supply pages and 6,946 offers matched, including alternatives and rejection receipts. RNG state, draw count, saves and reconstructed browser views matched exactly. Baseline receipts also matched the Stage 4.5 archive. All 80 consecutive timed commands matched expected saves and views. Each restored July observation matched the expected save.

The [512 source cases](benchmarks/observer-supply-reuse/eligibility.json) matched the original ordinary and regional functions. [3,600 seasonal comparisons](benchmarks/observer-supply-reuse/seasons.json) matched all outputs and 434,025 cumulative meals, including 1,178 forecasts with freeze exposure and 22 bounded projections. The natural July trace had no frozen rate. The synthetic cases supply additional boundary coverage.

Rust passed all 187 focused tests. The Python backend passed 183 with four skips. The browser WASM passed all 24,689 Python reference vectors. [Local checks](benchmarks/observer-supply-reuse/local-checks.txt)

Both builds matched after 100 consecutive memory-test turns, compact reloads and a scenario switch. Peak aggregate browser process RSS was 2034.5 MiB on A and 2118.8 MiB on B. Maximum WASM capacity was 281.0 and 281.0 MiB. Desktop and touch-emulated recovery passed following a worker restart and three injected response failures.

The [two native campaigns](benchmarks/observer-supply-reuse/campaigns.json) matched for all 720 and 180 turns, including 27 annual or final reloads. Each scenario has one archived copy of its two byte-identical streams. This host used loopback browser builds and native campaign replays. Public network startup and physical phones were outside the experiment.

## Delivery

[Full development-branch CI](https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/48967513938) tested the retained candidate at `1bed47d9c2c58871baaa64df9dd54ccc4b8f6464` with 34 successful jobs and 3 conditional skips. Later changes contain documentation and evidence only. No production deployment was requested.

- [Baseline `a41e8b4e`](https://github.com/kai987/Three-Kingdoms2-King-mainland/commit/a41e8b4e46e7373828b5ff44303c92f244681ce1) · [Candidate `70b153f1`](https://github.com/kai987/Three-Kingdoms2-King-mainland/commit/70b153f1e872d337ec0d5a240a344033f27529b1)
- [Technical commit `1bed47d9`](https://github.com/kai987/Three-Kingdoms2-King-mainland/commit/1bed47d9c2c58871baaa64df9dd54ccc4b8f6464) · [CI job receipts](benchmarks/observer-supply-reuse/ci.json)
- [Evidence `494eb925`](https://github.com/kai987/Three-Kingdoms2-King-mainland/tree/494eb9259ba50880cc70a11457525b35ec643997/docs/benchmarks/observer-supply-reuse) · [Reproduction instructions](benchmarks/observer-supply-reuse/REPRODUCE.md) · [SHA-256 manifest](benchmarks/observer-supply-reuse/SHA256SUMS)
