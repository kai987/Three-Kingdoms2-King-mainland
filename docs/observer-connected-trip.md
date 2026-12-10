# Connected seasonal trips in the July observer turn

**Functional candidate rejected by the performance gate.** Initial screen: 1,668.35 → 1,591.90 ms (+4.58% median saving), 3/4 paired wins. Independent confirmation: 1,599.80 → 1,583.35 ms (+1.03% median saving), 6/8 paired wins. The accepted control median in the final comparative series was 199.80 ms above 1,400 ms and 599.80 ms above one second.

## Actual browser turns

Times in each cell are control / functional candidate, in milliseconds. Each fresh Chromium session restored July turn 736 three times. The public command covered simulation, validation, the unchanged worker reply, full view hydration and rendering. Neither diagnostics nor campaign jobs ran during these acceptance series.

| Series | Median | Mean | P95 | Maximum | Paired wins | Decision |
|---|---:|---:|---:|---:|---:|---|
| Screen (12/build) | 1,668.35 / 1,591.90 | 1,673.42 / 1,604.51 | 1,855.00 / 1,762.00 | 1,855.00 / 1,762.00 | 3/4 | Passed |
| Independent confirmation (24/build) | 1,599.80 / 1,583.35 | 1,605.37 / 1,588.01 | 1,767.70 / 1,720.70 | 1,866.80 / 1,724.10 | 6/8 | Failed |


Restore-position medians for screen were 1,797.45, 1,537.05, 1,674.45 ms on control and 1,730.10, 1,470.20, 1,569.80 ms on the candidate. All positions and outliers remain in the decision. Paired median differences favoring the candidate were 146.30, 256.20, 14.90, -54.30 ms.

Restore-position medians for confirmation were 1,700.25, 1,484.80, 1,588.00 ms on control and 1,693.05, 1,486.10, 1,583.35 ms on the candidate. All positions and outliers remain in the decision. Paired median differences favoring the candidate were 36.10, 36.00, 8.20, -103.70, 18.90, -93.30, 60.50, 29.70 ms.

Independent confirmation missed the median criterion by 3.55 ms, while mean, paired wins, P95 and maximum passed. The screen requires a median gain of at least 1.25%, a lower mean, three of four paired wins and P95 within 5% of control. Independent confirmation requires six of eight paired wins, the same median, mean and P95 rules, and maximum within 10%. [Frozen rules](benchmarks/observer-incremental-faction-planning/protocol.txt) · [Raw sessions](benchmarks/observer-connected-trip/)

## What a live trip actually computes

The accepted cache key already includes the two directed route signatures, live ration strength, denominator and strictness. Key construction and its 763 hits stayed in Python. The other 679 of 1,442 requests had seasonal full-route work. Of those, 314 requested the ordinary pair and 365 also requested the conservative pair. This produced 679 expected outward, 679 expected return, 365 conservative outward and 365 conservative return lookups. Each return used its own outward departure. All 679 reached protected-ration construction; zero were rejected as blocked or bounded in this July command.

There were 2,088 existing quote-object hits at the canonical-route index. At the finer date/strictness key, 1,108 found completed facts and 980 required fact construction across 385 trip misses. On the fresh restore, all 980 reached the numerical projection; 463 base geometries were reused and 517 were freshly calculated. On both subsequent restores, all 980 shared route projections and all 980 base calculations hit their LRUs. Rebuilding a full forecast fact record from a cached projection still incurred work. [Inner counts and live groups](benchmarks/observer-connected-trip/detail.json)

| Live consumer | Outer trip misses | Outer trip hits | Inputs available before consuming the result |
|---|---:|---:|---|
| Ordinary city shortlist | 244 | 28 | 51 nonempty miss groups, sizes 1–10 |
| Granary protected requote | 36 | 273 | 32 groups: 28 singletons, four pairs |
| Regional safety callback | 399 | 347 | One route after source/escort eligibility |
| Regional final check | 0 | 115 | Reuses the selected route's prior result |

