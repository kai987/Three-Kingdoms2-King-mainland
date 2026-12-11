# Stage 3.0 · Empty transport lanes and ordered rejections

**Closed after the initial screen.** The phase-local target index removed 17,160 source visits and preserved all tested July decisions. The uninstrumented public turn measured **1,705.15 ms on control and 1,596.00 ms on the candidate**. The candidate won **2 of four** paired fresh-browser sessions. The development branch retains the accepted engine. The prototype remains reproducible from its own commit. [Frozen protocol](benchmarks/observer-negative-lane-optimization/protocol.txt) · [Complete screen](benchmarks/observer-negative-lane-optimization/raw/screen.json)

## Where the time went

The four checkpoints used the same accepted engine, input hashes and Chromium build. Each baseline median covers three uninstrumented public turns. Each diagnostic median covers three different restores with grouped instrumentation. Negative and positive counts below refer to valid source–target lanes. Missing lanes still require real provider evaluation.

| Turn | Public median (ms) | Recovery phases / generations with cache pages / pages | Negative | Positive | Missing | Actual mixed scan (ms) | Estimated net saving (ms) |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 873.3 | 15 / 0 / 0 | 0 | 0 | 0 | — | 0 |
| 181 | 951.3 | 12 / 15 / 18 | 942 | 11 | 1,153 | 3.7 | 0.3 |
| 721 | 1,400.6 | 12 / 24 / 50 | 11,207 | 218 | 4,002 | 31.3 | 21.0 |
| 736 | 1,649.8 | 12 / 27 / 70 | 17,160 | 614 | 4,621 | 45.5 | 32.1 |

Late turns 721 and 736 both show this cost. July's 17,160 empty lanes had 43,483 ordered reason entries with 51,761 total rejections. Of the positive lanes, 370 also had rejections and 244 had offers alone. At turn 181, two cached empty lanes had no reason. No such lanes occurred in July. [Per-checkpoint operation counts and component samples](benchmarks/observer-negative-lane-optimization/diagnostics.json)

| July grouped diagnostic | Median ms per turn |
| --- | ---: |
| Construct source–target tuple, above matched walk | 0.42 |
| Add dictionary lookup to tuple construction | 1.68 |
| Demand comparison, above presence check | 12.83 |
| Book gate comparison, above demand check | 0.69 |
| Collect and group missing sources, above gate check | 0.08 |
| Replay valid negatives with reasons, once partitioned | 27.38 |
| Counter-update portion of that replay | 21.92 |
| Positive replay without reasons / with reasons | 0.26 / 0.76 |
| Counter-update portion of positive replay with reasons | 0.56 |
| Grouped traversal and reconstruction of only valid negative lanes | 42.62 |
| Actual fresh flat-cache insertion / existing refresh | 7.60 / 8.10 |

These measurements overlap. The reason-update cost is part of replay and the negative-only loop already includes lookup and validation. The grouped comparison rotates the stage order, times nine passes per stage and retains signed differences. Sub-millisecond differences are sensitive to clock resolution. Absent categories produce harness overhead and have no per-lane estimate. [Read-only pricing probes](benchmarks/observer-negative-lane-optimization/probe.py)

## Why a candidate was justified

Each input was replayed against a read-only target index before changing game code. In July, the index reconstructed the same fresh groups, cached offer identities and seeded ordered reasons on every page. Median replacement components were 5.2 ms to validate/read/group, 4.4 ms to maintain the fresh index, 2.3 ms to invalidate, 0.7 ms to bind sources and 0.2 ms to tear down. The matched differences were 32.0, 35.2 and 32.1 ms. At the initial control median 1.25% required 20.62 ms. This supported testing one Python implementation. The former Stage 2.1 architecture gate required 75.51 ms at its historical control. [Recorded pre-implementation decision](benchmarks/observer-negative-lane-optimization/feasibility-decision.txt)

## Integrated implementation and invalidation

The experimental commit is `6c3b7a880939c29ca41b963ea77d1e3623be44cc`. One index per synchronous recovery phase binds source ordinals in budget iteration order. A target holds its demand, one- and two-book gates, a valid-source bitmask, positive offers and the sources sharing each ordered reason signature. Positive and negative lanes participate in the same signature ordering. On replay, the lowest surviving source bit orders each signature's first occurrence, and its population count gives the multiplicity. The pass appends to the existing ordered failures before evaluating fresh providers. Enumerating missing bits in ascending ordinal reproduces the accepted ordered group key. The flat cache remains available when ordered faction membership changes. [Experimental source and tests](https://github.com/kai987/Three-Kingdoms2-King-mainland/commit/6c3b7a880939c29ca41b963ea77d1e3623be44cc)

