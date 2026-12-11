# Observer turn latency across browser and native runtimes

**Keep the shipped Web Worker runtime. Use the existing local CPython game as the reference for larger architectural changes.** On the same July turn, Chromium completed the static game in **1,841.35 ms** and the local game in **1,387.00 ms**. Both finished rendering, paid the same orders and returned the same game state. The local path saved 454.35 ms (24.7%) on this host. It establishes that the engine can deliver a materially faster complete turn. A static-site change that achieves the same gain remains an open engineering problem. [Paired results and raw statistics](benchmarks/observer-runtime-architecture/analysis.json)

## Baseline and measurement design

The control was development head `40aafbe08d49362541162a160a9ec0156f27a617`. The accepted game source matched `826005ac29bd8c4a15cfb49075fb1fda8cff6ad6`. The preceding technical CI revision was `e8bc048c96cc6bb856ddf9fb1597a3cae7e1c9a3`. The input was scenario 227-02, seed 850501, immediately before each specified turn. The manifest pins the four input saves, game/source/crate trees, native dylib, all relevant browser artifacts and the 649,221,310-byte control export. [Baseline and SHA-256s](benchmarks/observer-runtime-architecture/baseline.json) · [Reproduction](benchmarks/observer-runtime-architecture/REPRODUCE.md)

| Configuration | Command implementation | Observed July backend |
|---|---|---|
| A. Accepted static browser | Chromium 156.0.8078.4, worker, Pyodide 314.0.7, CPython 3.14.2, WASM auxiliary callback | Python march context, 73 WASM requests |
| B. Static Python reference | Same export and worker. Remove the installed web callback before campaign creation | Python march context, zero auxiliary ABI calls |
| C. Native Python reference | Native CPython 3.14.2, same BrowserRuntime and public command, explicit Python context | Zero native ABI calls |
| D. Native Rust assistance | Same as C, explicitly select the supported Rust contexts at BrowserRuntime entry | Rust ABI 1, 873 calls on first July restore and 872 on repeats |

Configuration A installs a JS/WASM callback independently of the march backend. Setting the environment alone would leave that callback active in B. D also enables native path and march-leg requests that A handles in Python. Per-operation receipts and the separate equal-request experiment below distinguish these two effects. C and D generate the same encoded reply and compute the browser's next cache token using the shipped JS reconstruction code outside the clock. All four execute the full public command. [Browser harness](benchmarks/observer-runtime-architecture/browser.mjs) · [Native harness](benchmarks/observer-runtime-architecture/native.py) · [Tracked boundaries](benchmarks/observer-runtime-architecture/phases.py)

On an Apple M1 Pro (10 cores, arm64), macOS 27.2.1, 32 GiB, runs used one measured process at a time. Load averages started at 6.40/6.35/7.21, CPU was 78.5% idle and roughly 2 GiB was unused. The machine ran on battery from 51% to 47%. The OS reported no thermal warning. Die temperature, throttling frequency and hardware-cache contents were unmeasured. The system had an active compressor and swap. Each session launched a fresh process, used the same loopback export and restored the same save three times in that process. This separates process startup and first-restore effects from repeat restores. OS file caches were left in their normal state. [Host before](benchmarks/observer-runtime-architecture/host-before.txt) · [Host after](benchmarks/observer-runtime-architecture/host-after.txt) · [Frozen schedule](benchmarks/observer-runtime-architecture/protocol.txt)

### Noise in complete browser turns

Five previous experiments share the control Python bundle and march WASM hashes. Across seven control series their July medians ranged from 1,599.80 to 1,854.45 ms. Measurements from different days cannot establish a candidate improvement. In the prospective A/A, both labels loaded the *same export*. Four paired fresh sessions per label, three restores per session, produced the following results. All scheduled completed samples are included.

| Identical-build label | Median ms | Mean ms | P95 / max ms |
|---|---:|---:|---:|
| Left | 1,826.10 | 1,849.36 | 2,117.50 |
| Right | 1,815.75 | 1,829.69 | 2,045.60 |