The measured component used one synchronous call for each actual miss, with zero speculative trips and no batching across an order. Grouping the exposed ordinary and granary lists could reduce 679 calls to 482 under this trace. Even eliminating every reference crossing would recover only the small calibration cost below. The budget excludes route search, existing native calls, cache hits in `Pass.trip`, reused offer pages, live eligibility, minimum cargo, selection, ranking and order execution.

## Feasibility and go decision

The resident extension borrowed existing Python objects in Pyodide. Inputs were the live game/state, two complete directed quotes (including path, water and embark days, river reaches, directed parts and rest regions), strength, denominator and strictness. A catalog-scoped index of at most 1,024 immutable geometries used the same directed leg identity as `winter_travel`. A single dated snapshot was created and released each July turn. It followed the accepted weather cache's identity, including date, options, snow depth/severity/cold and reach ice index/state. Each individual quote still checked its current closure. All 678 needed layouts were registered on first use; subsequent restores reused the immutable layouts. Numeric inputs remained Python integers. The phase paid for current marks and cache keys. No whole-campaign serialization or separate Wasm heap was needed.

The boundary-only probe replayed per-stage oracle projections and fact values, preserving all 17 public fields, the returned six-element tuple, independent writable forecast dictionaries, absent conservative facts, and shared-cache inserts. It reconstructed the same save and complete browser view as the reference in every matched diagnostic. Oracle fixture preparation and validation are diagnostic costs. The figures charge live preparation, lookup, reference transfer, result construction and scope release. They optimistically omit the replacement's arithmetic and warming of deeper rate tables. A separately calibrated borrow/return of full-sized objects took 0.25, 0.10, 0.12 ms across 679 calls. Full-shaped output assembly and release took 2.38, 1.45, 1.70 ms across the three restore positions. These are descriptive calibrations inside the lifecycle; they are not additional savings.

| Restore position | Accepted miss body | Synthetic lifecycle incl. cleanup | Median paired free-compute allowance |
|---|---:|---:|---:|
| 1 | 98.35 ms | 38.60 ms | 58.20 ms |
| 2 | 36.65 ms | 15.80 ms | 20.40 ms |
| 3 | 37.65 ms | 14.55 ms | 24.05 ms |

Each column is computed from four matched sessions per position. Twelve uninstrumented control turns gave a 1,773.70 ms median, for a 22.17 ms gate. The pooled median paired allowance was 24.05 ms. Applying each favorable allowance to its separately measured control gave an illustrative 34.40 ms median difference. The cold allowance and uncertainty around the much smaller warm margins justified a single functional trial. Neither statistic predicts a speedup. [Prospective design](benchmarks/observer-connected-trip/design.txt) · [Paired feasibility data](benchmarks/observer-connected-trip/budget.json)

## Functional component and verification

The extension calls the existing shared forecast/route/base LRUs, runs the actual full-day and fractional-day projection on a cold route, computes the public fact dictionary, dates each return, and rounds each directional meal before applying the shared safety percentage. The projection loop and final fact expressions are derived from the accepted Python source during the wheel build. Arithmetic uses Python integers, including at sizes beyond 64 bits, without clipping or floating-point conversion. A scoped projection override resets on exceptions. Nonseasonal, unscoped and unsupported inputs retain the Python path. The July coverage run observed 679 native trip misses, 980 native projections on the fresh restore, 763 unchanged outer hits and zero fallbacks among the misses. The worker verified the bundle, module binary hash, extension loader and qualified origin before campaign initialization.

The earlier JSON/WASM probe isolated numerical projection and used traced batches. This trial kept the dependent chain in one interpreter. Regional pricing and prepared cargo evaluated different decisions and costs. The Cython pilot compiled three complete modules with existing calls intact. The connected kernel changed only the physical miss path and its representation. No cause is assigned to the earlier pilot's slowdown.

