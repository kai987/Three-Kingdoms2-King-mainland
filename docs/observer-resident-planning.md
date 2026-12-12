# Stage 5.0 · Persistent Rust/WASM strategic routing

**Keep the current game engine.** The prototype answered the same queries, with far fewer bytes crossing the routing boundary. July turn 736 improved by just 1.65 ms at the median and had a higher mean and P95. That leaves 485.05 ms above the one-second goal. The timing requirements failed independently of a separate host-load incident. The prototype remains runnable from Git on the development branch.

[Run both builds](benchmarks/observer-resident-planning/REPRODUCE.md) · [Frozen protocol](benchmarks/observer-resident-planning/protocol.md) · [Prototype source](https://github.com/kai987/Three-Kingdoms2-King-mainland/commit/5ba3b57589c22246c2f5197ac8c3b363b8f244d4) · [Recomputed results](benchmarks/observer-resident-planning/results.json)

## Full observer commands in Chromium

A is the Stage 4.9 control at f3de46a1 with the protocol added in 9c74b0b9. B is the integrated 5ba3b575 build. The two exports used the same Chromium 156.0.8078.4, Pyodide 314.0.7, malloc setting, game data and browser client on a 10-core M1 Pro. Source changes in the exported Python package were confined to travel and the AI phase scope. The Rust module grew from 451,302 to 472,040 bytes. [Hashes and changed files](benchmarks/observer-resident-planning/builds.json)

The timer starts immediately before the public observer command and stops after the UI receives and applies the response. This includes simulation, the complete Python to WASM round trip, view reconstruction and the application's synchronous rendering work. Save loading, post-command hashing, browser startup and display scanout are outside the timer. Timed workers have no instrumentation.

### The same save restored before each command

Each row includes 12 observations per build in four new paired browser sessions, with three restores per session. A positive change means B took longer. At this sample size the nearest-rank P95 equals the maximum.

| Turn | A median ms | B median ms | Change | A → B mean ms | A → B P95 ms | Sessions B faster |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| [1](benchmarks/observer-resident-planning/raw/1/screen.json) | 790.35 | 824.55 | +4.33% | 809.80 → 818.12 | 885.2 → 869.6 | 2/4 |
| [181](benchmarks/observer-resident-planning/raw/181/screen.json) | 899.95 | 905.50 | +0.62% | 901.77 → 909.08 | 998.6 → 995.9 | 2/4 |
| [721](benchmarks/observer-resident-planning/raw/721/screen.json) | 1,348.60 | 1,378.15 | +2.19% | 1,406.35 → 1,397.95 | 1,647.0 → 1,538.3 | 2/4 |
| [736](benchmarks/observer-resident-planning/raw/736/screen.json) | 1,486.70 | 1,485.05 | −0.11% | 1,478.36 → 1,493.36 | 1,579.5 → 1,784.2 | 3/4 |

The July screen required a median reduction of at least 1.25%, lower mean, at least three wins and P95 growth of at most 5%. Only the paired win count passed. P95 increased 12.96%. Per protocol, the conditional confirmation and rollout memory study did not run. Turn 1 also exceeded its 25 ms allowance. It made no routing calls, which limits causal interpretation of the timing differences.

### Five successive commands from each checkpoint

Two fresh, order-balanced sessions per build and save gave ten commands per build at each checkpoint. Each command's save and browser-view digests were checked against the corresponding receipts. The limits apply to the pooled median. The paired column gives the median of the ten individual B minus A times, matching command and block.

| First turn | A median ms | B median ms | Change | Paired difference ms | B faster | Within allowance |
| ---: | ---: | ---: | ---: | ---: | ---: | :--- |
| 1 | 686.05 | 698.45 | +1.81% | +3.85 | 4/10 | Yes |
| 181 | 1,085.60 | 1,114.50 | +2.66% | +63.25 | 3/10 | Yes |
| 721 | 1,438.90 | 1,504.95 | +4.59% | +43.70 | 3/10 | No |
| 736 | 1,496.75 | 2,901.40 | +93.85% | +1,440.45 | 1/10 | No, confounded |

**Host load affected the last window.** One-minute system load started near 8 and exceeded 150 during the July block. B's first five commands in that block took roughly 3.7–12.8 seconds each. All observations remain in the calculation. The July window cannot quantify an effect of the prototype. The wrapper waited between the windows and the separate restored comparisons. The two untimed native campaigns completed during this pause. Load was 9.19 before the July restores. No game test, local compilation or timed session ran concurrently with another timed session from this study. [Consecutive samples](benchmarks/observer-resident-planning/raw/windows.jsonl) · [Batch readings](benchmarks/observer-resident-planning/raw/host.jsonl) · [Pause record](benchmarks/observer-resident-planning/raw/conditions.jsonl)

## Which work persisted

The control builds a graph after checking ownership and transit permissions. On the first native search for a given graph, it prices every owned origin and sends both complete predecessor tables back to Python. In July's first turn four graphs produced 243 such searches per mode. The AI asked about 95 origins, 88 of which had a reachable destination. [Native preflight](benchmarks/observer-resident-planning/preflight.json)

The [integrated prototype](https://github.com/kai987/Three-Kingdoms2-King-mainland/compare/9c74b0b9c3d1d7c21502bded17526d346d827b4f...5ba3b57589c22246c2f5197ac8c3b363b8f244d4) stores the directed graph and both sets of shortest-path trees inside Rust. One call opens the graph and answers the first batch. Subsequent calls send up to 512 new source and destination pairs at a time and receive ordered edge indices. Both modes use the same edge iteration, costs and heap ordering as the control. Empty paths represent unreachable destinations. Python keeps completed quotes and returns independent copies to callers.

The lifetime is one AI phase. Catalog routes, month, snow and ice determine the physical graph. Each query rechecks current access and destination ownership. A change in graph or allowed cities selects another graph. City resources, reservations, personnel, candidate priorities and RNG stay in the existing decision logic. The native registry holds up to 16 live graphs and never displaces a live user. If full, the existing dense method answers the request. Cleanup runs on success and exceptions. No handles enter save data.

## Browser transfer accounting

These are the **first commands** from four separate, instrumented five-command comparisons. Each arrow goes from control to prototype. The payload columns include every byte of graph initialization, subsequent requests, replies and closing calls on the routing path. The final column covers the entire AI JSON bridge. Times are in milliseconds.

| Turn | Routing calls | Request bytes | Reply bytes | Outside march_call | Inside march_call | Request total | With assembly and cleanup | All AI bytes |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 0 → 0 | 0 → 0 | 0 → 0 | 0 → 0 | 0 → 0 | 0 → 0 | 0 → 0 | 880,779 → 880,779 |
| 181 | 9 → 24 | 74,524 → 39,917 | 128,229 → 7,727 | 7.9 → 5.4 | 3.6 → 2.9 | 11.5 → 8.3 | 40.2 → 34.7 | 1,114,477 → 959,368 |
| 721 | 10 → 24 | 84,161 → 44,437 | 128,425 → 23,933 | 6.2 → 7.1 | 4.3 → 3.0 | 10.5 → 10.1 | 40.9 → 48.6 | 1,157,628 → 1,013,412 |
| 736 | 8 → 42 | 50,048 → 36,633 | 142,040 → 34,603 | 5.4 → 9.1 | 4.2 → 4.3 | 9.6 → 13.4 | 24.9 → 30.5 | 1,144,960 → 1,024,108 |

Turn 1 did not use this native path. Its next four turns did. On turn 736 the 42 calls included four graph openings, 34 follow-ups and four releases. That turn required 840 pairs, 95 graph-specific searches per mode and 173 additional uses of an already computed origin in a later batch. Python built the same 1,548 quotes.

| Five-turn start | Origins per mode | Routing calls | Routing bytes | Request ms | With assembly and cleanup ms |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 426 → 66 | 9 → 31 | 355,712 → 79,294 | 17.3 → 8.6 | 46.5 → 42.2 |
| 181 | 1,160 → 217 | 35 → 101 | 944,799 → 239,534 | 48.0 → 30.0 | 121.9 → 99.6 |
| 721 | 957 → 354 | 37 → 128 | 895,023 → 324,118 | 46.2 → 42.3 | 180.6 → 291.3 |
| 736 | 959 → 365 | 25 → 160 | 725,269 → 289,592 | 34.5 → 45.6 | 96.0 → 180.9 |

Across the 20 commands, routing traffic fell 68.1% from 2,920,803 to 932,538 bytes. Routing requests consumed 146.0 vs 126.5 ms in these traces. With Python preparation and reconstruction included, the observed totals were 445.0 vs 614.0 ms. The whole AI bridge moved 21,212,929 vs 19,224,664 bytes, down 9.4%. There were 1,181 vs 1,495 crossings. Preparing dated route legs alone accounted for 13,798,441 bytes on each build. That upstream operation still returns detailed data to Python.

Each build had one instrumented run per checkpoint. The original probes overlapped other local checks. Treat the times as diagnostic observations, particularly for assembly, which includes Python objects, scheduling and timer overhead. The byte counts and graph lifetimes are directly observable. Timers are nested. No transfer estimate was added to or subtracted from the whole-turn measurements. [Cost definitions](benchmarks/observer-resident-planning/REPRODUCE.md#units-and-transfer-scope) · [All operation totals](benchmarks/observer-resident-planning/results.json)

### Independent July cost check

The 42 calls reduced bytes but left open whether the narrower requests were cheaper after Python reconstructed the routes. For that question alone we ran three additional diagnostic pairs from fresh Chromium sessions **after** all browser timing and recovery tests. Every non-timing field and every result matched the first July diagnostic for the same build. No diagnostic sample went into a speed decision.

| Median elapsed ms | Control | Prototype |
| --- | ---: | ---: |
| Python JSON encode and decode | 4.4 | 2.7 |
| JavaScript encode, copy, decode and free | 0.1 | 0.8 |
| WASM call including Rust serialization | 4.0 | 3.3 |
| Outside WASM including all conversions | 5.4 | 5.2 |
| Routing request including response | 9.5 | 8.4 |
| Routing with assembly and cleanup | 24.1 | 22.0 |
| Separate dated-leg requests | 18.9 | 19.1 |
| All AI bridge requests | 42.6 | 42.1 |

Medians are independent. The three measured inclusive times were 24.3, 24.1, 23.5 ms on A and 21.9, 22.0, 22.6 ms on B. The difference in medians was 2.1 ms. The first diagnostic under different load had shown the opposite sign. This narrow operation accounted for about 1.6% of the control turn by scale. Even eliminating its entire measured cost would leave most of the time needed to reach one second. A future experiment could test sending a larger part of the decision through one call. The current study has no timing evidence for that alternative. [Repeated call records](benchmarks/observer-resident-planning/july-cost.json)

## Exact behavior checks

| Five-turn start | Ordered AI entries | Supply pages | Ordered offers |
| ---: | ---: | ---: | ---: |
| 1 | 510 | 29 | 15 |
| 181 | 533 | 112 | 383 |
| 721 | 534 | 257 | 2,564 |
| 736 | 523 | 271 | 3,984 |
| **Total** | **2,100** | **669** | **6,946** |

- Both workers matched each other and the prior control for every five-command sequence. The checks include order and decision digests, alternatives and failures, RNG state and draw count, save checksum, and canonical browser-view hash. Turn 736 alone preserved 107 AI entries and 1,910 offers on 70 pages. Every isolated restore produced the expected save. Each consecutive command produced the expected save and view.
- The instrumented comparisons also matched returned quote hashes across 360 batches, 7,548 requests for origin and destination pairs and 13,890 newly constructed quotes. Each of the 60 graph openings had exactly one release. All later requests omitted the graph. No observed call used the capacity fallback. The module's observed linear memory peaked at 10,813,440 bytes on both builds. This sample covers the Rust module alone. The separate memory qualification remains outstanding.
- The 720-turn campaign and the separate 180-turn cold opening were rerun on both native Rust libraries. The complete receipt streams were byte-identical, including AI and RNG for 900 commands per build and 27 successful save reloads. The raw digests also match the published [720-turn stream](benchmarks/observer-physical/long-control.jsonl.gz) and [180-turn stream](benchmarks/observer-physical/cold-control.jsonl.gz). [Campaign checks](benchmarks/observer-resident-planning/campaigns.json)
- Both desktop and touch-emulated Chromium passed a normal command, missing employee, stale catalog and unknown response version. Each fault required one full read with one executed command. The subsequent compact save survived a worker restart and produced the same next checksum. No physical mobile device or production page was tested.
- [Focused checks](benchmarks/observer-resident-planning/local-checks.txt) covered Rust format and compilation, 20 Rust tests, 47 offline evidence tests, 142 backend cases on Rust and 135 passed with seven skipped on Python, plus 24,689 WASM reference vectors. Coverage includes 64 seeded directed graphs, mode order, stale handles, graph capacity, interrupted phases, access and winter weather. The first native scratch setup omitted the officer relations configuration. Both arms stopped before producing any turns. The corrected preparation script exposes the shared configuration. A fresh static export initially lacked a required terrain reference. The fixed exporter reproduced all 5,137 files in each measured site.

## Delivery and limits

Both full manual CI workflows ran on `codex/observer-compute-kernels`. Each completed with 34 successful jobs and three conditional skips. The separate local offline evidence suite passed.

| Build | Technical revision | GitHub Actions | Saved job records |
| --- | --- | --- | --- |
| Integrated prototype | [5ba3b575](https://github.com/kai987/Three-Kingdoms2-King-mainland/commit/5ba3b57589c22246c2f5197ac8c3b363b8f244d4) | [49002112968](https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/49002112968) | [Candidate CI](benchmarks/observer-resident-planning/candidate-ci.json) |
| Retained runtime and experiment tools | [d6474564](https://github.com/kai987/Three-Kingdoms2-King-mainland/commit/d647456433b39b1a86853871c31998ac028dd64b) | [49004162424](https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/49004162424) | [Delivery CI](benchmarks/observer-resident-planning/ci.json) |

The [retained export](benchmarks/observer-resident-planning/retained.json) matched the control on all 5,137 files apart from commit identity in the two build manifests. Subsequent commits add measurements and the study only. The prototype is available through the pinned Git revision and [side-by-side exporter](benchmarks/observer-resident-planning/export.py). It adds no code or binary weight to the current game's runtime. No production rollout was performed.

[Evidence at f548fbc5](https://github.com/kai987/Three-Kingdoms2-King-mainland/tree/f548fbc5333a4dc3c6ecbeed9f5b46f45dc85169/docs/benchmarks/observer-resident-planning) · [SHA-256 manifest](benchmarks/observer-resident-planning/SHA256SUMS) · [Prior study](observer-memory-isolation.md)
