# Stage 4.2 · CPython pymalloc in the static browser engine

**The candidate did not clear the retention criteria.** In independent confirmation the stock median was **1,572.15 ms**, versus **1,512.35 ms** for pymalloc (3.80% saving). The stock build remains the published-runtime reference. [Frozen decision criteria](benchmarks/observer-pymalloc/protocol.txt) · [Recomputed results](benchmarks/observer-pymalloc/results.json)

## Consecutive public browser turns

Each checkpoint ran two reversed blocks, five consecutive commands in each session per arm. Medians combine the ten observations for each arm and checkpoint. A is official Pyodide, B the local rebuild with the original allocator, C the matched pymalloc build. Savings are positive for lower latency. Each checkpoint passed the regression limit of max(25 ms, 3%) against A.

| Starting turn | A ms | B ms | C ms | C saving vs A | C saving vs B |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 715.00 | 760.05 | 699.65 | 2.15% | 7.95% |
| 181 | 1,035.50 | 1,021.45 | 980.40 | 5.32% | 4.02% |
| 721 | 1,518.55 | 1,561.50 | 1,481.60 | 2.43% | 5.12% |
| 736 | 1,508.85 | 1,534.85 | 1,449.50 | 3.93% | 5.56% |

## July turn 736 in isolation

All commands were timed through authoritative execution, validation, full browser response handling, hydration and rendering. Startup, restore, export and hashing were outside the clock. Both stages used three restores per arm per fresh session. The 12 observations per arm in the screen and the 24 per arm in the independent confirmation remain separate. Every scheduled sample is included.

| Stage and arm | Median ms | Mean ms | P95 ms | Max ms |
| --- | ---: | ---: | ---: | ---: |
| Screen A | 1,555.95 | 1,566.51 | 1,738.80 | 1,738.80 |
| Screen B | 1,586.65 | 1,597.58 | 1,840.70 | 1,840.70 |
| Screen C | 1,415.35 | 1,446.72 | 1,680.00 | 1,680.00 |
| Confirm A | 1,572.15 | 1,587.68 | 1,747.90 | 1,870.20 |
| Confirm B | 1,562.55 | 1,573.61 | 1,687.20 | 1,771.50 |
| Confirm C | 1,512.35 | 1,509.69 | 1,703.00 | 1,735.30 |

The initial screen saved 9.04% against stock and won 3/4 session comparisons. Independent confirmation won 6/8 and saved 3.21% versus the matched rebuild. The required median saving against A was 5%, alongside a lower mean, at least six wins, P95 within 105% and maximum within 110%. [Complete samples](benchmarks/observer-pymalloc/raw/)

| Median time still to remove to cross | 1,400 ms | 1,200 ms | 1,000 ms | 950 ms |
| --- | ---: | ---: | ---: | ---: |
| A | 172.15 ms | 372.15 ms | 572.15 ms | 622.15 ms |
| C | 112.35 ms | 312.35 ms | 512.35 ms | 562.35 ms |

## What the rebuild isolates

| Build | CPython 3.14.2 | Runtime allocator | Interpreter WASM bytes |
| --- | --- | --- | ---: |
| A | Official Pyodide 314.0.7 | malloc | 9,598,218 |
| B | Rebuilt, --without-pymalloc | malloc | 9,611,960 |
| C | Rebuilt, --with-pymalloc | pymalloc | 9,621,794 |

A is the release reference. B controls for rebuilding locally. C versus B estimates the effect of changing the allocator within that rebuild. Both local arms used Pyodide's nine CPython patches, Emscripten 5.0.3, the same release libraries and bridge, the same source date and optimization flags. All three Python archives contained the same 352 object names. B's pyconfig.h matched the upstream release header byte-for-byte. C changed the WITH_PYMALLOC define. Only five of 353 compiled object files differed between local arms. The running workers reported the expected allocator before load, after load and after the five-turn replay. C's bundled sysconfig metadata reflects the allocator selection. [Build inventory and hashes](benchmarks/observer-pymalloc/builds.json) · [Input checksums](benchmarks/observer-pymalloc/inputs.sha256)

The static game exports came from `d15e56eef0c43c8be90a5e08856a0f24d8786a65`. Game Python, UI, worker, catalogs and auxiliary Rust/WASM were identical. Only interpreter WASM, linked module glue, C's allocator metadata and derived asset manifests could differ. The rebuild uses the original Pyodide static dependencies, including the bridge, and recompiles the CPython library and main entry. This is an isolated experiment with self-hosted exports served on loopback. It measures the browser game on an Apple M1 Pro in Chromium 156.0.8078.4. Public network performance and physical phones remain outside the test.

## Correctness

The 20 distinct public turns matched in all three workers on full reconstructed view hashes, save checksums, RNG states and draw counts. Each interpreter separately replayed the same inputs with ordered decision recording. All **2,100 chronological order/action entries**, **669 ranked pages** and **6,946 logical offers** agreed, including ordered alternatives, failure records and AI strategy digests. Each replay's save and RNG matched its public command. The 120 uninstrumented window commands also matched the corresponding views and saves. The single-turn July sessions checked save identity after the timed interval. [Replay comparison](benchmarks/observer-pymalloc/verify.py) · [Raw browser receipts](benchmarks/observer-pymalloc/raw/)

