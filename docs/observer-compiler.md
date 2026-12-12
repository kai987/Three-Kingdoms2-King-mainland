# Stage 4.3 · Independent LTO and PGO experiments in the browser

**Keep the official runtime.** PGO reduced the isolated July median by 4.87% against the official build and 6.99% against the matched rebuild. It fell short of the 5% release threshold against stock and slowed the five-turn window starting at 736. LTO was 0.52% slower than stock in the initial July screen and exceeded the regression limit at both late checkpoints. All four builds produced identical gameplay results.

## Builds and training

Tests used the browser application on loopback, with a separate Chromium process per session. The same Apple M1 Pro ran all four builds. Each used CPython 3.14.2, Pyodide 314.0.7, Emscripten 5.0.3, the standard malloc allocator and the original game logic. The application baseline was `c7d76c221a4b1a49e0d0bd089d35826decbc88fa`. Its game, source and crate trees matched the Stage 4.2 exports from `d15e56eef0c43c8be90a5e08856a0f24d8786a65`. We reused the same official and matched-control binaries. The worker, Python game ZIP, scenario catalogs, standard library and auxiliary game WASM were identical in all arms. Only the linked interpreter and module glue, plus the derived build manifest, could differ.

| Arm | Intervention | Interpreter WASM bytes |
| --- | --- | ---: |
| A | Official distribution | 9,598,218 |
| B | Matched rebuild with standard compiler settings | 9,611,960 |
| L | Full LTO at compilation and link | 10,969,700 |
| P | Training-profile use with LTO off | 9,283,554 |

All 352 CPython objects in L contained LLVM bitcode. G, the training interpreter, and P used regular WASM objects. Static third-party libraries and the Pyodide bridge came from the same upstream release. The LTO link selects the SDK's compatible system libraries. The comparison to B controls for rebuilding CPython itself.

PGO used two fresh campaigns, 190-01 with seed 843001 and 208-10 with seed 843002, each for 12 complete observer commands. All benchmark inputs stayed outside training. LLVM collected 21,781 functions. A separate IR emission of the production evaluation loop with the same profile-use invocation contained 589 branch-weight metadata entries and the same 5,150,863 entries for _PyEval_EvalFrameDefault as the merged training profile. No profile mismatch warnings were accepted. The generated counters cover interpreter startup and gameplay. The timing builds ran without profile collection.

The first training module failed to initialize when upstream C++ symbol cleanup removed part of a profiling identifier. The training link now preserves the symbols. The two measured links use the standard cleanup. An initial PGO preflight navigation preceded the loopback server becoming available. The subsequent complete run used the same export. Neither startup failure produced a benchmark sample. [Build hashes and compiler receipts](benchmarks/observer-compiler/builds.json) · [Training turns](benchmarks/observer-compiler/training.json) · [Indexed profile](benchmarks/observer-compiler/train.profdata.gz)

## Behavioral parity and consecutive turns

Every interpreter matched all 2,100 chronological actions and orders, 669 ranked pages and 6,946 logical offers, including the exact order of alternatives and rejection records. Each of the 20 distinct public turns matched its corresponding save, RNG state, draw count and fully hydrated browser view. Each interpreter's separate decision replay reproduced the public game's saves and RNG. The 160 timed window commands also reproduced the corresponding views and saves. The July result was `8e34b6a671fbb52490955bbbfd29324d374b27a3d89d903307ec4c01b95d5846`, with RNG state 344408182 after 59,116 draws. [Checks](benchmarks/observer-compiler/verify.py) · [Window samples](benchmarks/observer-compiler/raw/)

Two five-turn blocks ran in reversed order per starting point. Each cell is the median latency in milliseconds across ten commands per arm. Positive percentages indicate lower latency relative to A. The per-window regression ceiling is the larger of 25 ms and 3% of A.

| Start | Official | Rebuilt | LTO | PGO | LTO saving | PGO saving |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 703.80 | 706.85 | 693.45 | 704.85 | +1.47% | -0.15% |
| 181 | 1,112.00 | 1,031.90 | 1,084.50 | 1,037.90 | +2.47% | +6.66% |
| 721 | 1,583.60 | 1,565.60 | 1,675.30 | 1,570.95 | -5.79% | +0.80% |
| 736 | 1,541.10 | 1,677.20 | 1,621.70 | 1,612.45 | -5.23% | -4.63% |

## July turn 736 in isolation

The timer spans each public observer command through rendering, including the complete simulation, validation, response and view reconstruction. A fresh browser restores the identical checkpoint for each of three commands in a session. Save verification happens afterwards. All scheduled observations are included. Only a screen pass advances to the independent confirmation stage. Thresholds are 5% median improvement against A, lower mean, at least 75% paired wins, P95 at most 105% and maximum at most 110%. Confirmation also requires a lower median than B. [Frozen schedule](benchmarks/observer-compiler/protocol.txt) · [Recalculated results](benchmarks/observer-compiler/results.json)