Both builds agreed on all 70 candidate pages and 1,910 logical offers, ordered alternatives and rejection reasons, 107 chronological actions/orders, RNG and draw count, and the complete browser view. July ended at save checksum `8e34b6a671fbb52490955bbbfd29324d374b27a3d89d903307ec4c01b95d5846`. The compiled interpreter also passed all ten dispatch/accounting/rollback checks. The 38 paired physical cases covered both directions, expected and conservative return dates, changed troops, summer/winter, snow, ice closure and reopening, land, sea, river, embarkation, horizon exhaustion and interrupted projection. They checked private writable facts, memo identity and exact protected rations of 4933896335751422062323225962 on the large-integer case. [Candidate coverage](benchmarks/observer-connected-trip/coverage-candidate.json) · [Physical edges](benchmarks/observer-connected-trip/precise-edges-candidate.json) · [July receipts](benchmarks/observer-connected-trip/short-candidate.json)

## Startup and memory

The verified Python bundle grew from 1,036,247 to 1,077,856 bytes (+41,609), within the existing 4 MiB limit. Three independent cold Chromium processes per build measured loopback startup. Navigation-to-ready medians were 2,519.9 / 2,510.7 ms. Bundle download medians were 5.1 / 6.3 ms. The candidate verification/import interval was 469.0 ms, including Python dependencies used during initialization. After the same restored turn, Wasm linear-memory capacity was 204,537,856 / 204,668,928 bytes and Python GC-tracked counts were 424,397 / 418,081. These observations do not measure production-network delay or isolate private process RSS.

## Validation scope

The four counterbalanced five-turn windows matched all 2,100 action/order entries, 669 pages, ranked alternatives, rejection reasons, RNG, saves and reconstructed browser views. Median latencies and tolerance outcomes were:

| First turn | Control | Candidate | Delta | Allowed regression | Within tolerance |
|---|---:|---:|---:|---:|---|
| 1 | 736.20 ms | 715.45 ms | -20.75 ms | 25.00 ms | Yes |
| 181 | 1039.30 ms | 1034.00 ms | -5.30 ms | 31.18 ms | Yes |
| 721 | 1604.90 ms | 1574.55 ms | -30.35 ms | 48.15 ms | Yes |
| 736 | 1590.35 ms | 1465.15 ms | -125.20 ms | 47.71 ms | Yes |

[Window observations](benchmarks/observer-connected-trip/windows-summary.json)

The failed gate ended retention testing. The 720- and 180-turn campaigns, 27 reloads, 100-turn memory soak and extended desktop/touch worker-recovery runs were not performed for this candidate. The development tip uses the accepted game and source trees.

Control commit `bce6f9f74521aa11b4f5d1ea5c15621eb2f49993`; accepted source before the experiment `826005ac29bd8c4a15cfb49075fb1fda8cff6ad6`; functional experiment [`a0f61424`](https://github.com/kai987/Three-Kingdoms2-King-mainland/commit/a0f61424781a282bacded6b5f4318c3e4ded133b). The measured export's recorded control SHA plus the frozen functional patch identifies the exact experimental source. [Reproduction](benchmarks/observer-connected-trip/REPRODUCE.md) · [Build and asset hashes](benchmarks/observer-connected-trip/freeze.json) · [Independent checks](benchmarks/observer-connected-trip/verify.py)

## Final development-branch verification

Full CI on [technical commit `4cc5b729`](https://github.com/kai987/Three-Kingdoms2-King-mainland/commit/4cc5b729973110800c1de8f73788c4437ca21b21) succeeded (34 successful jobs, 3 conditional skips). It tested the restored accepted runtime. The compiled candidate and its comparative measurements were verified locally. The exact technical export matched the control Python ZIP, Pyodide WASM, marching WASM, worker and browser transport assets byte for byte. This report and its final CI and paired-window receipts form an evidence-only follow-up. [Workflow run](https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/48628599357) · [Job receipts](benchmarks/observer-connected-trip/ci.json) · [Rebuild hashes](benchmarks/observer-connected-trip/technical-build.json) · [Checksums](benchmarks/observer-connected-trip/SHA256SUMS)
