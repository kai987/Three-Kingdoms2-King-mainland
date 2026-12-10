# Cython/Pyodide supply-planning pilot

**Rejected at the initial screen.** Compiling all three supply modules increased July turn 736 median latency by 142.40 ms, from 1,741.35 to 1,883.75 ms (+8.18%). The accepted development engine continues to use its existing Python modules, Rust/WASM kernels and browser wire protocol.

## Full Chromium turns

The two exports used the same Apple M1 Pro, Chromium 156.0.8078.4, July checkpoint, runtime and AI configuration. Four fresh paired browser sessions each restored the input three times per build. Every scheduled observation was included. The public command completed simulation, validation, worker transfer, full view reconstruction and rendering inside the timer. Hashing and restore were outside it. [Frozen build identities](benchmarks/observer-cython-pilot/freeze.json) · [Protocol](benchmarks/observer-incremental-faction-planning/protocol.txt) · [Raw sessions and wheel](benchmarks/observer-cython-pilot/)

| Screen criterion | Python | Cython | Result |
|---|---:|---:|---|
| Median, at least 1.25% lower | 1,741.35 ms | 1,883.75 ms | Failed |
| Mean, lower | 1,896.43 ms | 1,906.65 ms | Failed |
| Paired median wins, at least 3 out of 4 | | 1 | Failed |
| P95, within 105% of control | 3,565.50 ms | 2,800.90 ms | Passed |

With 12 observations, nearest-rank P95 equals maximum. Session median savings (positive favors Cython) were +18.90, -97.60, -43.50, -221.90 ms. Across restore positions 1, 2 and 3, control medians were 1,962.10, 1,644.80, 1,750.60 ms and candidate medians were 2,104.95, 1,883.75, 1,645.30 ms. The first restore was the slowest position for both. The 3,565.50 ms control outlier is included. The control median was 341.35 ms above 1,400 ms and 741.35 ms above one second. This experiment does not establish a performance floor. [Recomputed screen](benchmarks/observer-cython-pilot/screen.json)

## Execution and correctness

All three original files compiled without algorithm edits. Pyodide loaded the qualified extensions from the verified game bundle. All three entry points were Cython functions. The measured artifacts used CPython 3.14.2, Emscripten 5.0.3, Pyodide 314.0.7, ABI 2026_0, Cython 3.3.2 and pyodide-build 0.39.4. Normal bounds, negative-index and division semantics were enabled. Annotation typing and type inference were off. Model classes, allocation candidates and their cached properties kept their Python definitions.

On the public July command, diagnostics intercepted 70 candidate builds, 27 granary networks, 27 regional planners, 22 commits and four reserve refreshes in each build. A separate replay in each actual browser interpreter compared all **1,910** logical offers, ordered rejections, ranked alternatives, 107 chronological actions/orders, decision receipts, RNG state and draw count, save and complete reconstructed browser view. The closing RNG was 344408182 after 59,116 draws. Every timed restore returned the same save checksum. The diagnostic wrappers used Python-callable outer entry points and actual yielded values. Internal Python call-frame counters have different coverage under compilation. [Control receipts](benchmarks/observer-cython-pilot/short-control.json) · [Compiled receipts and module hashes](benchmarks/observer-cython-pilot/short-candidate.json)

Ten checks in each live interpreter exercised ordinary dispatch, a local purchase, a regional purchase that retains purchased stock after dispatch failure, a granary reservation and shipment, cancellation, reserve refresh, proactive processing, and rollback after a successful payment. They also exercised arbitrary-precision arithmetic, generator close/throw, and Candidate copying, cached keys and pickle round-trip. An additional diagnostic interrupted the first live city offer, verified propagation out of the compiled generator, release of lane, roster and commitment contexts, and the original saved state and revision. The July page recorder observed the city, relief and transshipment streams at their shared output boundary. It does not establish successful dispatch of every optional channel. [Mutation fixtures](benchmarks/observer-cython-pilot/fixtures-candidate.json) · [Unwinding receipt](benchmarks/observer-cython-pilot/context-candidate.json)

## Loading and memory

The self-hosted wheel was 261,767 bytes. The verified Python ZIP grew from 1,036,247 to 1,295,098 bytes (+258,851), within the existing 4 MiB limit. Both builds used the exact same Pyodide and march WASM bytes. Cold diagnostics used three new Chromium processes per build, separate from timing. Ready time includes page startup. The candidate's verification/import interval includes dependency imports, hashing and dynamic linking. It overlaps work the control performs later at initialization and cannot be added to the difference in ready time.

| Cold diagnostic median | Python | Cython |
|---|---:|---:|
| Navigation to engine ready | 2,905.4 ms | 3,115.4 ms |
| Python bundle download on loopback | 16.5 ms | 18.9 ms |
| Bundle unpack | 32.8 ms | 41.2 ms |
| Explicit extension verification and import | N/A | 553.0 ms |
| Wasm linear-memory capacity after the replay | 204,537,856 bytes | 205,455,360 bytes |
| Python GC-tracked objects after the replay | 424,397 | 424,991 |

These measurements cover one restored late-game turn. They do not measure long-run growth, process RSS or production-network download time. The earlier 526.1 ms candidate-page profile included callees and native work. The screen does not identify the individual cause of the slower median. [Per-session startup and memory samples](benchmarks/observer-cython-pilot/)

## Decision and scope

The initial screen ended retention validation. Independent confirmation, the four five-turn windows, 2,100-action/669-page parity, 720-/180-turn campaigns, the 27 reloads, the 100-turn memory soak, and extended desktop/touch worker recovery were not run for the compiled candidate. Development stopped at the three-module boundary. The measured wheel and the worker/build changes are archived for reproduction.

Control `0629ad3cda9866ee70c5174a13b2ce4be0bdf9ee`. Accepted runtime source `826005ac29bd8c4a15cfb49075fb1fda8cff6ad6`. The accepted runtime and equipment-delta rejection remain intact. [Build instructions](benchmarks/observer-cython-pilot/BUILD.md) · [Loader patch](benchmarks/observer-cython-pilot/loader.patch.gz) · [Independent verification](benchmarks/observer-cython-pilot/verify.py)

## Development branch verification

The full CI workflow on [technical commit `069fdbec`](https://github.com/kai987/Three-Kingdoms2-King-mainland/commit/069fdbecce04c73f16be0d8b078c6df14184e3a8) passed. 34 jobs succeeded and 3 were skipped by workflow conditions. CI exercised the accepted runtime. The compiled browser checks and measurements are the local pilot receipts above. Rebuilding the technical commit reproduced the control's Python ZIP, WASM, Pyodide and browser transport assets. This CI receipt is an evidence-only follow-up on `codex/observer-compute-kernels`. [CI run](https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/48616095993) · [Job receipts](benchmarks/observer-cython-pilot/ci.json) · [Rebuild hashes](benchmarks/observer-cython-pilot/technical-build.json) · [File checksums](benchmarks/observer-cython-pilot/SHA256SUMS)
