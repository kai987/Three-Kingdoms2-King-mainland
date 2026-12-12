# Stage 4.7 · Incremental supply offers and ordered rejection counts

**Keep the Stage 4.6 runtime.** The same-save comparison of July turn 736 fell from 1,472.30 to 1,453.20 ms. The 19.10 ms gain (1.30%) cleared the 1.25% median threshold, but the candidate won only two of four paired sessions. Three wins were required. The mean fell by 38.96 ms. P95 rose by 14.80 ms (0.90%) and remained within tolerance.

**Timing is inconclusive.** The four changes in session medians, expressed as milliseconds saved, were +176.7, −0.4, −8.3 and +13.9. All four wider windows passed their tolerances, including a 6.00% gain in the five-turn window starting at 736. A run of five different turns measures a different workload from restoring July turn 736. The frozen rule stops here. No confirmation round or additional latency samples were taken. The 1,350 ms engineering goal and the sub-second objective remain open.

The prototype and focused tests are available in the candidate commit. The following technical commit restores the accepted runtime and test tree before CI. Full CI therefore covers the retained revision. The prototype was checked with focused local suites, browser replays, synthetic changes and the native campaigns described below.

## Complete browser measurements

Counterbalanced five-turn windows. Each median covers ten commands per build at each checkpoint. Positive savings mean a shorter median. The window starting at 736 also includes turns 737 through 740.

| First turn | Control ms | Candidate ms | Time saved | Window gate |
| ---: | ---: | ---: | ---: | --- |
| 1 | 700.75 | 709.05 | -1.18% | Pass |
| 181 | 1014.55 | 964.45 | +4.94% | Pass |
| 721 | 1494.40 | 1405.70 | +5.94% | Pass |
| 736 | 1508.35 | 1417.90 | +6.00% | Pass |

For an additional check, pair each command with the same block and turn on the other build. Positive differences favor the candidate. The table below takes the median after pairing, so it can differ from subtracting the two medians above.

| First turn | Faster commands | Median paired saving in ms |
| ---: | ---: | ---: |
| 1 | 5/10 | -1.10 |
| 181 | 8/10 | +24.25 |
| 721 | 9/10 | +32.65 |
| 736 | 7/10 | +86.35 |

The isolated July test restores the same save before each command. The clock includes simulation, validation, response processing, view reconstruction and rendering. Loading and checking the result take place outside the timing interval. All samples are included. At 12 observations nearest-rank P95 is the maximum.

| July stage | Build | n | Median ms | Mean ms | P95 ms | Maximum ms | Paired wins |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Screen | Control | 12 | 1472.30 | 1478.48 | 1640.90 | 1640.90 | — |
| Screen | Candidate | 12 | 1453.20 | 1439.53 | 1655.70 | 1655.70 | 2/4 |

The two loopback exports used the same Apple M1 Pro, Chromium 156.0.8078.4, stock Pyodide 314.0.7 with CPython 3.14.2 and the same game WASM. Only four modules in the Python package differed. Outside the ZIP, only the two manifests changed. [Frozen gates](benchmarks/observer-offer-assembly/protocol.txt) · [Build hashes](benchmarks/observer-offer-assembly/builds.json) · [Recomputed results](benchmarks/observer-offer-assembly/results.json)

## What changed in the candidate

1. The scheduler still rechecks each changed source and destination. It keeps complete groups of neighboring entries in budget iteration order, so it can reuse their offers and combined rejection counts. It rereads incomplete groups. The width is the integer square root of the source count, with a minimum of one.
2. A changed source invalidates its group for each target. A changed target, demand or command-book threshold invalidates that destination’s summaries. A different source sequence flushes the groups. Reverse-route changes invalidate the affected pair and group. Weather, route-book replacement, failed orders and wider commitments can invalidate the entire cache. Its lifetime ends with the recovery phase.
3. Immutable demand objects format their key once. The recovery pass starts in its constructor, so its first plan avoids a duplicate reset. Only a recorder needs the set of executable demand identifiers. Checked counts and failure ordering still feed the scheduler. Pages with no city demand skip the city provider and keep the military and transshipment paths.

## July work counts

These are operation counts for turn 736. The three middle rows each change one component on the control in a disposable browser worker. Formatting and assembly savings overlap. Only the combined candidate received full latency testing.

| Component | Plan resets | Formatted keys | Demand comparisons | Page counter updates | Individual source reads |
| --- | ---: | ---: | ---: | ---: | ---: |
| Control | 46 | 28,324 | 17,774 | 22,083 | 22,395 |
| scheduler | 34 | 27,921 | 17,774 | 22,083 | 22,395 |
| key | 46 | 990 | 17,774 | 22,083 | 22,395 |
| assembly | 46 | 6,826 | 1,966 | 585 | 10,378 |
| Combined | 34 | 990 | 1,966 | 585 | 10,378 |

