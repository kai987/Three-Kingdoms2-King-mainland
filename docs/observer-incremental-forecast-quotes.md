# Stage 2.1 — Incremental forecasting and fresh transport quotes

**Decision: keep the accepted browser engine. Stop this forecast-to-native migration at feasibility.** The Python prototype saved **8.15 ms (0.54%)** on the complete July turn and won two of four paired sessions. The target for this control was **75.51 ms (5%)**. A separate Rust/WASM experiment successfully consumed primitive city, officer, convoy and reservation changes. Producing and applying those changes cost more than calculating the same outputs directly in Python. Neither result justifies integrating a new planner. [Decision](benchmarks/observer-incremental-forecast-quotes/decision.json) · [Architecture comparison](benchmarks/observer-incremental-forecast-quotes/architecture-comparison.json)

## Accepted baseline

The fetched development head was `086fc5d38fb5befb595395f865a75fc368494220`, including Stage 1 evidence at `5ef7db9e719c0997ea1e0bd604f0149f026f2daf`. The control used the exact restored technical export of `0b48a1cb5d9507336f7f483054271a6f15b97df9`. Its game, source and Rust trees matched the accepted runtime `826005ac29bd8c4a15cfb49075fb1fda8cff6ad6`. The test used an Apple M1 Pro, macOS 27.2.1, Chromium 156.0.8078.4, Pyodide 314.0.7, CPython 3.14.2 and Rust 1.93.0. We verified the original WASM, Python, worker, catalog and save identities before running B. [Environment and hashes](benchmarks/observer-incremental-forecast-quotes/environment.json)

The first three public restores of 227-02, seed 850501, took 1,664.60, 1,451.20 and 1,491.70 ms from the turn-736 observer command through turn-737 rendering. The later paired control median was **1,510.25 ms**. The historical Stage 1 value of 1,571.50 ms is useful context for host variation; the acceptance calculation uses the paired control. All 24 scheduled screen turns completed. Two untimed diagnostic preflights needed corrections: a city-ID lookup in the capacity witness and the order of memory-buffer access in a Node fixture. Both corrected checks passed. [Collection notes](benchmarks/observer-incremental-forecast-quotes/collection-notes.json)

The stock run reproduced 12 actual recovery phases, 60 guarded returns, 221 decision boundaries, 70 ranked pages, 1,910 logical offers, 1,470 reused offers, 440 fresh offers, 22 recovery orders and 107 chronological actions/orders. Final RNG state was `344408182` after `59116` draws. The save checksum was `8e34b6a671fbb52490955bbbfd29324d374b27a3d89d903307ec4c01b95d5846`. The complete session-view digest reproduced the requested `12b8556eca4c0c11d72a3fa8dfb7d31f5545fe18248dfdede4957a11439fe6ed`. Separately, the browser's canonical digest of the reconstructed public view matched A/B at all three restore positions. That harness includes the changing session revision; its first digest starts with `568dbed7`. [Baseline receipts](benchmarks/observer-incremental-forecast-quotes/baseline.json) · [Public-view and order comparisons](benchmarks/observer-incremental-forecast-quotes/correctness-receipts.json)

## Economic forecasts

Of 1,780 city requests in 34 recovery generations, **only 62 reached fresh numerical calculation**. The other 1,718 followed existing reuse paths. In 441 cases there was no preceding plan for that city in that recovery phase. Among the remaining 1,339 comparisons, 22 cities had a changed direct input and another 13 changed through indirect dependencies alone. The other 1,304 had equal full forecast results and already reused their validated economic row. These counts are city/generation observations, so a city can appear more than once. [All 34 generations, city keys and causes](benchmarks/observer-incremental-forecast-quotes/forecast-refresh-profile.json)

| Accepted path | City requests | Work that still runs |
|---|---:|---|
| Complete economic row hit | 1,304 | Match the current validated base-budget object and flow inputs; copy detached budget and forecast wrappers |
| Numeric forecast cache hit | 414 | Verify exact schedule, stocks, obligations and receipts; copy mutable outputs |
| Fresh numerical forecast | 62 | Build the changed numeric inputs, batch the quote, reconstruct steps and update the cache |