| Stage | Build | n | Median ms | Mean ms | P95 ms | Max ms | Wins vs A | Stage result |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| Screen | Official | 12 | 1,648.70 | 1,690.05 | 2,000.50 | 2,000.50 | — | Control |
| Screen | Rebuild | 12 | 1,675.80 | 1,695.84 | 1,990.50 | 1,990.50 | — | Control |
| Screen | LTO | 12 | 1,657.35 | 1,689.42 | 1,886.60 | 1,886.60 | 2/4 | Fail |
| Screen | PGO | 12 | 1,565.50 | 1,615.71 | 1,932.00 | 1,932.00 | 3/4 | Pass |
| Confirm | Official | 24 | 1,595.60 | 1,621.74 | 1,789.50 | 1,991.60 | — | Control |
| Confirm | Rebuild | 24 | 1,631.85 | 1,626.85 | 1,803.80 | 1,822.30 | — | Control |
| Confirm | PGO | 24 | 1,517.85 | 1,550.08 | 1,764.00 | 1,800.30 | 7/8 | Fail |

## Memory and restart behavior

Runs start at July 736 and include three compact reloads and a switch to year 184 and back. All arms at each length produced identical final checksums, and all response buffers detached. Desktop and touch-emulated Chromium recovered after each of three committed-reply faults with a single read and one command submission. A fresh worker reproduced continuation from the compact save. RSS sums processes and may count shared pages multiple times. Linear-memory capacity is the WASM buffer size. The 20-turn diagnostic cannot establish long-term memory behavior. [Raw receipts](benchmarks/observer-compiler/raw/)

| Turns | Arm | Peak RSS MiB | Max WASM capacity MiB | Memory bounds | Eligible |
| ---: | --- | ---: | ---: | --- | --- |
| 20 | Official | 2,057.9 | 281.0 | Control | — |
| 20 | Rebuild | 2,043.9 | 234.1 | Control | — |
| 20 | LTO | 2,079.9 | 234.1 | Pass | No |
| 20 | PGO | 1,964.7 | 234.1 | Pass | No |

## Decision

Keep the official runtime. LTO failed the repeated July screen, with two wins in four and a 0.52% higher median than stock. Its 721 and 736 windows also exceeded the regression ceiling. PGO cleared the initial screen by a narrow margin, then saved 77.75 ms (4.87%) in independent confirmation. The threshold required 79.78 ms. Its P95 and maximum were lower and it won seven of eight comparisons. The difference between the observed gain and the threshold is small relative to session variation.

The consecutive July window supplies a second reason to decline PGO. The median increased by 4.63% against the official baseline. Both blocks favored stock, 1,548.70 vs 1,638.20 ms and 1,533.50 vs 1,611.20 ms. PGO improved on the matched rebuild in this window, which itself took 1,677.20 ms across ten commands. The two control arms help distinguish a compiler gain within a custom toolchain from the experience users get with the existing distribution.

The accepted July confirmation median leaves 595.60 ms to reach one second. PGO still leaves 517.85 ms. Both candidates stopped before full 100-turn memory qualification. Only the two independent compiler experiments were run. The default application, games in progress, published site and release configuration are unchanged.

## Delivery

The full development-branch workflow on `59dc54d55c90d88dd644e52ec99dc0fd1b78f7c7` recorded 34 successful jobs and 3 conditional skips. CI covered the standard application. The compiler variants were built and tested separately in local Chromium 156.0.8078.4. Each disposable build used the same game source. The accepted distribution retains its pinned upstream runtime. Network startup on the public site and physical phones were outside the experiment. [CI run](https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/48949311853) · [Job receipts](benchmarks/observer-compiler/ci.json)

- [Development baseline `c7d76c221a4b1a49e0d0bd089d35826decbc88fa`](https://github.com/kai987/Three-Kingdoms2-King-mainland/commit/c7d76c221a4b1a49e0d0bd089d35826decbc88fa)
- [Compiler scripts and four-way parity checks `59dc54d55c90d88dd644e52ec99dc0fd1b78f7c7`](https://github.com/kai987/Three-Kingdoms2-King-mainland/commit/59dc54d55c90d88dd644e52ec99dc0fd1b78f7c7)
- [Immutable evidence `bb3e60a56d3662a1c15d31e11b41320aa3cf35cf`](https://github.com/kai987/Three-Kingdoms2-King-mainland/tree/bb3e60a56d3662a1c15d31e11b41320aa3cf35cf/docs/benchmarks/observer-compiler)
- [Reproduction guide](benchmarks/observer-compiler/REPRODUCE.md) · [SHA-256 manifest](benchmarks/observer-compiler/SHA256SUMS)
