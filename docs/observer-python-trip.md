# Complete browser turns with the interpreted connected-trip layout

**Python trip layout rejected.** July turn 736's median went from **1,854.45 to 1,810.00 ms** in the initial screen, 2.40% lower. The contemporaneous control set the maximum qualifying median at 1,831.27 ms. The experiment ended at its pre-registered performance gate.

## Complete-turn measurements

Each cell shows accepted Python / Python trip layout in ms. Each session ran the public observer command on three restores of the same July save. Validation, worker transfer, full reconstruction and rendering were timed. Restore, independent hashing and startup were outside the timer. All scheduled observations are included.

| Series | Median | Mean | P95 | Maximum | Paired wins | Result |
|---|---:|---:|---:|---:|---:|---|
| Screen (12 per build) | 1,854.45 / 1,810.00 | 1,841.55 / 1,891.77 | 2,123.90 / 2,201.30 | 2,123.90 / 2,201.30 | 2/4 | Fail |

Screen criteria: median passed, mean failed, paired wins failed, P95 passed. By restore position, control medians were 1,994.95, 1,673.65, 1,854.45 ms and candidate medians were 2,048.40, 1,719.30, 1,810.00 ms. Paired median differences favoring the candidate were 40.40, -145.60, 48.70, -30.40 ms.

The screen did not admit this candidate to independent confirmation. At 12 observations per build, nearest-rank P95 equals the maximum.

The screen requires at least 1.25% median savings, lower mean, three of four paired wins and P95 within 105% of control. Confirmation requires six of eight paired wins and maximum within 110% in addition to the same median, mean and P95 rules. [Protocol](benchmarks/observer-incremental-faction-planning/protocol.txt) · [Raw observations](benchmarks/observer-python-trip/)

## One source transformation

The candidate uses the archived `game/trip_kernel.pyx` and runs its exact `game/prepare_trip_kernel.py` source extractor on the archived `winter_forecast.py`. The generator removes the Cython directive line and replaces the single include with the generated Python `project` and `physical_facts` functions. The resulting module is byte-verified, SHA-256 `a7632d5b2e48219bb308db208336f6ecd298870fba6472f29a4b5dad61bc1ac6`. It keeps the archived lookup keys, 1,024-entry geometry LRU, dated route preparation, directed expected/conservative sequencing, scalar meal rounding, integer arithmetic and scoped projection reset. The forecast integration is byte-identical to B. The transport integration selects the distinct `remake.trip_layout` module in Emscripten and preserves the ordinary outside-scope path. The module is checked into the experiment commit. Building the game does not invoke the generator or a compiler for this component.

Chromium reported `SourceFileLoader` for `/tk2/source/remake/trip_layout.py`. Its key functions were Python functions with code objects pointing at that file. The verified game ZIP contained no shared library or wheel. Its only changed members were the trip module, transport candidates and winter forecast. The runtime, march WASM, JS worker, view transport and UI scripts matched the control hashes. [Original and generated source hashes](benchmarks/observer-python-trip/generation.json) · [Control and candidate asset identities](benchmarks/observer-python-trip/freeze.json)

A is the accepted control, B the rejected compiled source reference and C the interpreted experiment. The historical B confirmation remains 1,599.80 → 1,583.35 ms (1.03%, six paired wins), below the required 1.25%. No historical timing was used to compute C's savings, threshold or compiler-specific effect. [Archived compiled experiment](observer-connected-trip.md)

## Browser correctness and lifetime

Fresh A/C replays matched all 1,910 logical offers, 70 ranked pages, ordered rejections/alternatives and 107 chronological actions/orders. The RNG state/draw count, save checksum (`8e34b6a671fbb52490955bbbfd29324d374b27a3d89d903307ec4c01b95d5846`) and full reconstructed view matched. The historical B semantic digest also matched. Across three candidate restores the Python path handled 679 misses and left 763 outer hits in place each time. It executed 980 numerical projections on the first restore and zero on each repeat; the repeated 980 fact requests used the shared route LRU. Each turn created one dated context, left zero live dated contexts after completion, and kept 678 immutable catalog layouts. A controlled 1,025-layout case confirmed bounded eviction at 1,024, promotion on use and replacement on switching catalog.

The 38 paired physical cases covered both directions, land, river, embarkation and sea, expected/conservative dates, changed troops, snow, ice closure/reopening, blocking, exhaustion and exception cleanup. They verified independent writable facts, memo identity and an exact protected ration of 4933896335751422062323225962 for the large-integer input. All ten accounting and error-path checks passed in both live browser interpreters, including successful shipments/purchases, reservation, cancellation and rollback. These are new candidate observations. [July decisions](benchmarks/observer-python-trip/short-candidate.json) · [Coverage](benchmarks/observer-python-trip/coverage-candidate.json) · [Lifetime test](benchmarks/observer-python-trip/lifetimes.json) · [Physical cases](benchmarks/observer-python-trip/edges-candidate.json) · [Accounting fixtures](benchmarks/observer-python-trip/fixtures-candidate.json)


## Artifact, startup and memory

The verified Python bundle changed from 1,036,247 to 1,039,632 bytes (+3,385). C adds no extension download or dynamic link step. Three fresh Chromium processes per build on Apple M1 Pro measured startup separately from acceptance.

| Cold diagnostic median | A | C |
|---|---:|---:|
| Navigation to ready | 2,933.0 ms | 3,080.1 ms |
| Bundle download on loopback | 6.6 ms | 9.0 ms |
| Bundle unpack | 36.2 ms | 35.4 ms |
| Wasm capacity after the same restored turn | 204,537,856 B | 204,537,856 B |
| Python GC-tracked objects after that turn | 424,397 | 418,030 |

Linear-memory capacity and tracked-object counts measure different aspects of memory. The cold diagnostics do not measure real public-network latency or long-run process RSS.

## Validation gates

The failed screen stopped the four-window latency and 20-turn semantic comparisons for C.

The failed gate stopped the 720-/180-turn campaigns, the 27 long-sequence reloads, 100-turn memory soak and extended desktop/touch recovery. The accepted runtime is restored on the development branch. This closes the bounded trip-layout experiment.

Control `58f1e2f1be54d38bbe01ee1fcfcbe2fe138e0265`, accepted runtime source `826005ac29bd8c4a15cfb49075fb1fda8cff6ad6`, archived B `a0f61424781a282bacded6b5f4318c3e4ded133b`, interpreted C [`5a866102`](https://github.com/kai987/Three-Kingdoms2-King-mainland/commit/5a8661023c6828a5f2b1f5c67c210b98dca3e864). [Reproduce](benchmarks/observer-python-trip/REPRODUCE.md) · [Verify archived data](benchmarks/observer-python-trip/verify.py)

## Final development-branch verification

The full workflow tested the restored accepted runtime at [technical commit `e8bc048c`](https://github.com/kai987/Three-Kingdoms2-King-mainland/commit/e8bc048c96cc6bb856ddf9fb1597a3cae7e1c9a3). 34 jobs passed and 3 were skipped by workflow conditions. The interpreted candidate was executed locally in Chromium/Pyodide. The exact technical rebuild reproduced the control Python bundle, march WASM, Pyodide and browser scripts. This CI receipt and report are an evidence-only follow-up. [Full CI](https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/48715163137) · [Job receipts](benchmarks/observer-python-trip/ci.json) · [Exact rebuild](benchmarks/observer-python-trip/technical-build.json) · [File checksums](benchmarks/observer-python-trip/SHA256SUMS)
