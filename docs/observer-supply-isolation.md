# Stage 5.4 · Which supply calculations help complete observer turns?

**Keep the Stage 5.2 runtime.** Route and capacity reuse produced the lowest July 736 median among load-qualified sessions, 1,439.65 ms. That was 66.65 ms (4.42%) faster than the 1,506.30 ms control. The fastest build was still 89.65 ms over the retention ceiling and 439.65 ms over the one-second goal. The difference was much smaller on first attempts. The data do not establish a reliable release improvement.

The [primary study](benchmarks/observer-supply-isolation/results.json) stopped on a host-load failure at turn 1. The remaining blocks were completed under a [separate descriptive plan](benchmarks/observer-supply-isolation/diagnostic.md). No timing in the continuation could qualify a new runtime. Confirmation and the 100-turn memory trial did not run. Memory acceptance is unknown.

## Design

The [preregistered protocol](benchmarks/observer-supply-isolation/protocol.md) fixes the builds, input identities, order and cutoffs. [Reproduce the measurements](benchmarks/observer-supply-isolation/REPRODUCE.md) or inspect the [computed comparisons](benchmarks/observer-supply-isolation/diagnostic.json).

| Build | Physical calculations | Seasonal evaluation |
| --- | --- | --- |
| [A · accepted](https://github.com/kai987/Three-Kingdoms2-King-mainland/commit/44321384f42a27d565bdbd5514e4b9bd64e223e4) | Existing implementation | Existing implementation |
| [R · route reuse](https://github.com/kai987/Three-Kingdoms2-King-mainland/commit/7ccd67018419ed03ea724130c3e4df293fdc531a) | Share route direction, capacity, escort trip, meals and cargo work | Existing implementation |
| [F · forecast only](https://github.com/kai987/Three-Kingdoms2-King-mainland/commit/ddffca61792f38c238e4f84516eea669048db47b) | Existing implementation | Shortcut for proven clear intervals |
| [B · Stage 5.3 combined](https://github.com/kai987/Three-Kingdoms2-King-mainland/commit/20cecb71abb178fd0928b064dcc8ae3519ec4a37) | Same as R | Same as F |

Each variant uses its own static export. The experimental work applies during an eligible read-only comparison of more than two fresh sources. Prices that depend on resources, permissions, personnel and deadlines still use live state. R bundles several physical calculations, so the results cannot separate the savings of capacity from direction, trip or cargo reuse.

We measured one Chromium 156.0.8078.4 session at a time on a ten-core Apple M1 Pro with 32 GiB RAM, macOS 27.2.1 and Pyodide 314.0.7. The timer covers the complete browser command through the UI update. Startup, restore and digest collection are outside the timer. Browser probes, native campaigns and compilation ran separately. Each matched block rotated the four builds through a balanced order. Three restored commands share a browser session. Each consecutive window starts with one restore and advances five times.

## Host conditions and exclusions

The Mac was shared. Each timed launch required at least 40% idle CPU over two seconds and a one-minute load at most 10. We discarded a whole matched block from the qualified set if any build had less than 25% idle during its session or a one-minute load above 12. Only host telemetry triggered retries. The first turn-1 block failed on A at 18.55% idle, then on F at 21.26%. That stopped the adoption decision.

Across the [primary](benchmarks/observer-supply-isolation/raw/sessions.jsonl) and [remaining](benchmarks/observer-supply-isolation/raw/remaining.jsonl) schedule we recorded 124 sessions and 452 timed commands. Seven of 24 blocks required the single permitted retry. Four blocks failed twice. These were two restores at turn 1, one restore at 721 and one consecutive window at 1. Twenty blocks met the guard. Every attempted session remains available, including failed blocks. The qualified subset can lose order balance. First attempts preserve that balance but include busy intervals.

## Restored turn medians

Values are milliseconds per full browser command. Each sample count is per build. The first series includes the original attempt in every scheduled block. The second series includes only matched blocks meeting the guard. The two series overlap.

| Turn | Series | n | A | R | F | B |
| ---: | --- | ---: | ---: | ---: | ---: | ---: |
| 1 | First | 12 | 832.55 | 837.10 | 841.20 | 826.15 |
| 1 | Qualified | 6 | 818.35 | 842.10 | 839.45 | 807.70 |
| 181 | Both | 12 | 955.50 | 948.95 | 936.15 | 948.80 |
| 721 | First | 12 | 1,366.80 | 1,351.75 | 1,379.30 | 1,353.45 |
| 721 | Qualified | 9 | 1,360.40 | 1,322.00 | 1,398.30 | 1,324.10 |
| 736 | First | 12 | 1,471.60 | 1,452.25 | 1,487.30 | 1,502.50 |
| 736 | Qualified | 12 | 1,506.30 | 1,439.65 | 1,476.05 | 1,446.25 |

### July 736 distribution and matched comparisons

| Series | Build | Mean ms | P95 and maximum ms | Faster blocks vs A |
| --- | --- | ---: | ---: | ---: |
| First | A | 1,458.3 | 1,576.9 | — |
| First | R | 1,460.2 | 1,585.1 | 2/4 |
| First | F | 1,469.7 | 1,567.8 | 1/4 |
| First | B | 1,512.9 | 1,804.9 | 0/4 |
| Qualified | A | 1,505.8 | 1,740.3 | — |
| Qualified | R | 1,453.2 | 1,564.8 | 3/4 |
| Qualified | F | 1,473.6 | 1,638.6 | 2/4 |
| Qualified | B | 1,450.1 | 1,615.0 | 2/4 |

With 12 observations the nearest-rank P95 is the maximum. Two July blocks used retries. R saved just 19.35 ms on the first-attempt pooled median, with a slightly higher mean and P95. In the qualified set every July block favored adding physical reuse to F. Every block also favored R alone over adding the clear calendar to it.

The table below uses the median of differences between paired session medians. A negative value means the first named build took less time. This estimator differs from subtracting the pooled medians above.

| July comparison | First ms | Qualified ms |
| --- | ---: | ---: |
| R − A | −1.60 | −68.30 |
| F − A | +50.30 | −24.60 |
| B − R | +56.80 | +15.20 |
| B − F | +22.90 | −17.70 |
| B − R − F + A | −8.90 | +50.60 |

## Consecutive five-turn windows

Each value is the median time per command. Both series used the same observations at turns 181, 721 and 736.

| Starting turn | Series | n | A | R | F | B |
| ---: | --- | ---: | ---: | ---: | ---: | ---: |
| 1 | First | 10 | 720.90 | 701.05 | 704.40 | 706.65 |
| 1 | Qualified | 5 | 686.10 | 684.30 | 676.40 | 686.90 |
| 181 | Both | 10 | 978.15 | 977.90 | 1,022.25 | 1,043.35 |
| 721 | Both | 10 | 1,434.80 | 1,465.05 | 1,398.60 | 1,447.00 |
| 736 | Both | 10 | 1,394.60 | 1,424.75 | 1,285.70 | 1,294.40 |

F improved the July sequence by 7.81% while R slowed it by 2.16%. At 181 the F and B medians rose 4.51% and 6.67%, exceeding the allowed 3% or 25 ms. The first of the two 181 windows accounts for much of that difference. The first 181 command performed no clear-calendar shortcuts. These timings alone cannot attribute the window slowdown to forecast work. A dedicated-host comparison would be needed to resolve the variance.

## Computation and parity

Counts below come from separate [instrumented workers](benchmarks/observer-supply-isolation/parity.json) for wide supply groups on July 736. These are function calls. One call can perform multiple operations.

| Work | A | R | F | B |
| --- | ---: | ---: | ---: | ---: |
| Directed route checks | 2,134 | 1,154 | 2,134 | 1,154 |
| Physical capacity calculations | 987 | 335 | 987 | 335 |
| Trip prices | 1,333 | 700 | 1,333 | 700 |
| Full seasonal projections | 1,206 | 1,206 | 137 | 137 |
| Planning forecast calls | 9,661 | 4,339 | 5,856 | 534 |

The 70 July supply pages still evaluated 1,910 offers. On turn 721, R reduced directed checks from 2,032 to 1,044 and capacity calculations from 915 to 319. All builds performed the same 1,056 full seasonal projections for the wide groups on that turn. The opening turn had no wide groups.

- Each build reproduced the 20 archived browser commands, 2,100 ordered AI entries, RNG state and draw counts, 669 supply pages, 6,946 offers, save and full browser-view checksums. The additional ordered hashes matched for all 735 fresh groups and 2,357 offers within those groups.
- [Route checks](benchmarks/observer-supply-isolation/differential-R.json) matched scalar results for 9,933 trip quotes, 6,263 capacity calculations, 3,390 shipments and 12,136 regional escort meal calculations. [Forecast checks](benchmarks/observer-supply-isolation/differential-F.json) matched on 9,208 clear cases and 2,264 full fallbacks. The [combined run](benchmarks/observer-supply-isolation/differential-B.json) reproduced the separate counts and earlier results.
- The [campaigns](benchmarks/observer-supply-isolation/campaigns.json) matched the archived streams over 720 continued turns and 180 opening turns, including 27 reloads per build. Desktop and emulated touch recovery each covered normal operation, missing employee, stale catalog and unknown version.
- The [R tests](benchmarks/observer-supply-isolation/local-R.txt) ran 221 cases per backend and the [F tests](benchmarks/observer-supply-isolation/local-F.txt) ran 223. Each Python run skipped four cases. Both Rust runs had no skips. Each build also passed 47 evidence checks, Rust format and crate tests, WASM verification and 24,689 reference vectors.

## Delivery

| Build | Revision | Full CI | Passed jobs | Conditional skips |
| --- | --- | --- | ---: | ---: |
| Route reuse | [7ccd6701](https://github.com/kai987/Three-Kingdoms2-King-mainland/commit/7ccd67018419ed03ea724130c3e4df293fdc531a) | [Run 49088358256](https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/49088358256) | 34 | 3 |
| Forecast only | [ddffca61](https://github.com/kai987/Three-Kingdoms2-King-mainland/commit/ddffca61792f38c238e4f84516eea669048db47b) | [Run 49090352055](https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/49090352055) | 34 | 3 |
| Retained runtime | [c721b355](https://github.com/kai987/Three-Kingdoms2-King-mainland/commit/c721b3556f567dffce04fc85fbeffcb4333bbd26) | [Run 49093731123](https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/49093731123) | 34 | 3 |

The [retained export](benchmarks/observer-supply-isolation/retained.json) matches A across all 5,137 files apart from the build identifiers in two metadata files. The Python package, WASM, worker and game assets are unchanged. The development branch contains the two isolated commits and their reproduction tools. The final tree differs from the accepted baseline only under docs. No private save, release or deployment is included.

[Evidence directory](benchmarks/observer-supply-isolation) · [SHA-256 manifest](benchmarks/observer-supply-isolation/SHA256SUMS)