The apparent 0.57% reduction split the paired medians 2–2. Paired left-minus-right differences were −115.6, +53.7, +222.9 and −33.0 ms. The right label failed the registered screen. The A/A quantifies noise on this host and illustrates why a single favorable median, isolated kernel result or a historical best does not qualify a change. [A/A receipts and gate](benchmarks/observer-runtime-architecture/aa.json)

## Complete turn and engine measurements

Medians below are milliseconds. The A/B *encoded* clock ends when Python returns the complete UTF-8 response in the worker. The C/D clock ends at the same response boundary in native CPython. The *rendered* clock includes the browser command, response, full view reconstruction and game render. The architecture matrix includes worker boundary timestamps. The separate A/A and static side of the local test use the ordinary full-turn harness. July has two independent blocks (A/B/C/D, then reverse) and six samples per configuration. Other checkpoints have one block and three samples each. These are architecture diagnostics.

| Turn | A encoded | B encoded | C encoded | D encoded | A rendered | B rendered | Response bytes |
|---|---:|---:|---:|---:|---:|---:|---:|
| 1 | 1,090.70 | 1,961.10 | 985.74 | 651.68 | 1,179.50 | 2,039.30 | 2,429,038 |
| 181 | 1,028.70 | 1,064.20 | 564.92 | 741.57 | 1,118.10 | 1,155.00 | 3,853,037 |
| 721 | 1,496.70 | 1,584.90 | 844.22 | 900.29 | 1,590.90 | 1,679.50 | 5,365,306 |
| 736 | 1,730.10 | 1,759.15 | 1,028.73 | 1,106.98 | 1,826.25 | 1,854.40 | 5,323,138 |

The closest Python-to-Python comparison is B versus C. Native returned the July reply **730.42 ms sooner**, a 41.5% reduction. July D was 78.25 ms slower than C at the same boundary. At turn 1, Rust assistance was beneficial in both environments. These four checkpoints provide no basis for enabling or disabling kernels globally. Native C/D measure through encoding only. No UI was assigned a zero cost. [Raw matrix and restore positions](benchmarks/observer-runtime-architecture/analysis.json)

### Where the July time goes

Independent instrumented sessions, three restores per configuration. Values are median milliseconds. The first row excludes rollback snapshot, validation and view. Transaction includes snapshot, simulation and validation. Session adds complete view construction and decoration. Wire adds packing, encoding and request handling. These nested rows must be read separately. Category medians need not sum to the median of the total. Each raw sample reconciles its exclusive components to the dispatch clock.

| Boundary | A | B | C | D |
|---|---:|---:|---:|---:|
| Authoritative simulation only | 1,393.5 | 1,530.4 | 778.9 | 900.6 |
| Strategic AI, inclusive | 1,259.8 | 1,314.4 | 698.1 | 798.9 |
| Transport scheduler, exclusive of nested measured phases | 551.9 | 624.9 | 315.2 | 339.2 |
| Faction economic planning, exclusive, across all callers | 239.7 | 252.3 | 127.9 | 135.9 |
| Other strategic AI, exclusive | 492.2 | 459.1 | 248.3 | 310.3 |
| Simulation outside strategic AI, including settlement | 133.7 | 216.0 | 90.1 | 101.7 |
| Rollback snapshot serialization and restoration | 27.3 | 29.8 | 13.4 | 13.0 |
| State validation | 115.4 | 114.0 | 58.9 | 59.2 |
| Complete authoritative transaction | 1,542.3 | 1,679.5 | 852.8 | 973.4 |
| Complete game view and session decoration | 106.6 | 99.8 | 52.7 | 55.7 |
| Engine session command, including view | 1,648.9 | 1,779.3 | 915.6 | 1,027.5 |
| Pack view / encode response | 4.3 / 62.5 | 3.8 / 59.9 | 1.9 / 40.7 | 1.7 / 41.6 |
| Other Python bridge/dispatch work | 11.0 | 10.2 | 7.2 | 7.3 |
| Through complete UTF-8 response | 1,730.9 | 1,854.7 | 965.3 | 1,078.5 |
| Worker conversion / fetch residual including delivery and scheduling | 0.6 / 1.1 | 0.7 / 1.0 | — | — |
| Main-thread JSON parse / reconstruct view | 19.4 / 26.5 | 19.4 / 32.9 | — | — |
| Render | 38.5 | 34.6 | — | — |
| Complete browser command, instrumented | 1,830.0 | 1,950.8 | — | — |

