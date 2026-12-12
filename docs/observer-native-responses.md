# Stage 4.0 · Compact observer replies for the local Python server

**Retain the implementation for local HTTP play.** The independent July test saved 142.30 ms at the median (10.94%), won seven of eight sessions, and lowered the mean, P95 and maximum. The confirmed median of **1,158.45 ms** clears 1,400 and 1,200 ms. It still needs more than 158.45 ms to reach sub-second play, or 208.45 ms to go below 950 ms. These timings apply to the loopback launcher with the Python reference backend. The static web engine already used compact responses and has a separate performance baseline.

## Public observer command

Fresh Python servers and Chromium sessions loaded the same seed 850501 checkpoint for turn 736, with three independent restores per session. The timer included authoritative simulation, state validation, encoding, HTTP, browser decoding, full view reconstruction and rendering. Save and view hashing ran afterwards. This measures a turn after loading an observer save. The load itself primes the cache and is outside that timer. [Frozen protocol](benchmarks/observer-native-responses/protocol.txt) · [Recomputed results](benchmarks/observer-native-responses/results.json)

| Stage | Restores per build | Paired wins | Median, ms | Mean, ms | P95, ms | Maximum, ms |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Initial screen | 12 | 4/4 | 1,340.60 → 1,044.95 | 1,332.97 → 1,083.58 | 1,494.00 → 1,235.50 | 1,494.00 → 1,235.50 |
| Independent confirmation | 24 | 7/8 | 1,300.75 → 1,158.45 | 1,418.67 → 1,225.26 | 1,997.70 → 1,929.00 | 2,652.80 → 1,966.70 |

Both gates passed separately. The first screen's 22.05% gain was larger than the independent estimate. The slowest confirmed compact reply took nearly two seconds. The reported P95 uses nearest rank, and all scheduled measurements count. [Screen](benchmarks/observer-native-responses/raw/screen.json) · [Confirmation](benchmarks/observer-native-responses/raw/confirm.json)

## Consecutive turns and exact behavior

Each starting point ran twice for five turns per build in counterbalanced order. Medians combine the ten observations for that checkpoint. The regression ceiling was the original control median plus the larger of 25 ms and 3%. Turn 736 in this table includes the four following turns, which explains why its median differs from the single-turn gate.

| Starting turn | Baseline ms | Compact ms | Reduction | Ordered AI entries | Ranked pages |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 1,093.95 | 801.65 | 26.72% | 510 | 29 |
| 181 | 941.75 | 741.75 | 21.24% | 533 | 112 |
| 721 | 1,307.95 | 998.40 | 23.67% | 534 | 257 |
| 736 | 1,233.80 | 1,003.35 | 18.68% | 523 | 271 |

All 2,100 chronological actions and orders, 669 ranked pages, ordered rejections, alternatives and decision digests matched over 20 distinct turns. Browser checks compared canonical full-view hashes after reconstruction, per-turn save checksums and RNG state and draw count at equivalent session revisions. The July turn ended at state 344408182 after 59,116 RNG draws with save SHA-256 `8e34b6a671fbb52490955bbbfd29324d374b27a3d89d903307ec4c01b95d5846`. The receipt harness separately repeated the original four sequences with the candidate's response-encoding context active. [Control](benchmarks/observer-native-responses/raw/orders-A.json) · [Candidate](benchmarks/observer-native-responses/raw/orders-B.json) · [All session samples](benchmarks/observer-native-responses/raw/)

## What the client and server share

The UI sends an optional `X-TK2-Observer-View` header when it can reconstruct shared rows. Starting an observer campaign or loading an observer save primes the tab. The server checks the header before running the command. The cache holds two immutable catalog entries per format and a shared scenario token. Current campaign data is sent each time. Route reuse requires the same existing quote token. Convoy and employee references resolve within that single packet. The server checks the resulting player so a normal player save still gets a full response.

The game session holds its existing reentrant lock while it executes, packs and encodes. This allows the encoder to reference the live ledger before the next mutation. Gzip compression and socket writes happen after the lock is released. Legacy clients, raw saves and plain state reads keep the original response. If a successful reply cannot be decoded or hydrated, the UI clears the cache and performs a single ordinary state read. It never resubmits the order. A missing cache, malformed JSON and reloading a compact save were exercised on desktop and touch-emulated Chromium. [Native desktop](benchmarks/observer-native-responses/raw/desktop.json) · [Native touch](benchmarks/observer-native-responses/raw/touch.json)

## Cost of the response

