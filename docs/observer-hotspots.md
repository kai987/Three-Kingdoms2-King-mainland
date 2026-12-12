# Stage 4.5 · July turn 736 and generated officer references

**Keep the generated officer key change on the development branch.** The independent July test saved 41.45 ms at the median (2.76%) and 17.36 ms at the mean. The candidate won six of eight pairs. P95 rose by 5.1 ms (0.32%), and the maximum rose by 54.8 ms (3.38%). The early window starting at turn 1 slowed by 11.05 ms. These increases are within the frozen tolerances. The gains in this run apply to typical latency on this host. They do not establish a worst-case improvement.

**Sub-second July remains open.** None of the 36 restored July observations per build finished below 1,000 ms. Starting at the confirmed candidate median of 1,458.30 ms, the target needs a further reduction of more than 458.30 ms, approximately 31.43%.

## Where July spends time

These are exclusive times within a single instrumented Stage 4.4 control command in the static browser application. The first column of timings comes from the broad [phase probe](benchmarks/observer-hotspots/raw/phases-A.json). The uninstrumented comparison below determines speed.

| Phase | ms |
| --- | ---: |
| Transport scheduling | 560.8 |
| Remaining strategic AI | 398.0 |
| Economic planning | 190.5 |
| Other simulation, including arrivals | 133.8 |
| Building the view | 111.5 |
| State validation | 94.7 |
| Response encoding | 53.8 |
| Transaction snapshot | 24.8 |
| Other worker dispatch and packing | 13.9 |

The broad worker clock covers 1,581.8 ms of this 1,668.3 ms instrumented command. It includes 72 transport calls and 82 economic plans. The remaining 86.5 ms covers the browser handoff and main-thread work. The response and its rendering must still be included in full-turn latency.

Separate [strategic timers](benchmarks/observer-hotspots/raw/owners-A.json) measured 551.8 ms in candidate page evaluation, 110.6 ms in arrivals and 81.4 ms in military provisioning. The [supply breakdown](benchmarks/observer-hotspots/raw/offers-A.json) recorded 67.7 ms for the lane cache and page assembly, 66.1 ms for source personnel and policy, 48.3 ms for route search and preparation, 44.9 ms for cargo delivery and 63.3 ms for expected and conservative seasonal projection combined. Their clocks include instrumentation overhead. The probes overlap and should be read separately.

The [function trace](benchmarks/observer-hotspots/raw/functions-A.json) recorded 20,030 leg-part reads, 12,117 planning forecast lookups and 1,800 seasonal projections across the turn. Those counts include lookups that already hit caches. The supply probe matched the same 83 route batches, including source counts and output counts, on both builds. The existing 70 decision pages for July still contained 1,910 logical offers.

## The tested change

Repeated generated-officer parsing stood out in the [allocation profile](benchmarks/observer-hotspots/raw/sites-736-A.json). Its callers span sorting, payroll, officer details and saved-reference checks. The prototype shares an immutable numeric sort key for each canonical spelling. It reuses the existing validation grammar and range. Only exact built-in strings of length 12 or 13 enter its 1,024-entry LRU. It can retain negative answers for malformed strings of those lengths. No entry depends on the current campaign, officer attributes or ownership. Oversized inputs and string subclasses bypass the cache. Historical integer keys use their original numeric ordering.

The July trace contained 48,589 lookups, including 22,151 sort calls. It recognized 25,865 generated references with 487 distinct IDs. Replaying the two input groups in a warm worker took 31.5 ms on A and 11.0 ms on B at the median of five repetitions. This diagnostic measures only the lookup work. [A](benchmarks/observer-hotspots/raw/references-A.json) · [B](benchmarks/observer-hotspots/raw/references-B.json)

July allocator calls dropped from 3,773,347 to 3,552,858. Across all 20 turns they dropped from 51,711,528 to 48,725,350. The allocation count includes resizes and does not measure retained memory.

## Complete Chromium turns

The control was the retained Stage 4.4 development build. Both static exports used Pyodide 314.0.7 with CPython 3.14.2, the same game WASM and Chromium 156.0.8078.4 on one Apple M1 Pro. Only officers.py differed inside the exported Python archive. The worker and interpreter binaries matched. [Build hashes](benchmarks/observer-hotspots/builds.json) · [Frozen protocol](benchmarks/observer-hotspots/protocol.txt)