The monthly schedule was requested 476 times: 450 hits and 26 misses. The forecast memo between the complete-row and numeric layers recorded zero additional hits in this input. Military budgeting took 32.5 ms within the 73.3 ms median economic-plan workload. A separate diagnostic measured 3.7 ms checking successful complete-row signatures, 7.1 ms copying successful complete rows, 3.2 ms copying numeric hits, 3.2 ms in fresh forecast RPCs, and 1.0 ms reconstructing those kernel outputs and updating their cache. The 7.4 ms spent assembling refreshed budgets also includes capacity calculations. Component clocks come from the same named probe; timings from separate probes are kept separate.

The cold scalar reference freshly computed full budgets, commitments and forecasts, including future monthly income and weather. Its three July totals were 246.3, 236.9 and 249.7 ms. Comparing those cold totals with the accepted engine would count existing savings a second time. B was compared directly to A, and its results were independently checked against that scalar implementation.

The dependency that matters differs by output. A change to city gold affects affordable purchases while the nine-tranche meal schedule can remain valid. A granary hold at another source can change conditional coverage at the destination. Adding a new shipment can alter roster availability, command books, headroom, one or more dated receipts, and an unrelated reverse-lane blocker when old history is evicted. Complete economic reuse therefore requires more than a source/destination dirty bit. [Machine-readable dependency inventory](benchmarks/observer-incremental-forecast-quotes/forecast-dependencies.json) · [Invalidation matrix](benchmarks/observer-incremental-forecast-quotes/invalidation-matrix.md)

## Fresh and reused quotes

| Channel | Fresh | Reused appearances | Median exclusive named provider work per July turn | Identical complete bid in a later phase |
|---|---:|---:|---:|---:|
| Ordinary transport | 90 | 335 | 88.2 ms | 25 |
| Strategic granary | 251 | 772 | 90.0 ms | 66 |
| Regional procurement | 89 | 335 | 82.6 ms | 27 |
| Local procurement | 10 | 28 | 2.2 ms | 0 |

Named provider work is summed **within each replay** before taking its median. It includes unsuccessful source searches and batched work. Shared route eligibility, trip pricing, physical capacity, and the mixed-channel lane loop have separate exclusive clocks. Dividing 90 ms by 251 would misprice both rejected donors and multi-channel work. Public command timing used the untouched browser harness. [Provider costs and counters](benchmarks/observer-incremental-forecast-quotes/quote-channel-profile.json)

* **First visit and revalidation.** Of 440 fresh offers, 419 came from a lane with no prior entry in the current phase. The other 21 followed endpoint/forecast invalidations. Fifteen repeated the same bid identity within the phase; all 15 changed. The six other outputs were newly observed bid identities on revisited lanes. Within the complete turn, 296 offers were first observations of their bid identity, 129 reappeared across phases and 15 within a phase. Of the 129 across phases, 118 were identical after full recalculation and 11 differed. Hindsight equality cannot determine which quote is safe before recalculation.
* **Route versus executable quote.** We followed the actual outward and return objects for all 430 shipped offers; the ten local offers have no trip. All traversed cities in these positive quotes allowed transit at quote time. Of the 430, 309 used an existing priced-trip entry and 121 recorded a miss at the constructor. Across the wider provider workload, including bids that did not survive, there were 763 trip hits and 679 misses. Among the 144 repeated bid identities, neither directed geometry digest changed, yet 16 changed load or net delivery, nine changed trip facts and three changed rations. Prior geometry is evidence for reusing geometry, not for reusing an executable order.
* **Shared and negative work.** Ordinary, granary and regional providers called the shared route-eligibility service 514, 630 and 1,180 times respectively. The accepted implementation already memoizes checked route choices by actual mode entries and policy. The city-offer loop found **17,160 cached empty lanes**, 614 cached positive lanes and 4,621 missing lane entries across the pages. Lane iteration took 61.4 ms exclusive at the median and lane refresh took 8.8 ms. A negative hit may still have ordered rejection counts to apply. This experiment did not establish how many of those milliseconds can safely be removed.
* **Per-bid evidence.** The detailed ledger distinguishes changed and unchanged source/destination stocks, roster, escort availability, budget, bookings, command-book gates, market, policy, dates, cargo and rations where a prior matching bid exists. Each positive bid was eligible when constructed. Eligibility at a later payment still requires live checks. First observations have no prior comparison. A supplemental constructor-linked trace resolves the ambiguous direction pairs in the initial elapsed-day lookup. [Per-bid inputs](benchmarks/observer-incremental-forecast-quotes/raw/quote-witnesses.json) · [Exact return/outward route evidence](benchmarks/observer-incremental-forecast-quotes/raw/route-witness.json) · [Complete bid hashes](benchmarks/observer-incremental-forecast-quotes/raw/cross-phase.json)

