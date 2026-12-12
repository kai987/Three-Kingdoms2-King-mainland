# Stage 4.4 · Temporary Python allocations during browser observer turns

**Keep the import changes on the development branch.** Independent confirmation reduced the full turn 736 median by 45.7 ms (3.00%) and the mean by 42.17 ms. The candidate won six of eight session pairs. P95 fell by 43.1 ms. Its slowest observation rose by 17.3 ms (1.04%), within the 10% limit. The four consecutive windows all improved. No restored July run finished under one second. Reaching that target from 1,475.8 ms would still require a further 32.24% reduction.

## What changed

The candidate moves stable module lookups out of loops that evaluate routes, market quotes, movement costs and demand. Existing city data bypasses the opening-town import. Cached monthly income returns before resolving the development and facilities modules. This avoids building temporary module-name strings, argument objects and import metadata on repeated queries. The code still reads the backend context, officer affinity, prices, route permissions, weather and town level on each applicable call. The simulation acquires no new state cache or serialized fields.

An early attempt to load diplomacy envoys at module scope failed when travel was the first imported module. The dependency comes back through transport candidates before reading_marches exists. That import stays local. The candidate includes a fresh-process regression and checks that repeated calls still observe current data. The final local smoke check covered 17 module entry points.

## Full Chromium turns

Both static exports ran on the same Apple M1 Pro with the stock Pyodide runtime. All 5,134 unchanged files include the browser worker, Pyodide interpreter and game WASM. Only the Python ZIP and its two manifests differ. The ZIP diff is confined to nine Python modules. See [build hashes](benchmarks/observer-allocations/builds.json).

Each paired July session contains three complete commands restored individually from the turn 736 checkpoint. Timing includes simulation through browser rendering. The [predeclared protocol](benchmarks/observer-allocations/protocol.txt) excludes restoration and checksum verification. The sample P95 is the nearest rank. All observations are included.

| Stage | Build | n | Median ms | Mean ms | P95 ms | Max ms | Session wins |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Screen | Control | 12 | 1562.70 | 1560.35 | 1700.50 | 1700.50 | — |
| Screen | Candidate | 12 | 1469.10 | 1489.38 | 1646.30 | 1646.30 | 4/4 |
| Confirm | Control | 24 | 1521.50 | 1537.55 | 1667.40 | 1668.60 | — |
| Confirm | Candidate | 24 | 1475.80 | 1495.38 | 1624.30 | 1685.90 | 6/8 |

Each window below includes two counterbalanced blocks of five consecutive turns per build. The last window includes turns 737–740 as well as 736.

| First turn | Control median ms | Candidate median ms | Time saved | Allocation calls A | Allocation calls B |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 725.90 | 690.25 | +4.91% | 8,827,584 | 8,185,390 |
| 181 | 1015.05 | 1000.20 | +1.46% | 11,570,076 | 11,005,007 |
| 721 | 1525.65 | 1467.60 | +3.80% | 16,928,886 | 16,308,986 |
| 736 | 1496.30 | 1436.40 | +4.00% | 16,948,950 | 16,215,490 |

## Allocation evidence

The turn 736 diagnostic recorded 77,154 imports on A and 28,590 on B. The separate count run fell from 3,934,640 to 3,774,294 allocator calls (4.08% fewer). The requested byte total fell from 421,193,817 to 413,191,007. Across all 20 turns calls went from 54,275,496 to 51,714,873 (4.72% fewer). These totals count allocator traffic, including resizes, without measuring unique objects or live memory.

The largest raw counts included JSON encoding and decoding. They span the public response, battle libraries and 73 auxiliary WASM requests. Some library costs are first-use only. This experiment keeps those boundaries, officer identifier parsing and the rollback clone unchanged. The import sites were frequent across all five July turns and allowed a narrower change without modifying the wire format. [Callers A](benchmarks/observer-allocations/raw/callers-736-A.json) · [Callers B](benchmarks/observer-allocations/raw/callers-736-B.json) · [Site profile A](benchmarks/observer-allocations/raw/sites-736-A.json) · [Site profile B](benchmarks/observer-allocations/raw/sites-736-B.json)

## Correctness and memory

The 20-turn replay matched every ordered AI receipt for 2,100 actions and 669 supply pages covering 6,946 offers. All RNG states and draw counts, saves and reconstructed browser-view checksums matched. The 80 consecutive timed commands also matched their expected saves and views. Each restored July sample verified the expected save. The independent count and attribution workers matched saves and RNG in their respective windows.

The candidate ran 219 focused tests per backend. Rust passed all 219. Python passed 215 with four skipped. All 24,689 reference vectors passed against the browser WASM. [Local test log](benchmarks/observer-allocations/local-checks.txt) · [Recomputed results](benchmarks/observer-allocations/results.json).

The 100-turn memory runs matched final checksums. Peak aggregate browser process RSS was 2142.5 MiB on A and 2166.7 MiB on B. Maximum WASM capacity was 281.0 and 281.0 MiB respectively. Both builds passed the desktop and touch-emulated recovery checks, including a worker restart and corrupted reply cases.

The [native campaign comparison](benchmarks/observer-allocations/campaigns.json) used the same Rust backend on A and B. It matched all 720 turns of the main campaign and 180 turns of the exceptional winter campaign, including 27 annual or final reloads. The two output streams per scenario were byte-identical, so each scenario has one archived copy.

## Delivery

The [first workflow](https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/48953640193) stopped at campaign test discovery. The new regression module had no registry entry. The superseding revision changed only tools/ci/test-groups.json and triggered a fresh run. [Original failure and corrected shard assignments](benchmarks/observer-allocations/initial-ci.json) · [Runner and regression retest](benchmarks/observer-allocations/registry-checks.txt).

[Full development-branch CI](https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/48953983437) tested `2b993a66477a7ef76743cf22ee0d1118ffb6bef9` with 34 successful jobs and 3 conditional skips. The later changes contain benchmark evidence and this report only. The public site was unchanged. These measurements cover the loopback application on this host. They exclude public network startup and physical mobile devices.

- [Baseline `d7d34675`](https://github.com/kai987/Three-Kingdoms2-King-mainland/commit/d7d346756a4c0d839af45b10af055c5ec0b52a96) · [Candidate `6e6cba0f`](https://github.com/kai987/Three-Kingdoms2-King-mainland/commit/6e6cba0f2c6e632f938668f8b3906200246da4fe)
- [Technical commit `2b993a66`](https://github.com/kai987/Three-Kingdoms2-King-mainland/commit/2b993a66477a7ef76743cf22ee0d1118ffb6bef9) · [CI job receipts](benchmarks/observer-allocations/ci.json)
- [Evidence `6d4bd01d`](https://github.com/kai987/Three-Kingdoms2-King-mainland/tree/6d4bd01deb6e170a36c854642a624e83365c5f39/docs/benchmarks/observer-allocations) · [Reproduction instructions](benchmarks/observer-allocations/REPRODUCE.md) · [SHA-256 manifest](benchmarks/observer-allocations/SHA256SUMS)