All 330 destination evaluations still had at least one source to price. Of these, 75 needed every source, 128 needed a single source and 127 needed two. Both builds freshly priced 4,621 source and destination pairs and reused 17,774. The page counter measures bulk updates. The grouped implementation still sums individual rejection reasons when rebuilding groups.

July allocation requests including resizes went from 3,394,056 to 3,358,674. Across the four windows they went from 46,503,035 to 46,240,741. These requests include transient objects. Browser process and linear memory are reported separately.

## Profile and remaining costs

The following exclusive timer readings come from a separate instrumented offer replay per build. They locate work within supply pages. Probe overhead and other local checks can affect these readings. Only the complete uninstrumented sessions above determine the decision.

| Work inside supply pages | Control ms | Candidate ms |
| --- | ---: | ---: |
| source personnel and policy | 65.4 | 63.2 |
| route search and preparation | 46.2 | 48.5 |
| legal route alternatives | 24.4 | 24.6 |
| seasonal projection/expected | 31.8 | 31.9 |
| seasonal projection/conservative | 11.0 | 15.4 |
| physical input construction | 14.1 | 13.8 |
| lane cache and page assembly | 74.0 | 33.3 |
| cargo delivery | 47.0 | 46.6 |
| granary quote assembly | 39.5 | 38.1 |

Turns 1–5 had no city targets on any of their 29 supply pages. They provide no opportunity for city block reuse. Source checks and route preparation still take place on the fresh quotes. [Work counts](benchmarks/observer-offer-assembly/profiles.json) · [Control pages](benchmarks/observer-offer-assembly/raw/work-736-A.json) · [Candidate pages](benchmarks/observer-offer-assembly/raw/work-736-B.json)

## Correctness and limits

July retained 70 decision pages, 1,910 offers and 107 AI actions. Across 20 browser turns, all 2,100 ordered AI actions, 669 supply pages and 6,946 offers matched, including alternatives and rejection receipts. RNG state, draw count, saves and reconstructed browser views matched exactly. Baseline receipts also matched the Stage 4.6 archive. All 80 consecutive timed commands matched expected saves and views. Each restored July observation matched the expected save.

A [synthetic comparison](benchmarks/observer-offer-assembly/differential.json) ran both committed implementations through 1,024 pages and 4,172 destination evaluations. All 90,290 returned offers and 37,548 rejection entries matched in order. It varied budgets, reservations, reverse blocks, deadlines, failed orders, source order and book thresholds. Real AI outcomes were checked separately.

The Rust backend passed all 189 focused tests. The Python backend passed 185 with four skips. The browser WASM passed all 24,689 Python reference vectors. [Local checks](benchmarks/observer-offer-assembly/local-checks.txt)

Both builds matched after 20 consecutive memory-test turns, compact reloads and a scenario switch. Peak aggregate browser process RSS was 2060.8 MiB on A and 2006.7 MiB on B. Maximum WASM capacity was 234.1 and 234.1 MiB. Desktop and touch-emulated recovery passed following a worker restart and three injected response failures.

The 20-turn memory diagnostic is the shorter check required after a failed screen. The 100-turn criterion was left untested.

The [two native campaigns](benchmarks/observer-offer-assembly/campaigns.json) matched for all 720 and 180 turns, including 27 annual or final reloads. Each scenario has one archived copy of its two byte-identical streams. This host used loopback browser builds and native campaign replays. Public network startup and physical phones were outside the experiment.

## Delivery

[Full development-branch CI](https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/48977523870) tested the restored Stage 4.6 runtime at `a122bda6c37f1369db7d789fd8b6a783c68d09c1` with 34 successful jobs and 3 conditional skips. Later changes contain documentation and evidence only. No production deployment was requested.

- [Baseline `7c3a4b75`](https://github.com/kai987/Three-Kingdoms2-King-mainland/commit/7c3a4b75b8dbaca821777974af971cf0ba673447) · [Candidate `73af3af8`](https://github.com/kai987/Three-Kingdoms2-King-mainland/commit/73af3af8ce5753d3d43b01f266fb991fca65c938)
- [Technical commit `a122bda6`](https://github.com/kai987/Three-Kingdoms2-King-mainland/commit/a122bda6c37f1369db7d789fd8b6a783c68d09c1) · [CI job receipts](benchmarks/observer-offer-assembly/ci.json)
- [Evidence `af035d32`](https://github.com/kai987/Three-Kingdoms2-King-mainland/tree/af035d32675013595f9fe8c3578c71d750969824/docs/benchmarks/observer-offer-assembly) · [Reproduction instructions](benchmarks/observer-offer-assembly/REPRODUCE.md) · [SHA-256 manifest](benchmarks/observer-offer-assembly/SHA256SUMS)