Five consecutive turns per session, two counterbalanced sessions per build per checkpoint. Positive savings indicate a shorter median.

| First turn | Control ms | Candidate ms | Time saved | Allocation calls A | Allocation calls B |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 669.45 | 680.50 | -1.65% | 8,185,231 | 8,183,459 |
| 181 | 1006.20 | 990.70 | +1.54% | 11,006,834 | 10,529,624 |
| 721 | 1516.25 | 1460.90 | +3.65% | 16,308,986 | 15,018,628 |
| 736 | 1440.20 | 1433.00 | +0.50% | 16,210,477 | 14,993,639 |

The separate July test restores the same turn before each command, with three restores per fresh session. Times include the complete command through render. Loading and hashing are outside the clock. All samples are included. At 12 samples the nearest-rank P95 equals the maximum.

| Stage | Build | n | Median ms | Mean ms | P95 ms | Maximum ms | Paired wins |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Screen | Control | 12 | 1507.50 | 1512.52 | 1633.90 | 1633.90 | — |
| Screen | Candidate | 12 | 1457.50 | 1480.48 | 1618.40 | 1618.40 | 3/4 |
| Confirm | Control | 24 | 1499.75 | 1507.55 | 1614.70 | 1622.10 | — |
| Confirm | Candidate | 24 | 1458.30 | 1490.19 | 1619.80 | 1676.90 | 6/8 |

The confirmation medians at restore positions one, two and three were 1,613.00, 1,415.25, 1,499.75 ms on A and 1,593.35, 1,388.05, 1,455.70 ms on B. All positions are included in the pooled result.

## Correctness and limits

All 2,100 AI actions and all 669 ordered supply pages (6,946 offers) matched over the four five-turn replays. The baseline matched the retained Stage 4.4 traces independently. RNG state and draw count, save checksums and reconstructed browser views matched exactly. Each of the 80 consecutive timed commands matched the expected save and view. Every timed July restore matched the expected save.

The namespace test compared all 1,000,000 valid generated IDs and 892 additional boundary cases. The Python backend ran 179 targeted tests with two skips, and Rust passed all 179. The WASM test passed 24,689 Python reference vectors. [Namespace check](benchmarks/observer-hotspots/namespace.json) · [Local checks](benchmarks/observer-hotspots/local-checks.txt) · [Recomputed results](benchmarks/observer-hotspots/results.json)

Both builds matched after 100 consecutive memory-test turns, compact reloads and scenario switching. Peak aggregate browser process RSS was 2144.6 MiB on A and 2184.9 MiB on B. Maximum linear memory capacity was 281.0 and 281.0 MiB. Desktop and emulated touch checks passed after a worker restart and three injected response failures.

The [two native campaigns](benchmarks/observer-hotspots/campaigns.json) matched for all 720 and 180 turns, including 27 annual or final reloads. Each scenario has one archived copy of its two byte-identical streams. This host used loopback browser builds and native campaign replays. Public network startup and physical phones were outside the experiment.

## Delivery

[Full development-branch CI](https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/48958337425) tested the retained candidate at `570f4b44a088bfb7e98569fb8208421f06d0bcb7` with 34 successful jobs and 3 conditional skips. Later changes contain documentation and evidence only. No production deployment was requested.

- [Baseline `e0eb79d6`](https://github.com/kai987/Three-Kingdoms2-King-mainland/commit/e0eb79d6d087c3c61d38771190a617f562fb550c) · [Candidate `23aaefc8`](https://github.com/kai987/Three-Kingdoms2-King-mainland/commit/23aaefc8202a212e7718cedc19c230d41d466c5e)
- [Technical commit `570f4b44`](https://github.com/kai987/Three-Kingdoms2-King-mainland/commit/570f4b44a088bfb7e98569fb8208421f06d0bcb7) · [CI job receipts](benchmarks/observer-hotspots/ci.json)
- [Evidence `427b2bad`](https://github.com/kai987/Three-Kingdoms2-King-mainland/tree/427b2bad192124f850d96d7641e75c18d0dd8933/docs/benchmarks/observer-hotspots) · [Reproduction instructions](benchmarks/observer-hotspots/REPRODUCE.md) · [SHA-256 manifest](benchmarks/observer-hotspots/SHA256SUMS)