## B — Python incremental probe

B rebased the stock/receipt balance over the previously verified harvest and meal schedule. Changes in the ration basis, wages, month schedule, horizon, or nonzero agricultural climate losses take the full calculation path. Settlement still observes pre-meal wharf receipts, post-meal convoy receipts, warehouse caps and late arrivals. Separately, B reused the frozen city-shortage result while its complete validated economic row remained current. Targets with live granary holds bypassed that reuse and checked actual funding, personnel and access.

The prototype avoided 1,304 repeated scalar shortage calculations. Of the 62 original numeric misses, 35 could reuse the schedule and replay the balance in Python; the other 27 took the full path. The saved shortage calculation measured 8.1, 10.1 and 9.6 ms. For those same restore positions, the diagnostic changes in the numeric path before rebasing were +3.2, +2.7 and +2.9 ms; new rebasing and shortage-cache overhead cost 3.0, 2.1 and 1.9 ms. The modeled net savings were 8.3, 10.7 and 10.6 ms. Actual diagnostic changes across the affected workload were 9.0, 8.8 and 10.9 ms. These are paired-by-position component estimates from separately instrumented runs; the table below is the end-to-end result. [Prototype commit](https://github.com/kai987/Three-Kingdoms2-King-mainland/commit/4be4a9cdadbbcf8add2548082e834e7a29681053) · [Per-replay model](benchmarks/observer-incremental-forecast-quotes/python-incremental-probe.json)

| Complete turn, 12 restores per build | Accepted A | Python B |
|---|---:|---:|
| Median | 1,510.25 ms | 1,502.10 ms |
| Mean | 1,519.77 ms | 1,517.10 ms |
| P95 / maximum | 1,645.20 ms | 1,643.30 ms |

Paired-session savings were +6.2, −8.9, +22.1 and −4.6 ms. B missed the 5% target of **1,434.74 ms** by 67.36 ms; it also missed the earlier 1.25%/three-pair screen. A remains 110.25, 310.25 and 510.25 ms above the 1,400, 1,200 and 1,000 ms milestones, respectively. No independent confirmation was warranted. [Uninstrumented screen](benchmarks/observer-incremental-forecast-quotes/raw/screen.json)

B added 717 bytes to the compressed Python bundle and zero bytes to production WASM. Its shortage memo peaked at 84 entries, 23 retained demand objects and 5,052 shallow bytes of table, pairs and demand wrappers/installment containers. Up to two replaced economic tokens were still pinned at the next refresh. Those shallow counts exclude transitive or shared storage. The separate browser lifecycle check measured 3,577/3,572 ms from navigation to ready (one launch each). After replacement, both builds had 180,092,928 bytes of Pyodide capacity and 10,813,440 bytes in the march module. These are linear capacities, not process RSS or a long-run memory soak. [Cache footprint](benchmarks/observer-incremental-forecast-quotes/raw/cache-footprint.json)

## C — Resident primitive interface

The standalone, read-only WASM module receives integer identifiers and authoritative rows for cities, roster members, actual convoys and granary reservations. It maintains four bounded row tables and produces nine derived columns per affected city: grain, gold, reserves, market stock, eligible active garrison strength, outgoing convoy commitment, gross inbound cargo, outstanding granary hold and the source policy's grain floor. Phase initialization installs the current rows. After each real payment, the next message contains the generation, remaining books, actual outcome class and inserted, changed or deleted primitive rows. Cleanup releases the context. Rows are bounded at 8,192 and input frames at 512 KiB. The module has no campaign pointer, RNG, save API, quote selection or command handler.

Each turn used 12 initializations, 22 actual change frames and 12 closes. Initial projections installed 2,914 rows in total. Later updates examined 8,342 row appearances to discover just **48 changed rows**. Only the changed rows crossed the boundary; locating them still consumed host time. The module validated the same nine live-state columns at all 1,780 city/generation positions. Estimates of timely receipt, wage-protected affordability, route/weather permission, physical loading and meal deficits would need additional inputs and checks. Gross cargo in this diagnostic cannot pay a meal.

| Matched derived-output workload, ms per July turn | Compact JSON | Bounded binary |
|---|---:|---:|
| Input / response bytes | 73,280 / 19,338 | 95,704 / 39,184 |
| Initial integer ID mapping, median | 0.25 | 0.20 |
| Scan/project live primitive rows | 13.65 | 13.20 |
| Construct differences | 3.80 | 3.60 |
| Python buffer/JSON construction | 1.70 | 1.20 |
| Round trip including the WASM call | 3.60 | 4.60 |
| Of which WASM execution, including parse, refresh and reply encoding | 1.35 | 1.15 |
| Decode returned data in Python | 1.00 | 1.05 |
| End-to-end through applied response and cleanup, supplemental run | **24.20** | **24.70** |
| Direct Python reference computing the same outputs in that run | **9.20** | **9.80** |
| Median of paired Python-minus-interface costs | **−14.60** | **−14.90** |

The first format comparison used JSON/binary/binary/JSON fresh sessions with three restores each. The supplemental totals include ID mapping, projection, constructing changes, allocation, encoding, copying, guest parsing, dirty recomputation, response construction, decoding, applying changes and teardown; the independent correctness check is outside these timers. Subtract within each replay, then take the median. Subtracting the two printed column medians can give a different number. Raw exclusive guest clocks are available for parsing, refresh, response assembly and response encoding. Some are below Chromium's timing resolution. Binary used little-endian 32-bit inputs and 64-bit outputs; the small numeric IDs were often shorter in JSON.

The compiled diagnostic was 108,993 bytes and its WASM linear capacity peaked at 1,769,472 bytes. Both are isolated from the game export. The native side successfully rejected stale generations, discarded a closed context, and rebuilt from primitives. The actual game continued to calculate its original results in these read-only runs. The figures above compare an equivalent slice of work; there is **no full-turn native speedup** to report. [Cost pairs and memory](benchmarks/observer-incremental-forecast-quotes/compact-interface-probe.json) · [Interface source](benchmarks/observer-incremental-forecast-quotes/interface/src/lib.rs)

## Correctness, fault handling and compatibility

Three shadow replays checked **102 full economic plans and 5,340 city comparisons** against an independently recomputed scalar reference with private planning caches and auxiliary callbacks disabled for the reference call. Ordered cities, budgets, commitment records, shortages, reliable/conditional deliveries and arithmetic matched. The independent browser executions matched all July boundary, refusal, resource, roster, action and rank-order receipts. The native Python and native Rust-assisted references matched the stock browser's save, RNG, response size and reconstructed JS view at the same restore positions.

| Induced case on the same July input | Result for A and B |
|---|---|
| Ordinary dispatch | Guonei paid one book and 5,523 grain for cargo and escort rations. The original qualified-offer stream was restricted to ordinary transport solely for this fixture. |
| Regional dispatch failed after a real purchase | Liaoxi paid one book and 61 gold, retaining the 5,472 purchased grain locally. Replanning preserved the purchase exactly once. |
| Granary reservation followed by launch cancellation | The real cancellation handler released the reservation. Stocks and books agreed with the pre-attempt values. |
| Refused local order | Resources and roster stayed equal to the pre-attempt values; the planner continued from the real failed result. |
| Exception after actual local payment | The transaction restored the original save/revision. One retry produced the stock July checksum and RNG. |

There were also 800 stock/receipt/cap edge comparisons and 800 climate-change fallback checks. Local regression ran 129 tests on each backend; two backend-specific tests were skipped on Python, and all 129 passed under Rust. The suites include pending commitments, shared personnel, forecast/weather changes, bounded reverse-history eviction, ownership/diplomacy/route-access repricing, save validation and action recovery. The pinned march artifact verified, Rust formatting passed and standalone Rust/WASM parity passed 24,689 Python reference vectors. A desktop browser switched scenarios, loaded the July save and recovered it through the actual replacement worker on both builds. The initial opening of a different campaign gets its own campaign ID. The restored July save matched exactly. Candidate long campaigns, a 100-turn memory soak and independent retention confirmation were not run. [Fault and recovery evidence](benchmarks/observer-incremental-forecast-quotes/fault-cases.json) · [Named local tests and skips](benchmarks/observer-incremental-forecast-quotes/local-checks.json)

## Ranked architecture recommendation

| Direction | Decision and measured budget | Correctness, memory and maintenance |
|---|---|---|
| Existing Python engine | **Retain.** Best-supported full-turn baseline at 1,510.25 ms. | Existing invalidation and transaction rules, static deployment, no added memory. |
| Finer reuse of lane rejection/eligibility work | **Investigate the cost separately.** 17,160 negative hits, 61.4 ms in the entire mixed lane loop, 2,324 shared route-eligibility calls. Removable cost remains unknown. | A compact ordered representation might avoid walking unchanged negative cells. It must retain rejection multiplicities, insertion order, live permissions and physical slots. Moderate implementation risk. |
| Incremental Python forecast and shortage cache | **Archive.** Observed 0.54% median gain; two paired wins. The measured work saved is an order of magnitude below the materiality budget. | Low to moderate complexity, some extra retained city data and climate/hold exceptions; equivalence passed on this input. |
| Resident primitive interface | **Stop at feasibility.** About 15 ms additional cost on its supported slice for both encodings. | Extra host scans, ID mapping, strict receipt generations, recovery handling and a separate module. Static browser compatibility demonstrated. |
| Native multi-channel quote generation | **Do not proceed on this evidence.** The interface has displaced none of the real provider decisions. | Would need authoritative dated inputs, exact sequencing, route/market policy and margins large enough to repay construction and synchronization. High complexity and correctness risk. |
| Expand Stage 1's resident decision planner | **Keep closed.** Stage 1's full-turn regression and this stage's projection costs both argue against extension. | Maintains two representations while leaving fresh provider work in Python. |

**Stage 2.2 is a no-go for implementation along the proposed migration path.** If a separate measurement stage is commissioned, its first question should be how much time is spent traversing unchanged *empty* lanes and replaying their ordered blocker counts. Scope it to `Pass._city_offer_page`, `CityOfferCache.refresh` and the original rejection producers in `grain_dispatch._options`, `granary_planning.Network.collect` and `regional_procurement.Planner.options`. Keep both-direction transit/season checks, booking thresholds, shared staff, actual payment/receipts, history eviction and every original ordered reason. Measure per-generation positive, negative and first-visit work on fresh and late checkpoints. Require a same-save full-browser net gain after validated invalidation; 61.4 ms for the *entire* mixed loop alone does not reach the current 75.51 ms target. The 118 equal cross-phase bids provide a corpus for a correctness test, not a speedup estimate.

The accepted runtime was restored. Every file in the restored export matched the accepted control except the two build-identity manifests. No experimental logic entered main or production. [Restored build](benchmarks/observer-incremental-forecast-quotes/restored-build.json) · [Reproduction commands](benchmarks/observer-incremental-forecast-quotes/REPRODUCE.md)

## Development-branch verification

The restored-engine run on `420dd1beea296cbee95b0a5f82c29391c3817f50` and the final technical run on `da6d6e98745e5ee66d6a7c388a2f8121dc9c59ea` both completed successfully. The final workflow recorded **34 successful jobs and 3 conditional skips**. The follow-up corrected the instrumentation used to look up concurrent source slots and added constructor-level route receipts; July gameplay and the browser screen did not change. A second exact-commit export confirmed byte identity for all game assets other than the build-identity manifests. [Restored-commit CI](https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/48748154469) · [Final technical CI](https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/48751613413) · [Exact rebuild](benchmarks/observer-incremental-forecast-quotes/final-build.json)

The immutable evidence commit is `bfb8f9884540d871c73982a269c9f87d86a6c0dd`. Recalculation from the submitted raw directory and recursive SHA-256 verification both passed. The development branch also retains the isolated Python candidate at `4be4a9cdadbbcf8add2548082e834e7a29681053`. [Evidence commit](https://github.com/kai987/Three-Kingdoms2-King-mainland/commit/bfb8f9884540d871c73982a269c9f87d86a6c0dd) · [CI job receipts](benchmarks/observer-incremental-forecast-quotes/ci.json) · [SHA-256 manifest](benchmarks/observer-incremental-forecast-quotes/SHA256SUMS)