| Change | Effect on derived entries |
| --- | --- |
| Stock, plan budget or forecast changes, dated incoming, city market or protected capacity | Accepted dirty-city detection, then invalidate affected targets and the source bit in other targets. |
| Shared officers, reservations, relief, unsuccessful or compound payment and cancellation | The authoritative order path keeps its existing revalidation. Unknown or compound effects clear the cache and index together. Changed granary holds dirty both ends. |
| Pending or reverse-route blocker added or evicted | Discard the affected ordered pair, including a pair unrelated to the most recent endpoints. A reason's first contributor is determined from surviving bits. |
| Changed demand or command-book gate | Invalidate the whole target group and feed sources to the original providers in their original order. |
| Route-book replacement, ownership/access changes, new weather snapshot | Both direct page-build reset sites use the shared lane clear. A changed sequence of faction cities falls back to the original flat traversal for the remainder of the phase. |
| Rollback, end of phase, scenario switch or worker replacement | The index is owned by the phase's cache. It has no serialized fields or process-wide lookup. |

The implementation reuses the original `grain_dispatch._options`, granary collection, procurement, route and weather queries, ranking, payment and order execution paths. Fresh provider work and all 4,621 missing entries are preserved. No comparison order is executed against the other build's state. [Inherited dependency contracts](benchmarks/observer-incremental-forecast-quotes/invalidation-matrix.md)

## Integrated cost and correctness

Across three July diagnostic restores, median mixed traversal was **49.0 → 5.3 ms**, fresh insertion **8.2 → 13.2 ms**, and refresh excluding index initialization/discard **9.2 → 9.7 ms**. Candidate index initialization/discard took another **2.0 ms**. Inclusive recovery-phase time across the full turn was **551.1 → 545.9 ms**. Variation in provider work and surrounding execution makes subtracting the scan medians an unreliable estimate of the full-turn gain. The candidate avoided all 17,160 individual empty visits, replayed all 614 positive source entries, and read 4,230 ordered signatures. The trace counted 75 new or rebased targets, 20 complete target discards, 255 partial target discards and two live pair invalidations. Each phase's counts and every page's fresh-source sequence are archived. [Integrated diagnostics](benchmarks/observer-negative-lane-optimization/diagnostics.json) · [Ordered candidate trace](benchmarks/observer-negative-lane-optimization/raw/ordered-B.json)

A separate grouped candidate replay priced ordered rejection reconstruction and the seeded Counter update at **2.84 ms** across all July pages. Its chronological ledger recorded 22 orders, 66 pair-invalidation calls and 20 dirty-city invalidations, with the affected target names and lane counts at each call. It used the same save and ended at the same RNG and checksum. [Per-mutation ledger](benchmarks/observer-negative-lane-optimization/raw/mutations-B.json)

All 1,910 logical offers, 70 ranked pages, their alternatives and failures, and 107 chronological action/order entries matched. Both independent authoritative transactions ended at RNG state 344408182 after 59,116 draws and save SHA-256 `8e34b6a671fbb52490955bbbfd29324d374b27a3d89d903307ec4c01b95d5846`. The three full hydrated view digests matched at corresponding restore positions. The public session revision advances across restores. The pre-screen checker initially also required identical hashes **between** restore positions inside one build. Correcting that comparison used the already captured records and retained every within-position A/B check. [Recomputed parity](benchmarks/observer-negative-lane-optimization/parity.json) · [Control receipts](benchmarks/observer-negative-lane-optimization/raw/receipts-A.json) · [Candidate receipts](benchmarks/observer-negative-lane-optimization/raw/receipts-B.json)

Ordinary payment, partial regional payment, granary cancellation, refusal and injected interruption after payment all produced matching receipts. Each build switched scenarios, loaded the original save, replaced its worker after a fault, and recovered the exact resulting turn and RNG. Maximum sampled size of index-owned Python structures was approximately 69,672 bytes for one live phase index, excluding underlying offer/domain objects. Zero of seven weakly tracked index instances survived the command. Process-wide peak RSS and long-term heap growth remain unmeasured for this prototype. [Fault cases](benchmarks/observer-negative-lane-optimization/raw/faults-B.json) · [Worker recovery](benchmarks/observer-negative-lane-optimization/raw/lifecycle-B.json)

## Full browser decision

