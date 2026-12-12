# Stage 5.1 · Dated route preparation and strategic supply search

**Keep the released runtime.** Pricing the newly accessible roads and searching them in one Rust/WASM request cut total AI transfer volume by 34.8%. Isolated July turn 736 improved by 19.50 ms at the median. The mean and P95 increased, only two of four session pairs improved, and the five-turn window regressed 5.10%. The prototype fell short of a repeatable whole-turn speedup. It remains available on the development branch.

[Protocol](benchmarks/observer-dated-routing/protocol.md) · [Integrated source](https://github.com/kai987/Three-Kingdoms2-King-mainland/commit/041f57dbe66cac2eb8438f17efda4c59685ef430) · [Results](benchmarks/observer-dated-routing/results.json) · [Rebuild and verify](benchmarks/observer-dated-routing/REPRODUCE.md)

## Full browser turns

The control at `51c64ea2` matches the released `dcaa3c47` outside documentation. The candidate at `041f57db` combines seasonal pricing and the original two-mode search. The comparison uses the same four saves, Chromium 156.0.8078.4, Pyodide 314.0.7 and a 10-core M1 Pro. The public observer command includes simulation, bridging, reconstruction and synchronous UI updates. Loading, post-command checksums and display scanout are outside the timer. Each command ran without instrumentation. No local test, compile or profile ran alongside the timed commands.

### Independent restores

Each build restored the same save before each of 12 commands per checkpoint. Four paired browser sessions ran in balanced order, three restores per session. A positive change means the prototype took longer. At this sample size nearest-rank P95 equals the maximum. Times are in milliseconds.

| Turn | A median | B median | Change | A → B mean | A → B P95 | B wins |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| [1](benchmarks/observer-dated-routing/raw/1/screen.json) | 832.70 | 819.50 | -1.59% | 839.10 → 831.95 | 924.3 → 921.0 | 3/4 |
| [181](benchmarks/observer-dated-routing/raw/181/screen.json) | 981.10 | 924.95 | -5.72% | 1,009.36 → 923.99 | 1,498.6 → 1,050.2 | 3/4 |
| [721](benchmarks/observer-dated-routing/raw/721/screen.json) | 1,329.70 | 1,318.35 | -0.85% | 1,461.71 → 1,374.45 | 2,330.4 → 1,585.2 | 3/4 |
| [736](benchmarks/observer-dated-routing/raw/736/screen.json) | 1,534.95 | 1,515.45 | -1.27% | 1,509.39 → 1,542.78 | 1,667.1 → 2,033.0 | 2/4 |

July cleared the 1.25% median requirement by 0.02 percentage points. It missed the other requirements of a lower mean, at least three paired wins and no more than 5% growth in P95. Mean latency increased by 33.39 ms. P95 went up 21.95%. None of the July restores broke one second. The candidate median is 515.45 ms above that target. The conditional July confirmation and independent rollout memory study did not run.

### Consecutive commands

For each starting save, each build ran two sets of five successive commands. The paired column is the median of the ten individual B minus A differences for matching turns and blocks. The allowance on the pooled median was the larger of 25 ms and 3% of the control.

| Start | A median | B median | Change | Paired difference | B faster | Within allowance |
| ---: | ---: | ---: | ---: | ---: | ---: | :--- |
| 1 | 686.65 | 707.05 | +2.97% | +58.70 | 3/10 | Yes |
| 181 | 1,027.95 | 982.20 | -4.45% | -39.35 | 8/10 | Yes |
| 721 | 1,500.30 | 1,470.65 | -1.98% | -56.70 | 8/10 | Yes |
| 736 | 1,376.55 | 1,446.70 | +5.10% | +7.85 | 4/10 | No |

The two winter windows improved. The July result was mixed across individual turns. B was slower in both pairs for turns 736 and 738, faster in both for 739 and split the pairs for 737 and 740. On turn 737 alone the differences were +126.8 and −18.0 ms. With two repeats per turn this does not identify a particular game action as the cause. The first command of turn 1 did not use the changed route computation, so its timing difference cannot establish a direct routing benefit.

[All 80 consecutive commands](benchmarks/observer-dated-routing/raw/windows.jsonl) · [Host conditions](benchmarks/observer-dated-routing/raw/host.jsonl)

## What changed in the experiment

The [Stage 5.0 study](observer-resident-planning.md) left most bytes in the earlier preparation of dated road legs. The July control makes two different kinds of requests there. Strategic AI prices a large set of routes and later submits a graph for each access scope. The save validator separately prices existing journeys. Stage 5.1 changes only the former.

1. Python still selects the active roads, direction pairs, filtered policy and transit territory. Newly accessible roads are sent as references to the registered catalog in the browser. The Rust forest operation interleaves their seasonal evaluations with already priced directions in catalog order.
2. Rust runs the same shortest-path search and tie breaks for land-only and fastest travel. It returns the original dense predecessor tables. An ordinary land direction needs only its baseline day count in the reply. Full normalized land records are built when used. Special hazards, rivers and sea routes retain the complete directional records.
3. A day contains 644,000 work units, exactly divisible by the 16 land climate samples. Python uses the existing regional speed calculation to send the work rank per day in each direction. Rust multiplies by the actual dated duration. Winter embarkation, current, ice and mixed land approaches keep the existing fractional partitioner and use separate batches for affected water routes.
4. A phase shares monthly immutable directions across filtered graphs. Month, road identity, snow and ice conditions determine physical pricing. A change in available roads or transit access selects a separate graph. Supply commitments, resources, ownership, officers and order execution stay in the game. Searches have no new persistent save fields or RNG access. No Stage 5.0 per-destination interface is active.

## What crossed the worker boundary

A is the released calculation. B is the integrated prototype. Each arrow shows A → B. The first table covers the first command at each checkpoint. A routing call may prepare dated legs, build the integrated forest or extend a dense forest. Counts include winter water preparation. All times in these tables are diagnostic and are excluded from the release decision.

| Turn | Routing calls | Request bytes | Reply bytes | Routing bytes | All AI bytes | Directions evaluated |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 0 → 0 | 0 → 0 | 0 → 0 | 0 → 0 | 880,779 → 880,779 | 0 → 0 |
| 181 | 10 → 11 | 105,705 → 73,537 | 702,890 → 347,449 | 808,595 → 420,986 | 1,114,477 → 726,868 | 782 → 654 |
| 721 | 11 → 12 | 115,422 → 83,342 | 703,644 → 362,344 | 819,066 → 445,686 | 1,157,628 → 784,248 | 784 → 672 |
| 736 | 9 → 8 | 81,643 → 45,471 | 729,140 → 390,510 | 810,783 → 435,981 | 1,144,960 → 770,158 | 792 → 690 |

Time in milliseconds for the same first command. The WASM column includes Rust parsing and serialization. The outside column includes both Python and JavaScript conversion, copying, calls and measurement overhead. The wider path timer includes Python graph preparation, access checks, path reconstruction and scalar queries. These are nested measurements.

| Turn | Outside WASM | Inside WASM | Routing requests | All supply paths | All AI requests |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 0.0 → 0.0 | 0.0 → 0.0 | 0.0 → 0.0 | 16.7 → 12.8 | 61.1 → 60.1 |
| 181 | 16.3 → 9.5 | 10.0 → 8.5 | 26.3 → 18.0 | 73.9 → 66.3 | 42.2 → 33.7 |
| 721 | 16.8 → 10.5 | 10.3 → 8.8 | 27.1 → 19.3 | 79.5 → 74.8 | 50.9 → 38.6 |
| 736 | 15.4 → 9.4 | 10.7 → 9.3 | 26.1 → 18.7 | 68.3 → 64.2 | 44.9 → 37.6 |

Totals for five successive commands. A new game on turn 1 used no dense searches until the following turns.

| First turn | Origins per mode | Routing calls | Routing bytes | Request ms | All supply paths ms | All AI bytes |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 426 | 13 → 16 | 2,822,801 → 1,074,695 | 128.4 → 42.1 | 215.6 → 167.8 | 4,693,036 → 2,944,930 |
| 181 | 1160 | 41 → 46 | 3,995,057 → 2,066,005 | 183.8 → 86.5 | 314.2 → 232.1 | 5,562,899 → 3,633,847 |
| 721 | 957 | 42 → 47 | 3,958,929 → 2,099,105 | 116.9 → 92.7 | 363.8 → 374.6 | 5,632,794 → 3,772,970 |
| 736 | 959 | 31 → 25 | 3,818,788 → 1,968,998 | 111.7 → 78.4 | 313.6 → 348.3 | 5,324,200 → 3,474,410 |

Routing moved 14,595,575 → 7,208,803 bytes across 20 commands, down 50.6%. Calls changed from 127 to 134.
All AI bridge operations moved 21,212,929 → 13,826,157 bytes across 20 commands, down 34.8%. Calls changed from 1,181 to 1,188.

Both builds performed 3,502 origin searches per mode on 60 graphs. The prototype prepared 12,458 directions compared with 14,974 in the control. Of these, 10,278 ordinary land directions used a compact response, 635 needed full records, five were blocked and 1,540 used separate exact winter preparation. The separate save-validation batch on July 736 still checked 186 directions and transferred 137,860 bytes on each build.

The original worker probes overlapped local checks. The 721 and 736 five-command profiles saw higher time in the surrounding Python path despite smaller transfers. Timings from those probes alone cannot establish the impact on a full turn. The independent, uninstrumented tests determine the speed decision.

### Isolated July transfer check

Three further pairs used disposable instrumented workers after the timing and recovery runs. Every pair reproduced the corresponding request sequence, payload lengths, graph and quote counts, and output digests. Medians are independent and must not be added. Times are milliseconds.

| Scope | A | B |
| :--- | ---: | ---: |
| Python JSON encoding and decoding | 10.7 | 6.9 |
| JavaScript buffer operations | 0.8 | 0.3 |
| Outside the WASM call | 14.1 | 9.0 |
| Inside the WASM call | 9.6 | 8.4 |
| Routing requests including responses | 23.7 | 17.4 |
| Quote preparation and assembly outside requests | 14.1 | 16.5 |
| Routing requests with quote preparation and assembly | 38.0 | 33.7 |
| All supply path calls | 64.0 | 58.7 |
| Separate route validation | 3.6 | 3.6 |
| All requests on the AI bridge | 40.3 | 35.2 |

On July 736 the prototype exchanged 435,981 routing bytes instead of 810,783. It retained all 243 origin searches per mode and 1,548 quotes. The three broader supply-path readings were 64.8, 64.0 and 60.0 ms on A and 58.7, 69.2 and 58.4 ms on B. The 5.3 ms difference in medians is small compared with the remaining 515.45 ms gap. Some of the savings in JSON decoding were spent rebuilding ordinary land records in Python.

The original diagnostic trace for turn 739 recorded 69.7 ms of assembly on B and 13.4 ms on A. That difference did not repeat as a slowdown on either timed turn 739. The samples do not establish that assembly explains the observed July window regression. Before extending this approach, measure repeated caller work across an entire AI decision. Even the whole 64 ms control supply-path median only represents about 4% of the July control command by scale.

[Repeated July costs](benchmarks/observer-dated-routing/july-cost.json) · [Exact timer scope](benchmarks/observer-dated-routing/REPRODUCE.md#units-and-transfer-scope) · [Call data](benchmarks/observer-dated-routing/raw)

## Parity and limits

| Starting turn | Ordered AI entries | Supply pages | Ordered offers |
| ---: | ---: | ---: | ---: |
| 1 | 510 | 29 | 15 |
| 181 | 533 | 112 | 383 |
| 721 | 534 | 257 | 2,564 |
| 736 | 523 | 271 | 3,984 |
| **Total** | **2,100** | **669** | **6,946** |

- Both builds matched the archived Stage 5.0 control on 20 turns of orders, alternatives, failures, decisions, RNG state and draw count, save checksums and canonical browser-view hashes. Turn 736 preserved 107 ordered actions and 1,910 offers on 70 pages. The diagnostics also matched every directed quote digest over 360 batches, 7,548 pairs and 13,890 constructed quotes. Every separately timed restore matched its expected save. Each consecutive command matched its save and view.
- The native 720-turn run and the separate 180-turn opening were rerun with both compiled libraries. All receipts matched byte for byte, including AI and RNG digests and 27 reloads. The [campaign hashes](benchmarks/observer-dated-routing/campaigns.json) reproduce the existing [720-turn](benchmarks/observer-physical/long-control.jsonl.gz) and [180-turn](benchmarks/observer-physical/cold-control.jsonl.gz) streams.
- Desktop and touch-emulated Chromium passed normal commands, missing employee data, stale catalog, unknown version and compact save recovery after worker restart. Faults required one full read and one executed command. These checks ran on loopback. No physical mobile device or live deployment was part of this development study.
- The first focused run had one outdated call-count assertion. On the land-only fixture the integrated request had removed the preparatory call. The new assertion checks that the first batch prices the full permitted set, the filtered view requests no new roads, and following weather changes reprice the search. All 11 focused route tests then passed. On the 227 campaign graph the 12-month test compared every eligible directional record, edge weight and pair of predecessor arrays with the original prepriced calculation. Other checks cover one-way and tied parallel edges, invalid requests, access changes, incomplete replies and rollback.
- [Local checks](benchmarks/observer-dated-routing/local-checks.txt) passed. Rust formatting, the checked WASM rebuild, 20 Rust tests, 47 offline checks and 24,689 WASM reference vectors passed, including additional integrated ABI assertions. Of 141 campaign checks per backend, Rust passed 141 and Python passed 135 with six skips.
- The compiled module grew from 451,302 to 461,800 bytes. The maximum observed Rust linear memory capacity in the 20-command traces was 10,813,440 bytes on A and 8,716,288 on B. This sample cannot establish process RSS or long-run memory safety. Re-exporting both builds from Git reproduced the original 5,137 files in each. [Build identities](benchmarks/observer-dated-routing/builds.json)

## Development delivery

Both full GitHub Actions runs completed with 34 successful jobs and three conditional skips each. The delivery build retains the released engine. Its comparison with A found only the two build identity files differed, with the same Python bundle, WASM and assets. The following evidence and report commits change documentation only.

| Build | Source revision | Full CI | Job list |
| --- | --- | --- | --- |
| Integrated prototype | [041f57db](https://github.com/kai987/Three-Kingdoms2-King-mainland/commit/041f57dbe66cac2eb8438f17efda4c59685ef430) | [49012237773](https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/49012237773) | [Candidate checks](benchmarks/observer-dated-routing/candidate-ci.json) |
| Accepted runtime and reproduction tools | [34b5fdb5](https://github.com/kai987/Three-Kingdoms2-King-mainland/commit/34b5fdb5a499e7da64ad7fe3ee87845314f704fd) | [49014380282](https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/49014380282) | [Delivery checks](benchmarks/observer-dated-routing/ci.json) |

The prototype is available through the [side-by-side exporter](benchmarks/observer-dated-routing/export.py) without changing the current checkout. The benchmark archive contains hashes and measurements only. Private saves are required for fresh simulation runs. Stage 5.1 did not change main or deploy a public build.

[Retained build identity](benchmarks/observer-dated-routing/retained.json) · [Evidence snapshot](https://github.com/kai987/Three-Kingdoms2-King-mainland/tree/0708b3b19caebe773fe5aac52fcc533730f9ff1a/docs/benchmarks/observer-dated-routing) · [89 SHA-256 records](benchmarks/observer-dated-routing/SHA256SUMS)
