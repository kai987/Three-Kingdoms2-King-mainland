# Stage 5.5 · Shared supply evaluation and allocation

**Release verification.** This release includes the Stage 5.5 report and its original evidence directory. For the full replay checks, use a separate checkout of [the experiment at b04c3cd9](https://github.com/kai987/Three-Kingdoms2-King-mainland/tree/b04c3cd9ad89a9bcd7fe7671b163d310c9d0264e). That revision includes the earlier control files and commit ancestry required by the [reproduction steps](benchmarks/observer-supply-allocation/REPRODUCE.md). The timing results below describe those builds, before the switch to the dedicated cloud project.

**Keep the Stage 5.2 runtime.** The primary quiet-host comparison timed out. A separate comparison matched the background load of all three builds across 36 blocks. No complete matched block met the original quiet-host criteria. Treat all of the following speed measurements as diagnostic.

On restored July turn 736, C reduced the matched median from 1,423.40 to 1,359.15 ms, a saving of **64.25 ms (4.51%)**. It won all six paired session medians against the accepted build and five of six against route reuse alone. The matched P95 rose 26.70 ms. C was still 9.15 ms above the 1,350 ms retention ceiling and 359.15 ms above the one-second goal. The first-attempt median of 1,347.00 ms is sensitive to host noise and cannot override the primary decision.

**Consecutive turns tell a more mixed story.** In the windows starting at 736 the median of 15 individual commands rose 1.99%, from 1,335.60 to 1,362.20 ms. The median of the three five-command totals fell from 7,043.9 to 6,885.9 ms. The two measures answer different questions. The first describes a typical command. The second measures elapsed command time to advance five turns, excluding the harness's checks between commands.

In a [follow-up breakdown](benchmarks/observer-supply-allocation/windows.json) of those same samples, turn 738 was slower in all three pairs by 92.0, 35.8 and 45.3 ms. Turn 739 was faster in all three. The small sample cannot establish why. A future profile should compare 738 and 739 in sequence with both the accepted build and C. The [breakdown script](benchmarks/observer-supply-allocation/windows.py) adds no timing samples and has no effect on selection.

## How to read the timing results

The [original trial](benchmarks/observer-supply-allocation/results.json) stopped in the first July block. Average idle CPU was 23.20%, 17.27% and 24.64% across its three sessions, below the required 25%. On the retry A completed, then R could not start within 20 minutes. The [stop revision](https://github.com/kai987/Three-Kingdoms2-King-mainland/commit/28002d95a4401e0ed708c82406803b96dee4d32c) preserves the original log and decision. The candidate cannot advance from that trial. The eight-pair confirmation and 100-turn memory gate were not run.

A [separate schedule](benchmarks/observer-supply-allocation/matched-protocol.md) compared the same builds on the shared Mac. Its plan was recorded before reviewing the elapsed times. It required at least 25% CPU idle and one-minute load at most 12 before starting each browser. Each session had to average at least 12% idle with load at most 14. Within each matched triplet, idle fractions had to agree within six percentage points and peak loads within 2.5. The lower idle threshold accommodates concurrent work on the Mac. Matching cannot eliminate scheduling noise, thermal effects or contention. These results are diagnostic only.

Chromium 156.0.8078.4 ran serially on a 10-core Apple M1 Pro with 32 GiB RAM and Pyodide 314.0.7. Timing includes worker processing, data transfer and the UI update. Loading, restoration, profiling and hashing are outside the timer. No builds, campaign tests or profiling ran locally during timing.

The [supplement](benchmarks/observer-supply-allocation/matched.json) contains 138 completed sessions and 516 commands including retries. 36 of 36 scheduled blocks matched. 0 of those also met the original absolute limits. Every observation is retained in the [raw diagnostic log](benchmarks/observer-supply-allocation/raw/matched.jsonl). [The original trial](benchmarks/observer-supply-allocation/raw/sessions.jsonl) is separate.

## Full browser turn medians

Times are milliseconds per command. Sample counts are per build. Each restore repeats exactly the named turn. Each consecutive window advances five different turns. First attempts include the original attempt of each complete block, even on busy intervals. Matched results use the first complete passing triplet per block. The two sets overlap. A negative change indicates less time. Wins compare session medians in matched positions.

### Independent restores

| Start | Set | n | A · accepted | R · route reuse | C · allocation | C vs A | C vs R | C wins vs A |
| ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | First | 18 | 811.10 | 826.65 | 817.50 | +0.79% | -1.11% | 2/6 |
| 1 | Matched | 18 | 811.10 | 826.05 | 816.15 | +0.62% | -1.20% | 2/6 |
| 181 | First | 18 | 925.95 | 933.55 | 922.20 | -0.40% | -1.22% | 4/6 |
| 181 | Matched | 18 | 924.65 | 921.50 | 916.45 | -0.89% | -0.55% | 3/6 |
| 721 | First | 18 | 1,341.30 | 1,300.55 | 1,286.20 | -4.11% | -1.10% | 5/6 |
| 721 | Matched | 18 | 1,341.30 | 1,300.55 | 1,286.20 | -4.11% | -1.10% | 5/6 |
| 736 | First | 18 | 1,423.40 | 1,417.75 | 1,347.00 | -5.37% | -4.99% | 6/6 |
| 736 | Matched | 18 | 1,423.40 | 1,422.00 | 1,359.15 | -4.51% | -4.42% | 6/6 |

### Consecutive turns

| Start | Set | n | A · accepted | R · route reuse | C · allocation | C vs A | C vs R | C wins vs A |
| ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | First | 15 | 710.30 | 742.60 | 701.90 | -1.18% | -5.48% | 2/3 |
| 1 | Matched | 15 | 710.30 | 696.00 | 700.60 | -1.37% | +0.66% | 2/3 |
| 181 | First | 15 | 1,000.10 | 1,005.40 | 1,001.90 | +0.18% | -0.35% | 2/3 |
| 181 | Matched | 15 | 1,000.10 | 1,005.40 | 1,001.90 | +0.18% | -0.35% | 2/3 |
| 721 | First | 15 | 1,429.50 | 1,461.30 | 1,437.60 | +0.57% | -1.62% | 1/3 |
| 721 | Matched | 15 | 1,451.60 | 1,449.60 | 1,412.50 | -2.69% | -2.56% | 3/3 |
| 736 | First | 15 | 1,430.60 | 1,401.40 | 1,386.80 | -3.06% | -1.04% | 2/3 |
| 736 | Matched | 15 | 1,335.60 | 1,382.50 | 1,362.20 | +1.99% | -1.47% | 1/3 |

### July 736 distribution

| Series | Build | n | Mean ms | Median ms | P95 ms | Maximum ms |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| First | A | 18 | 1,426.79 | 1,423.40 | 1,516.10 | 1,516.10 |
| First | R | 18 | 1,430.70 | 1,417.75 | 1,562.30 | 1,562.30 |
| First | C | 18 | 1,387.41 | 1,347.00 | 1,542.80 | 1,542.80 |
| Matched | A | 18 | 1,427.09 | 1,423.40 | 1,516.10 | 1,516.10 |
| Matched | R | 18 | 1,427.94 | 1,422.00 | 1,562.30 | 1,562.30 |
| Matched | C | 18 | 1,391.98 | 1,359.15 | 1,542.80 | 1,542.80 |

With 18 or fewer observations the nearest-rank P95 equals the maximum. Restores within a session share a browser. The results describe this machine and sample, without assuming independent turns within each session.

## What the candidate does

The [study protocol](benchmarks/observer-supply-allocation/protocol.md) fixes three builds and allows only C to advance. A is the [development control](https://github.com/kai987/Three-Kingdoms2-King-mainland/commit/7b6af27902db6e7f07d5bbbc4e403b55958f5e05). Its game tree matches [main](https://github.com/kai987/Three-Kingdoms2-King-mainland/commit/99fcb7fe85ff42c923fa13a13cb8e755cbe6e925). R is the [route-only experiment](https://github.com/kai987/Three-Kingdoms2-King-mainland/commit/7ccd67018419ed03ea724130c3e4df293fdc531a) from Stage 5.4. [C](https://github.com/kai987/Three-Kingdoms2-King-mainland/commit/af3a0a8379d50ac302a40f089b108f9adc8de511) adds the following changes to R.

- Ordinary dispatches, regional purchases and granaries share the current automatic policy and eligible roster. The roster must first be large enough to release someone. The channels still apply their respective absences, reserved posts, assignments, tie breaking and defense checks. An unsuccessful granary selection uses the detailed original rejection routine to preserve the reason order.
- The read-only plan indexes active staging commitments by city, including separate reservations for repeated visits. Each channel applies its own stock, holding and safety limits. A new plan after an order or failure discards the index, policies, staffing and market snapshot references.
- Both normal and urgent granary floors include the same minimum requirement. A donor already below that minimum after commitments cannot export, so it can reject before building a full granary profile. Regional pricing checks market stock and available gold before constructing the price, in the same rejection order.
- Ordinary offers which consume only the maximum cargo use the same capacity formula without building the full report. Detailed channels retain their capacity information. Initial ordinary ranking still uses nominal losses. Final delivery still uses the dated cargo calculation.
- One synchronous group of more than two new sources can share an expected forecast for the same directed route object and start offset. This uses the full seasonal rules. Strict return projections still use their conservative offsets. The group cannot survive a committed order. There is no new native interface.

## Where the work changed

The [native profiles](benchmarks/observer-supply-allocation/raw) measured enumeration between generator yields. The [browser probes](benchmarks/observer-supply-allocation/parity.json) ran separately from timing. This table includes small and wide groups on the first July command. Counts are calls within fresh city comparisons. Inclusive timings overlap, and counts alone do not imply a latency win.

| July 736 | A | R | C |
| --- | ---: | ---: | ---: |
| General eligibility scans | 746 | 746 | 527 |
| Granary eligibility scans | 1,076 | 1,076 | 622 |
| Automatic policy calls | 3,785 | 3,785 | 1,545 |
| Granary profiles | 409 | 409 | 66 |
| Market price snapshot calls | 1,448 | 1,448 | 1,307 |
| Full load reports | 1,030 | 1,030 | 493 |
| Scalar-only load limits | 0 | 0 | 537 |
| Effective cargo checks | 1,030 | 1,030 | 1,030 |
| Expected and conservative forecast API calls | 3,335 | 3,335 | 2,176 |
| Full seasonal projection calls | 1,404 | 1,404 | 1,404 |

All three builds still evaluated the same 70 supply pages and 1,910 offers in July. The first opening turn had no fresh city groups, making it a control for incidental overhead.

### Cache-history check

The native scout ran 736, 721, 181 and 1 in one interpreter. Each browser checkpoint started in a fresh worker. On turn 181, the scout initially counted 246 full projections and the browser counted 272. On every build, [separate processes](benchmarks/observer-supply-allocation/cache_probe.py) confirmed 272 with a fresh start, 246 with the preceding checkpoints, and 272 after clearing only the route forecast cache following those checkpoints. The warm run had 26 more route cache hits. Saves and RNG matched. No benchmark session clears a game cache.

## Correctness

The [full receipts](benchmarks/observer-supply-allocation/parity.json) match the archived control for all three builds. Across 20 commands they cover 2,100 ordered AI entries, RNG state and draws, 669 supply pages, 6,946 offers, save and full view digests, plus a separate comparison of 735 fresh groups and 2,357 offers in their original order. Desktop and emulated touch recovery each matched the four existing cases.

The [independent scalar checks](benchmarks/observer-supply-allocation/differential.json) include 13,222 granary donor decisions, 7,638 ordered exclusion lists, 7,767 staging balances, 19,963 dated forecast reads and 3,375 scalar cargo limits. The [campaign streams](benchmarks/observer-supply-allocation/campaigns.json) matched across 720 continued turns and 180 opening turns with 27 reloads per build.

[Local candidate checks](benchmarks/observer-supply-allocation/local-C.txt) covered 224 cases per backend, with four Python skips and no Rust skips, 47 evidence tests, Rust formatting and crate tests, a reproducible WASM build and 24,689 WASM reference vectors. The targeted tests exercise same-turn repricing, military assignments, reserved officers, staging expiry and retreat, winter ice, return offsets, cargo limits, market rejection order and interrupted reads.

## Delivery

| Build | Revision | Full CI | Passed jobs | Conditional skips |
| --- | --- | --- | ---: | ---: |
| Candidate | [af3a0a83](https://github.com/kai987/Three-Kingdoms2-King-mainland/commit/af3a0a8379d50ac302a40f089b108f9adc8de511) | [Run 49101335390](https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/49101335390) | 34 | 3 |
| Retained runtime | [d0d4d6cc](https://github.com/kai987/Three-Kingdoms2-King-mainland/commit/d0d4d6cc8c96d94aa84c302bb95ac31b0e8b1a9c) | [Run 49117024669](https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/49117024669) | 34 | 3 |

The [retained export](benchmarks/observer-supply-allocation/retained.json) matches the accepted control apart from the two files carrying build identifiers. The Python package, WASM, worker and game assets are unchanged. The candidate remains available at its exact revision on the development branch. The branch tip differs from A only under docs. No private saves, main update or deployment are included.

[Reproduction steps](benchmarks/observer-supply-allocation/REPRODUCE.md) · [Evidence directory](benchmarks/observer-supply-allocation) · [SHA-256 manifest](benchmarks/observer-supply-allocation/SHA256SUMS)
