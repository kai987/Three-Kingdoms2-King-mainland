# Stage 4.9 preregistration

Freeze before new browser observations. Development control 1d07cb91c8e9a7d8f72c750f9ca3448786cea1b3. Use the identical two archived Stage 4.8 exports, A at 0f6d83f78dc75493ba0550cc703c29c8c0238cfa and B at 69542701077c227d0f0f14127c269955c2b958f4. Verify every file against the pinned manifests. The only proposed game change is B's five Python modules and their focused tests. The offline hook fix stays. No change to gameplay, runtime flags, browser version, GC policy, public commands or restore behavior. The earlier rejection remains recorded separately.

## Before measuring latency

Require the pinned four save hashes, the same other-scenario input, Chromium 156.0.8078.4, Pyodide and WASM. Replay five turns per checkpoint per build, comparing all ordered action receipts, alternatives, RNG, supply pages, saves and views to each other and the previous archive. Recheck both archived 720+180 campaign streams, 27 reloads and final hashes against the unchanged source trees. Reuse those byte-identical native receipts. Repeat desktop and touch-emulated recovery, including the injected failures and worker restart.

## Isolated RSS and memory

Run one browser at a time. Obtain the browser process list from CDP, and read RSS from ps for those processes only, in a single sample. Record per-process-type contributions to that same total. Keep the normal worker, V8 measurement, approximately 200 ms polling loop and subsequent snapshot for each turn. Do not modify browser heap flags, trigger extra garbage collection, adjust a peak by a baseline, or include another application's processes.

First measure identical-build variability with four same-build pairs AA BB BB AA, one turn per session. Report cold, ready, loaded and first command separately. These controls cannot qualify a candidate. Then run four independent 100-turn pairs in order AB BA BA AB, starting at 736 with a fresh browser for each member. Follow each campaign with three compact reloads, another scenario and restoration of the original campaign. Log aggregate host conditions before and after each run. Wait for a quiet start before each pair or timing stage, with one-minute load at most the logical CPU count and reported available memory at least 20 percent. Do not close other user applications. Record load excursions and keep every observation.

Require candidate raw maximum RSS across the 100 commands at most 110% of the control and WASM high-water capacity at most 120%, in every matched pair and overall. Use unrounded bytes. Include all snapshots in the WASM comparison. Require matching final checksums, turn sequences and healthy response buffers. Report the extra memory relative to ready and restored, and the change during sustained play separately. Neither these differences nor process-specific diagnostics can waive a failed raw limit.

## Independent timing and decision

Separately run the normal untimed parity checks and uninstrumented latency suite, even if memory fails. No simultaneous local profiling, native tests or other benchmarks. Use the Stage 4.8 complete browser window and July procedures with new samples. Require all four counterbalanced five-turn medians within max(25 ms, 3%) of the corresponding control. For July 736, screen four paired sessions AB BA BA AB with three restores per build per pair. Require median improvement at least 1.25%, lower mean, three or more paired wins, P95 at most 105% of A. On success only, confirm with eight new pairs BA AB AB BA AB BA BA AB, same thresholds and at least six wins, maximum at most 110%. Report absolute distance from 1,350 and 1,000 ms. No outcome-dependent extra samples. Keep incomplete observations on infrastructure failure and identify the affected scope.

Retain B on the development branch only if memory, timing, exact behavior, local checks and full CI all pass. Otherwise keep the accepted game code and preserve the diagnostics. Publish to the development branch only. No PR, production deployment or release.