The largest matched difference is in strategic execution: B spent 616.3 ms longer there than C. It includes Python control flow, data structures, interpreter and library execution, allocator behavior and memory traffic. Both are GIL builds, but the measured wasm32 CPython disables pymalloc and native arm64 enables it. The timing cannot assign those 616 ms exclusively to any one cause. The full browser path after A's encoded response was roughly 100 ms. Even eliminating it entirely would leave July well above the goal. The view-suppressed campaign profiler was excluded from these totals. [A phase trace](benchmarks/observer-runtime-architecture/phases-736-1-A.json) · [C phase trace](benchmarks/observer-runtime-architecture/phases-736-1-C.json)

### Equal-request Rust/WASM comparison

The actual July browser sequence contained 56 city forecast calls, two restore-leg calls, eight supply-forest calls and seven tactical calls. Replay initialized a fresh module with the same six prerequisite requests, then sent exactly the 73 measured request bodies in order. Every response matched the captured bytes in all three WASM instances and all three native Rust processes.

| Median per complete July stream | WASM | Native Rust |
|---|---:|---:|
| Core call only | 13.00 ms | 11.82 ms |
| Raw ABI including input/output conversion, allocation, copies and frees | 14.50 ms | 12.56 ms |

This replay starts with prepared JSON and ends with the decoded response text. Constructing requests from Python objects and interpreting returned objects occur outside this figure. In the real turn the A callback itself took 22.2 ms; D's larger set of native calls took 116.6 ms. The measured equal-stream difference was **1.94 ms**. The existing calls cannot explain the hundreds of milliseconds available in the surrounding strategic phase. [Matched request/reply hashes and WASM trials](benchmarks/observer-runtime-architecture/matched-wasm.json) · [Native replay implementation](benchmarks/observer-runtime-architecture/same_requests.py)

## Selected functional experiment: existing local game

Before timing the local UI, the encoded comparison gave an optimistic budget of about 701 ms between A and C, assuming the same remaining costs. The actual local path has its own response format, compression, transfer, decoding and allocation costs. The hypothesis was that a material advantage would survive them. A fresh loopback process ran the existing game/serve.py with the native Python reference, existing frontend and original command. Four browser sessions ran static/local/local/static, three restores each, with one separate diagnostic session. [Decision and fixed schedule](benchmarks/observer-runtime-architecture/local-design.txt) · [Local browser harness](benchmarks/observer-runtime-architecture/local-reference.mjs)

| July through render | Static | Local CPython |
|---|---:|---:|
| Median, six restores | 1,841.35 ms | 1,387.00 ms |
| Mean | 1,865.52 ms | 1,491.40 ms |
| First restore median | 1,992.10 ms | 1,741.85 ms |
| Second / third restore medians | 1,807.25 / 1,797.20 ms | 1,387.00 / 1,345.35 ms |
| Two independent session medians | 1,801.70 / 1,881.00 ms | 1,372.00 / 1,402.00 ms |

