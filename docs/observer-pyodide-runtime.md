# Stage 4.1 · CPython allocation in the static Pyodide worker

**Keep the existing allocator.** The alternate allocator made July's five-turn window faster, but the window starting at 721 slowed by 116.25 ms. Its regression allowance was 49.70 ms. Both blocks for 721 favored the control, including the block where the candidate ran second. The experiment is closed under the predeclared cross-checkpoint requirement.

## What changed

The static online engine runs CPython 3.14.2 inside Pyodide 314.0.7 with Emscripten 5.0.3. The pinned distribution includes both standard malloc and mimalloc. The experimental worker requests `PYTHONMALLOC=mimalloc` before Python initializes. The diagnostic reads the active allocator from the running interpreter at worker readiness, after loading and after five turns. Every control reported `malloc` and every candidate reported `mimalloc`. This isolates an allocator setting using the distributed interpreter. No alternate compiler build was required. [Worker change](https://github.com/kai987/Three-Kingdoms2-King-mainland/commit/359093fc05d754b04d2690a4bb95d05a176d4fbb) · [Runtime probe](benchmarks/observer-pyodide-runtime/receipts.mjs)

The two static exports were served on loopback with the project's actual browser worker, catalog and Rust/WASM services. Python game code, Pyodide runtime binaries and JavaScript bindings, standard library, simulation WASM and all game assets were byte-identical. Four output paths differed, including the worker, its hash in index.html and two build manifests. The results apply to the browser application running locally in Chromium 156.0.8078.4 on an Apple M1 Pro. Public CDN loading time and handset performance were outside the measurement. [Export identities](benchmarks/observer-pyodide-runtime/builds.json) · [Frozen protocol](benchmarks/observer-pyodide-runtime/protocol.txt)

## Paired five-turn windows

Every checkpoint ran twice per build in reverse order. The table gives the median of ten uninstrumented public turn commands per arm. Times include simulation, validation, state transfer, full view reconstruction and rendering. Save export and canonical view hashing ran after each timed command. The original limit was a slowdown no greater than the larger of 25 ms and 3%.

| Start | Standard ms | mimalloc ms | Change in time | Actions and orders | Ranked pages | Logical offers |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 713.15 | 710.50 | −0.37% | 510 | 29 | 15 |
| 181 | 1,113.90 | 1,073.60 | −3.62% | 533 | 112 | 383 |
| 721 | 1,656.50 | 1,772.75 | **+7.02%** | 534 | 257 | 2,564 |
| 736 | 1,892.90 | 1,668.05 | −11.88% | 523 | 271 | 3,984 |

The two workers agreed on all 2,100 chronological actions and orders, 669 ranked pages and 6,946 logical offers, including ordered alternatives and rejection records. Across all 20 distinct turns the public browser views, save checksums and RNG states and draw counts matched exactly. The separate decision replay in each interpreter agreed with the public save and RNG for each turn. The July turn ended at RNG state 344408182 after 59,116 draws, with save SHA-256 `8e34b6a671fbb52490955bbbfd29324d374b27a3d89d903307ec4c01b95d5846`. All 80 timed window commands also reproduced their corresponding view and save. [Raw timings](benchmarks/observer-pyodide-runtime/raw/windows.jsonl) · [Per-turn verification](benchmarks/observer-pyodide-runtime/compare.py) · [All receipts](benchmarks/observer-pyodide-runtime/raw/)

## July turn 736 in isolation

Each session restored the same July save before every measured turn. The screen and independent confirmation used different fresh sessions. All observations are included. The two July tests passed the paired, median, mean and tail limits separately. The independent confirmation's maximum was 5.45% higher, within the 10% allowance.

| Metric | Screen control | Screen mimalloc | Confirmation control | Confirmation mimalloc |
| --- | ---: | ---: | ---: | ---: |
| Public commands | 12 | 12 | 24 | 24 |
| Median ms | 1,567.95 | 1,473.75 | 1,551.10 | 1,443.65 |
| Mean ms | 1,581.68 | 1,504.32 | 1,579.86 | 1,503.24 |
| P95 ms | 1,741.20 | 1,648.90 | 1,774.20 | 1,734.20 |
| Maximum ms | 1,741.20 | 1,648.90 | 1,843.30 | 1,943.80 |

The screen saved 94.20 ms (6.01%) with three wins in four pairs. Confirmation saved **107.45 ms (6.93%)** with seven wins in eight. Even the fastest confirmed candidate turn took 1,357.70 ms. The first five-turn block from turn 721 measured 1,691.40 → 1,835.20 ms and the reversed block measured 1,549.60 → 1,742.20 ms. A single July result would have missed this cost. These runs do not identify which operation inside turn 721–725 caused the difference. [Screen](benchmarks/observer-pyodide-runtime/raw/screen.json) · [Confirmation](benchmarks/observer-pyodide-runtime/raw/confirm.json)

| Median reduction still needed to cross | 1,400 ms | 1,200 ms | 1,000 ms | 950 ms |
| --- | ---: | ---: | ---: | ---: |
| Accepted control | 151.10 ms | 351.10 ms | 551.10 ms | 601.10 ms |
| Archived experiment | 43.65 ms | 243.65 ms | 443.65 ms | 493.65 ms |

## Startup and memory

Four separately instrumented launches per build gave median navigation-to-worker-ready times of 2,774.50 ms and 2,684.95 ms. The control worker had 195.1 MiB of WASM linear-memory capacity at startup and after each five-turn sequence. The candidate started at 323.8 MiB and ended at 388.6 MiB for turns 1 and 181, and 559.7 MiB for turns 721 and 736. Buffer capacity measures the memory accessible to the runtime. Resident memory also depends on the pages touched, browser processes and other allocations.


The paired 100-turn runs started from July. Each performed three compact reloads, switched to a year 184 game and restored the original campaign. Both ended with the same save SHA-256, `ebc3b18be6edbeb77e17d6df06b5749af264de086cd7e04f60dfebcd5ec2417e`. All 107 transferred buffers detached in each arm. The long sequence checks the final state and reload behavior. Per-turn ordered AI and view comparisons cover the 20-turn suite above.

| Diagnostic, MiB | Standard | mimalloc |
| --- | ---: | ---: |
| WASM capacity after 1 turn | 195.1 | 559.7 |
| After 50 turns | 234.1 | 559.7 |
| After 100 turns | 281.0 | 559.7 |
| After switching back | 281.0 | 776.0 |
| Peak sampled browser RSS during turns | 2,141.1 | 2,368.7 |
| Sampled browser RSS after switching back | 2,344.0 | 2,567.8 |

The candidate's capacity stayed level between the first and hundredth turns and grew again on restoration. During play, observed peak aggregate browser RSS increased by about 228 MiB. The RSS measure sums Chromium processes and can double-count shared pages. One pair of runs cannot establish long-term leak behavior or infer physical handset limits. The extra capacity and the measured regression at 721 both weigh against shipping this change. [Control memory timeline](benchmarks/observer-pyodide-runtime/raw/memory-A.json) · [Candidate memory timeline](benchmarks/observer-pyodide-runtime/raw/memory-B.json)

## Recovery and scope

Desktop and touch-emulated Chromium passed the normal command, missing employee, stale catalog and unknown-format cases on each build. Every damaged post-commit response triggered one full state read and exactly one command submission. The replacement worker resumed from the compact save and matched the following public turn. The experiment used neither physical phones nor the public site. No alternative PGO, LTO or pymalloc build was benchmarked. This result applies specifically to the bundled mimalloc option. [Desktop checks](benchmarks/observer-pyodide-runtime/raw/recovery-desktop-B.json) · [Touch checks](benchmarks/observer-pyodide-runtime/raw/recovery-touch-B.json) · [Summary](benchmarks/observer-pyodide-runtime/results.json)

## Delivery

All 32 focused Python browser-runtime and view-transport tests and three Node transport suites passed on the experimental checkout. The final technical revision restored the worker, and all 5,135 export files outside the two build manifests matched the original control byte-for-byte. The full branch workflow ran against that restored revision, with 34 successful jobs and 3 conditional skips. The later evidence and report commits contain only benchmark material and documentation. [Local checks](benchmarks/observer-pyodide-runtime/local-checks.json) · [Full CI](https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/48940409252) · [Job receipts](benchmarks/observer-pyodide-runtime/ci.json)

- [Control `a657b831986ccf2fda65b5d16ec9701db3c69b9c`](https://github.com/kai987/Three-Kingdoms2-King-mainland/commit/a657b831986ccf2fda65b5d16ec9701db3c69b9c)
- [Archived experiment `359093fc05d754b04d2690a4bb95d05a176d4fbb`](https://github.com/kai987/Three-Kingdoms2-King-mainland/commit/359093fc05d754b04d2690a4bb95d05a176d4fbb)
- [CI-verified technical revision `1cef72ded03e6af61cee9c57bf1896be10e2ee97`](https://github.com/kai987/Three-Kingdoms2-King-mainland/commit/1cef72ded03e6af61cee9c57bf1896be10e2ee97)
- [Immutable evidence `ebd9d84a37ed920d230703d39381018bbe04364c`](https://github.com/kai987/Three-Kingdoms2-King-mainland/tree/ebd9d84a37ed920d230703d39381018bbe04364c/docs/benchmarks/observer-pyodide-runtime)
- [Reproduction instructions](benchmarks/observer-pyodide-runtime/REPRODUCE.md) · [SHA-256](benchmarks/observer-pyodide-runtime/SHA256SUMS)