Chromium 156.0.8078.4 ran on an Apple M1 Pro with Pyodide Python 3.14.2 and the shipped WASM services. The timer spans the public observer command, authoritative work, response, hydration and render. Each build ran 12 times across four paired sessions in AB, BA, BA, AB order. All scheduled observations are archived.

| Metric | Control | Candidate | Gate |
| --- | ---: | ---: | --- |
| Median | 1,705.15 ms | 1,596.00 ms | Candidate ≤ 1,683.84 ms |
| Mean | 1,709.63 ms | 1,684.68 ms | Lower |
| P95 (also maximum at n=12) | 1,974.10 ms | 2,650.40 ms | Candidate ≤ 2,072.80 ms |
| Paired session wins | 2/4 | 2/4 | Candidate ≥ 3/4 |

Median saving, signed as control minus candidate, was **+109.15 ms (+6.40%)**. In scheduled order, the four paired median differences were **-16.90, -95.10, +79.20, +276.60 ms**. The candidate passed the median and mean requirements. P95 increased by 34.26%, and two of four session pairs favored the control. The 1.25% threshold, the mean, the tail and the paired-win test were frozen before implementation. The only demonstrated removal is work at the lane boundary. These samples do not establish a repeatable complete-turn saving.

| Median still to remove to reach threshold | <1,400 ms | <1,200 ms | <1,000 ms | <950 ms |
| --- | ---: | ---: | ---: | ---: |
| Retained control | 305.15 ms | 505.15 ms | 705.15 ms | 755.15 ms |
| Archived candidate | 196.00 ms | 396.00 ms | 596.00 ms | 646.00 ms |

The failed screen stopped candidate retention testing before the eight-pair independent confirmation, four five-turn windows, 720/180-turn campaigns, 27 reload checkpoints, 100-turn memory soak and extended touch/committed-response recovery. The desktop worker fault in preflight and full CI on the retained technical revision have separate coverage. In focused local runs the prototype passed 72 Python-backend tests (two Rust-only skips) and all 74 Rust-backend tests. [Local checks](benchmarks/observer-negative-lane-optimization/local-checks.json) · [Raw samples](benchmarks/observer-negative-lane-optimization/raw/)

## Runtime opportunity

The existing local native Python engine provides a measured alternative for local spectators. Its earlier matched complete browser command was 1,387.00 ms versus 1,841.35 ms on static Pyodide, including the local server's larger response and decoding cost. A bounded next investigation would use the existing native launcher and measure the local full-view response path: its earlier diagnostic transferred 3.15 MB compressed, expanded to 18.45 MB, and spent 118.7 ms in response reading and JSON materialization. Check exact full-view parity and the end-to-end median before adopting a smaller response representation there. This opportunity applies to the local launcher; a self-contained static browser has its own interpreter and transport constraints. No native migration or additional cache variant was started in this stage. [Matched architecture study](observer-runtime-architecture.md)

## Verified revisions

The reviewed starting head was `349805218dae5ea7b88c00a63d65396341a85dff`. The measured control export came from `da6d6e98745e5ee66d6a7c388a2f8121dc9c59ea`, with the accepted game source from `826005ac29bd8c4a15cfb49075fb1fda8cff6ad6`. The archived experiment is `6c3b7a880939c29ca41b963ea77d1e3623be44cc`. The final technical revision is **`406c1979f913a9bf203ebe2d99c6c4d5122cbdba`**. Its full branch workflow completed with 34 successful jobs and 3 conditional skips. All 5,137 export paths, including the build manifest, matched the control. The 5,135 non-identity files were byte-identical, and the engine manifest differed only in its build commit. [CI run](https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/48760403699) · [Job receipts](benchmarks/observer-negative-lane-optimization/ci.json) · [Build comparison](benchmarks/observer-negative-lane-optimization/technical-build.json)

The immutable evidence commit is **`d3cd2e392240550d1cfec4a8fbf2355196fd9716`**. The archived parity report, component calculations and performance gate were recomputed from the raw files, and all evidence SHA-256 checks passed. The technical revision and this evidence are on the development branch. [Evidence at this commit](https://github.com/kai987/Three-Kingdoms2-King-mainland/tree/d3cd2e392240550d1cfec4a8fbf2355196fd9716/docs/benchmarks/observer-negative-lane-optimization) · [Reproduction instructions](benchmarks/observer-negative-lane-optimization/REPRODUCE.md) · [SHA-256 manifest](benchmarks/observer-negative-lane-optimization/SHA256SUMS)