The local public command returns 18,446,475 decoded bytes, 3,147,167 bytes with HTTP compression, compared with 5,323,138 worker response bytes in A. Its separate diagnostic recorded 1,196.9 ms to fetch resolution, 118.7 ms for Response.json() including remaining body consumption, and 35.4 ms rendering. Local response compression, transport and JSON materialization all belong to the measured user path. Local achieved a sub-1,400-ms pooled median on this machine; one of its two session medians exceeded 1,400 ms. It missed 1,200, 1,000 and 950 ms. The local launcher already exists, and this experiment made no production deployment changes. [Local diagnostic](benchmarks/observer-runtime-architecture/local-details.json)

### Startup, cache and memory

A and B measured 2,849 and 2,843 ms respectively from navigation to engine readiness. C and D measured 242 and 245 ms for runtime construction, excluding interpreter startup. The local launcher separately took 2,583–2,643 ms to listen and a further 719–787 ms from page navigation to UI readiness. July A's three restore-position medians were 2,085, 1,748 and 1,798 ms through render. C's were 1,060, 948 and 1,042 ms through encoding. Position matching matters even after the engine reports ready.

A's ordinary first July timing session reached 204,537,856 bytes of WASM linear memory. After the separate injected-failure-and-retry workload, A/B linear capacities were 254.6/264.0 MB; aggregate Chromium process RSS was 2.06/2.07 GB, potentially double-counting shared pages. At that same diagnostic endpoint C/D had 486/515 MB native-process peak RSS, excluding Chromium and the out-of-process verification helper. These measures cannot be subtracted to predict desktop working set. We did not measure installation bandwidth, total desktop peak RSS, memory leaks or cold OS startup in this experiment. [A integrity and memory](benchmarks/observer-runtime-architecture/integrity-A.json) · [D integrity and memory](benchmarks/observer-runtime-architecture/integrity-D.json)

## Architectural options

| Option | Measured opportunity and decision | Integration and correctness | Startup, memory and deployment |
|---|---|---|---|
| Existing Python in Pyodide | Strategic AI still occupies 1,260 ms. Economics, scheduling and other AI are each material. Prior narrow experiments failed to deliver repeatable savings across the whole turn. Keep the accepted implementation as the reference. | Low cost to maintain. Further cache reuse requires invalidating live personnel, routes, competing orders and prior commitments. No new broad block with a demonstrated 100 ms end-to-end gain was identified. | Known 2.85 s ready time and measured worker footprint. Ordinary static export. |
| Different CPython/WASM build | The matched B/C gap warrants investigation. How much of it a different WASM interpreter can recover is unknown. Defer choosing compiler flags until a pinned, working second runtime can be produced. | Medium to high. Requires a reproducible matching CPython/Pyodide/Emscripten ABI, extension compatibility, exception/allocator behavior and real workload profiling. The native comparison does not identify a particular flag. | Current interpreter WASM is 9,598,218 bytes. Changes in artifact size, initialization, allocator pressure and linear memory require measurements. Can remain self-contained if the full pinned distribution is bundled. |
| Coarse strategic phase in Rust/WASM | The cross-runtime difference across the full strategy phase is hundreds of ms. The optimistic time budget below sets the scale. There is no measured return for a new kernel yet. | High. A viable boundary would consume a compact representation once per faction, return ordered proposals, and reflect actual paid mutations before the next dependent decision. Transfer, setup, ownership and revalidation could erase the gain. | Additional code, scratch memory and startup cost unknown. A static module is deployable with the current site if the ABI remains versioned and deterministic. |
| Existing local native engine | Selected and exercised. Through rendering, 454.35 ms saved; local median 1,387 ms. Useful reference even for future browser work. | Low for measurement with the shipped launcher. Distribution as a desktop product would also need installation, lifecycle and update support. The ordinary command, save and accounting remain authoritative in Python. | Existing Python process plus browser. Local startup and process RSS are measured above; total resident footprint and a packaged-app cold start remain unknown. Local loopback is an optional execution environment. |
| Hybrid Python owner with a larger native computation boundary | Equal existing requests differed by only 1.94 ms at the raw ABI. A hybrid would have to remove surrounding Python object construction and decisions to recover substantial time. | High. Retain a single authoritative transaction; native reads an immutable snapshot plus sequenced invalidations. Return proposals with their input revision. Reject stale proposals and refresh dependencies only after real orders. A second mutable economy would make rollback unsafe. | Both object representations could coexist. Charge scratch buffers, serialization, module load and teardown to the full command; measure rather than assume an RSS or startup saving. Static WASM remains possible. |