| July metric, separate diagnostic medians | Full | Compact |
| --- | ---: | ---: |
| Bytes after decoding | 18,446,475 | 5,323,138 |
| Compressed response bytes | 3,147,167 | 595,409 |
| Server pack | 0 ms | 1.62 ms |
| Server JSON serialization | 119.25 ms | 33.75 ms |
| Server gzip | 77.76 ms | 15.19 ms |
| Response transfer span | 29.20 ms | 5.40 ms |
| Browser Response.json including body consumption | 116.80 ms | 26.90 ms |
| View reconstruction | 0 ms | 25.90 ms |
| Rendering | 40.40 ms | 33.20 ms |

The wire payload shrank 81.1%. The integrated encoder can refer to the live convoy ledger and employee register under the session lock, which accounts for the smaller payload compared with the initial detached-view estimate of 6,105,825 bytes. Server and browser measurements use separate sets of three restores. Transfer overlaps body consumption. The gate measures the actual total. The diagnostic driver initially encoded the save request as escaped ASCII, exceeding the server's 2 MiB input limit before the first measurement. Using the browser's compact UTF-8 JSON format fixed the driver. [Control server](benchmarks/observer-native-responses/raw/server-A.json) · [Compact server](benchmarks/observer-native-responses/raw/server-B.json) · [Browser details](benchmarks/observer-native-responses/raw/details-B.json)

## Longer sequence, compatibility and remaining latency

The two local sessions advanced 100 consecutive turns each from turn 736. Every corresponding RNG and checksum matched. Server RSS sampled after each turn peaked at 1,176.0 MiB on control and 1,099.7 MiB on compact. Final samples were 1,001.2 and 1,029.8 MiB respectively. Approximate browser JS heap samples peaked at 229.9 and 201.3 MiB. One session per build gives limited evidence about lifetime memory use. [Control series](benchmarks/observer-native-responses/raw/memory-A.json) · [Compact series](benchmarks/observer-native-responses/raw/memory-B.json)

The rebuilt static worker independently passed desktop and touch-emulated recovery for missing employee references, an evicted catalog and an unsupported reply version. Each injected failure used one POST and one full read. Restoring into a new worker produced the same next-turn checksum as the local launcher. No physical handset was tested. [Static build](benchmarks/observer-native-responses/worker-build.json) · [Desktop](benchmarks/observer-native-responses/raw/worker-desktop.json) · [Touch](benchmarks/observer-native-responses/raw/worker-touch.json)

Seven of the 24 compact confirmation turns ran below one second. The next performance decision for the static site is still a separate interpreter experiment. The exporter pins Pyodide 314.0.7 and verifies asset digests. Its [recorded configuration](benchmarks/observer-runtime-architecture/integrity-A.json) uses CPython 3.14.2 without pymalloc. Testing a different allocator would require a matching, reproducible wasm32 toolchain and separate verified asset set. No alternative interpreter was built or timed here. The local response measurement supports no speed claim for the existing GitHub Pages build.

## Verification and revisions

The native benchmark ran on an Apple M1 Pro, Chromium 156.0.8078.4 and Python 3.14.2 with `MARCH_CORE_BACKEND=python`. All 48 focused local tests passed under each backend setting, and all three Node transport suites passed. The full development-branch workflow completed on the measured implementation with 34 successful jobs and 3 conditional skips. The evidence and report commits only add documentation and benchmark files. [Local test results](benchmarks/observer-native-responses/local-checks.json) · [Workflow](https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/48932737319) · [Job receipts](benchmarks/observer-native-responses/ci.json)

- [Control `790b47442ff0af98285e394538da70aa1c8b60fb`](https://github.com/kai987/Three-Kingdoms2-King-mainland/commit/790b47442ff0af98285e394538da70aa1c8b60fb)
- [Measured and CI-verified implementation `a04367fa8b34f22622070229fdabd42b7ed80f1e`](https://github.com/kai987/Three-Kingdoms2-King-mainland/commit/a04367fa8b34f22622070229fdabd42b7ed80f1e)
- [Immutable evidence `b9b8283588768a0ba47d1658df2d32fd68b87088`](https://github.com/kai987/Three-Kingdoms2-King-mainland/tree/b9b8283588768a0ba47d1658df2d32fd68b87088/docs/benchmarks/observer-native-responses)
- [Reproduction instructions](benchmarks/observer-native-responses/REPRODUCE.md) · [SHA-256 manifest](benchmarks/observer-native-responses/SHA256SUMS)