## Why investigate turns 721–725?

The earlier Stage 4.1 mimalloc run slowed down across that window. We captured a diagnostic replay of that exact earlier build (M), alongside A/B/C, outside the current acceptance schedule. Each row sums five consecutive commands. Phase timings use nested accounting in milliseconds. GC overlaps those phases. Counts come from separate workers with a forwarding allocator wrapper in the CPython MEM and OBJ domains.

| Arm | Object allocation calls | Non-null object frees | Collections | GC ms | Economic planning ms | Transport ms | Validation ms | JSON encode ms |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| A | 13,474,756 | 12,608,134 | 384 | 186.6 | 1,246.6 | 2,606.6 | 491.9 | 279.6 |
| B | 13,474,757 | 12,608,115 | 384 | 189.1 | 1,226.8 | 2,582.8 | 510.1 | 269.2 |
| C | 13,475,528 | 12,609,031 | 384 | 147.1 | 1,193.0 | 2,523.0 | 477.0 | 243.7 |
| M | 13,475,627 | 12,608,789 | 383 | 151.6 | 1,122.8 | 2,526.0 | 485.1 | 245.6 |

The workload generated about 2.5–2.9 million object allocation calls per turn. Calls include interpreter bookkeeping and have no one-to-one relationship with live game objects. Collection time clustered on 722 and 724. In the M phase trace, WASM capacity expanded from roughly 466 to 560 MiB during 721 and held there. In C it grew from about 195 to 234 MiB during 725. The A and B phase traces stayed level. The M replay showed no consistent penalty in the measured planning, validation or collection totals. These observations do not establish a single cause for the earlier slowdown. The original failed gate stands. [Per-turn totals](benchmarks/observer-pymalloc/results.json) · [Allocator instrumentation](benchmarks/observer-pymalloc/count.c) · [Stage 4.1](observer-pyodide-runtime.md)

## Memory, reloads and recovery

Each build ran a separate 20-turn sequence starting at July 736. Each tab reloaded a compact save three times, switched to the year 184 scenario and restored the original campaign. Final SHA-256 was identical in all three runs (`18d6623e4665e0fa7f1848a08ded6bcf1f73a194bcf6746674e79010436b6657`). All transferred response buffers detached. Peak browser RSS sums Chromium processes during the commands, so some shared pages may be counted repeatedly. WASM capacity is the addressable buffer size. A single memory sequence does not establish long-term leak freedom.

| Arm | Ready capacity MiB | Peak capacity MiB | Final capacity MiB | Peak aggregate RSS MiB |
| --- | ---: | ---: | ---: | ---: |
| A | 155.4 | 268.6 | 268.6 | 2,060.2 |
| B | 195.1 | 234.1 | 234.1 | 2,038.7 |
| C | 162.2 | 280.3 | 280.3 | 2,120.4 |

C's peak RSS changed by +2.92% and its peak WASM capacity by +4.35% against the 10% and 20% growth limits. Desktop and touch-emulated Chromium exercised each runtime with stale catalog state, missing employees and an unsupported compact reply. Each post-commit fault issued one command and one full read. A fresh worker resumed the compact save at the expected next-turn checksum. [Memory and recovery records](benchmarks/observer-pymalloc/raw/)


## Decision and verification

The July confirmation saved 59.80 ms. It needed a saving of at least 78.61 ms to clear the 5% requirement. The candidate passed the remaining timing limits, including all four window comparisons. The 20-turn memory observations are diagnostic only. The stopping rule excluded the full 100-turn qualification run. The tested custom build remains reproducible through the experiment scripts. The standard static application retains its original pinned runtime. No LTO or PGO variant, release, deployment or change to simulation rules was part of Stage 4.2.

The full development-branch workflow on `090108f107a1fc103df038655de26a4186b60040` recorded 34 successful jobs and 3 conditional skips. It checked the repository's standard engine. The custom browser builds were evaluated separately on the local host. Benchmark samples and this report were committed after the technical checks. [CI run](https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/48946370472) · [Job receipts](benchmarks/observer-pymalloc/ci.json)

- [Application baseline `d15e56eef0c43c8be90a5e08856a0f24d8786a65`](https://github.com/kai987/Three-Kingdoms2-King-mainland/commit/d15e56eef0c43c8be90a5e08856a0f24d8786a65)
- [Technical scripts and parity evidence `090108f107a1fc103df038655de26a4186b60040`](https://github.com/kai987/Three-Kingdoms2-King-mainland/commit/090108f107a1fc103df038655de26a4186b60040)
- [Immutable results `5a0368c45cab065f3fbb9b51ebbcf809f00cd105`](https://github.com/kai987/Three-Kingdoms2-King-mainland/tree/5a0368c45cab065f3fbb9b51ebbcf809f00cd105/docs/benchmarks/observer-pymalloc)
- [Reproduction guide](benchmarks/observer-pymalloc/REPRODUCE.md) · [SHA-256 manifest](benchmarks/observer-pymalloc/SHA256SUMS)