The pinned Pyodide build defines an optimization level and the CPython cross-build has explicit target flags. The running browser reports `-O2`, `--enable-optimizations` and `--without-pymalloc`. That evidence does not establish a representative game-trained PGO profile or a benefit from LTO. Rebuilding, verifying toolchain support for profile generation/use and timing the complete turn would be necessary before selecting either. [Pinned Pyodide environment](https://raw.githubusercontent.com/pyodide/pyodide/314.0.7/Makefile.envs) · [Pinned CPython recipe](https://raw.githubusercontent.com/pyodide/pyodide/314.0.7/cpython/Makefile) · [Runtime configuration](benchmarks/observer-runtime-architecture/integrity-A.json)

The historical stop decisions informed the choice of experiment. The source-equivalent Python layout saved 2.40% on the screen median while increasing the mean and winning only two pairs. The connected-trip kernel cleared its screen, then saved 1.03% in independent confirmation against a 1.25% requirement. The Cython pilot increased the screen median by 142.4 ms. Repeating those mechanisms would leave the larger Python decision and response paths essentially untouched. [Python layout](observer-python-trip.md) · [Connected-trip confirmation](observer-connected-trip.md) · [Cython pilot](observer-cython-pilot.md)

Earlier work also tested smaller response payloads, incremental planning and physical-evaluation batches. Those reports distinguish fewer calculations from a repeatable reduction in the complete turn. Their accepted code stays in both sides of this comparison. [Equipment response](observer-equipment-delta.md) · [Strategic AI](observer-strategic-ai-runtime.md) · [Incremental planning](observer-incremental-faction-planning.md) · [Physical evaluation](observer-physical-evaluation.md) · [Previous full-turn baseline](observer-subsecond-runtime.md)

### What a sub-second static turn would require

Relative to the A matrix median of 1,826.25 ms, reaching 1,400, 1,200, 1,000 and 950 ms requires saving more than **426.25, 626.25, 826.25 and 876.25 ms** respectively. Exclusive matched-sample accounting leaves roughly 570.2 ms outside strategic AI in the instrumented static run. If that work stayed fixed, the entire strategic phase **including any new boundary** would have budgets of 829.8, 629.8, 429.8 and 379.8 ms respectively. Thus one second would require roughly a threefold improvement over A's current 1,259.8 ms AI time. This is conditional arithmetic, not a measured speedup.

Substituting the matched native C AI timings into each A sample, without charging any new conversion or communication, yields a median of **1,242.6 ms**. Even that optimistic substitution misses one second. The real local experiment is the stronger result because it charges the actual public response and render. For a native phase, every shared snapshot, handoff, allocation, revalidation, update and reconstructed result would consume part of the budget. [Per-sample inputs and calculation](benchmarks/observer-runtime-architecture/analyze.py)

### Staged recommendation

1. Use this four-checkpoint, version-pinned native reference when assessing changes to strategy or to the interpreter. Target first-session latency as well as warmed repeats, and record the entire encoded and rendered clocks. The local path is immediately usable for investigation.
2. For a future static prototype, first price the **entire** faction phase: snapshot creation, 70 ranked pages, all paid orders, competing resource invalidations, result application and release of temporary storage. Keep the Python transaction as the sole owner. Measure this boundary against the available budget on all four checkpoints before committing to a port. Approximately 100 ms of plausible complete-turn benefit is a prioritization threshold only. A candidate that requires an independently mutable campaign copy should stop at this stage.
3. If that budget is credible, run one bounded native shadow phase and compare every ordered proposal and payment against Python, including rejected alternatives, rollback and worker recovery. Only a source-equivalent candidate advances to the existing independent browser performance gates. Compare peak memory and startup as well as the full turn. A reproducible alternative interpreter build would be a separate experiment, so implementation and interpreter effects stay distinguishable.

## Correctness and retention decision

All four configurations matched on each tested checkpoint at every corresponding restore position: save checksum, RNG, encoded byte count and complete reconstructed view digest. July's semantic fixture also matched all 1,910 logical offers, 70 ranked pages and 107 chronological order/action entries, including ordered alternatives and rejections. The final RNG state was 344408182 after 59,116 draws; the save checksum was `8e34b6a671fbb52490955bbbfd29324d374b27a3d89d903307ec4c01b95d5846`. The first restored view hash was `568dbed7880464ab93b179629137f4008bf84c1704bef175668977ebe6410980`. View revisions legitimately change after later restores, so comparisons use the same restore position. The local UI passed the same save, RNG and full-view comparisons. [July receipt A](benchmarks/observer-runtime-architecture/receipts-736-1-A.json) · [July receipt D](benchmarks/observer-runtime-architecture/receipts-736-1-D.json)

A separate probe interrupted an authoritative command immediately after its first successful transport commit. All four configurations returned failure with the prior save and revision intact. One normal retry advanced exactly one revision and reproduced the ordinary July save and RNG. The focused browser-runtime and view-transport tests passed (32 per native backend), the pinned Rust artifact check passed and standalone Rust/WASM parity passed 24,689 Python reference vectors. [Rollback probe](benchmarks/observer-runtime-architecture/integrity.py)

**Static retention result: no functional candidate advanced. Retained browser gain: zero.** The one selected experiment established a material local-engine reference. Its change of execution environment makes it ineligible for the static-site gate. No auxiliary callback, route kernel, game rule, UI or save format was changed. The connected-trip experiment family stays closed.

The identical-build A/A used the frozen four-pair screen. A production candidate would still need 12 restores per build, median at least 1.25% lower, lower mean, three of four paired wins and P95 within 5%; then a separate 24-restore confirmation, six of eight paired wins, the same median/mean/P95 limits and max within 10%. No static candidate was screened or confirmed. The 20-turn/2,100-entry/669-page comparison across four five-turn windows, 720-turn campaign, 180-turn winter, 27 reloads, 100-turn memory soak and candidate-specific desktop-worker recovery/touch acceptance were consequently not rerun as architecture-retention tests. The four single-turn checkpoints, targeted retry and full CI have distinct coverage. [Frozen browser gate](benchmarks/observer-incremental-faction-planning/protocol.txt) · [Architecture evidence](benchmarks/observer-runtime-architecture/)

## Verified commits

The technical commit containing the diagnostics and raw measurements was `65c78911d7327458ce0e3d040731beb8cdfe021b`. A forced full branch workflow on this exact SHA completed successfully (34 successful jobs, 3 skipped by workflow conditions). The local rebuild reproduced the measured Python bundle, march WASM, Pyodide distribution and browser scripts byte for byte. The engine manifest differed only in its build commit. [Technical commit](https://github.com/kai987/Three-Kingdoms2-King-mainland/commit/65c78911d7327458ce0e3d040731beb8cdfe021b) · [Full CI](https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/48723285838)

The immutable verification-evidence commit is `34c670fb7f0c479b3482dfc3407f879a304ade81`. It includes the full job list, rebuild identities and evidence-file checksums. The report-only follow-up identifies both commits. Delivery is confined to the development branch. [Evidence commit](https://github.com/kai987/Three-Kingdoms2-King-mainland/commit/34c670fb7f0c479b3482dfc3407f879a304ade81) · [Jobs](benchmarks/observer-runtime-architecture/ci.json) · [Rebuild](benchmarks/observer-runtime-architecture/technical-build.json) · [SHA-256](benchmarks/observer-runtime-architecture/SHA256SUMS)
