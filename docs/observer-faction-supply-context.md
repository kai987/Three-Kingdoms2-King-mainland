# Faction supply scheduling on the July 247 observer turn

**July missed the sub-second target.** July 247, turn 736 → 737 took **1,599.00 ms** at the median, against **1,657.65 ms** on the contemporaneous branch baseline. This saves 58.65 ms (3.54%). Another 599.00 ms (37.46% of the candidate median) is needed to reach 1,000 ms. The earlier 1,593.05 ms was measured in a different round.

| Final July series | Replays | Minimum ms | Median ms | Mean ms | Nearest-rank P95 ms | Maximum ms | Below 1 s |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Control | 24 | 1,520.70 | 1,657.65 | 1,755.82 | 2,331.70 | 2,350.60 | 0 |
| Candidate | 24 | 1,460.00 | 1,599.00 | 1,638.65 | 1,772.70 | 2,441.40 | 0 |

Each checkpoint below includes the same five consecutive turns twice per build, first with the candidate running first or second, then in the opposite order. Every browser view and save matched.

| Starting turn | Control median ms | Candidate median ms | Change |
| --- | --- | --- | --- |
| 1 | 715.6 | 705.3 | -1.4% |
| 181 | 1,028.4 | 1,017.9 | -1.0% |
| 721 | 1,603.2 | 1,530.8 | -4.5% |
| 736 | 1,681.8 | 1,576.1 | -6.3% |

All 2,100 chronological order and action entries, RNG receipts, supply decision and rejection digests, and natural campaign outcomes matched. July retained 1,910 logical offers, 440 fresh prices, 1,470 reused candidates and 22 calls to the commitment handler. The native traces record the authoritative order outcomes, including convoy departures. The [complete measurements and file hashes](benchmarks/observer-faction-supply-context.json) are committed alongside the [raw receipts](benchmarks/observer-faction-supply/).

## Builds and method

The development baseline was `2ccaa09a4c2f822bfdc9060feade6b1715fa839d` on `codex/observer-compute-kernels`. It includes the engine previously benchmarked at `64fdd77e45a93bdf527e94098574bc98d729e23b`. The new browser engine was built from `826005ac`. The report and its verification tools come after that engine commit. The branch's final CI run can be found by its report SHA. Compare the two commits under `source/remake`, `game` and `crates` to verify runtime identity.

Both builds ran in Chromium 156.0.8078.4 on the same Apple M1 Pro using Pyodide 314.0.7, the same WASM backend, instant observer speed and the same 227-02 seed 850501 save. The input SHA-256 was `5b9b813dc06107b6e5d9c6852bac7421f7dfab840ea1686e74b91540a98b1f59`. Each July session restored that input before each of three measurements. The clock started before the observer command and stopped on its return after the interface handled the response and rendered the new state. Browser startup, restoration and independent hashing were outside the interval. P95 is the nearest-rank sample. Every completed sample is included.

A preliminary run of the source-sharing stage timed out before the start button became available. It produced zero turn samples. The comparison was repeated using a persistent loopback static server. The first integrated 12-versus-12 comparison was close enough to warrant more sessions. The archive includes those preliminary times, the extended comparison and the final engine measurements. In the final experiment A denotes the control and B denotes the candidate. Eight paired blocks reversed which build ran first. Four-save sensitivity runs also reversed the order for each save and used fresh browsers. Diagnostic sessions used separate browsers from acceptance sessions. The two long-running native replay processes were outside the final timed batches.

## Where the computation went

The first new instrumented baseline spent 857.5 ms in transport scheduling and 249.4 ms in economic planning. Regional procurement handled 330 destination requests. Its 262 ms inclusive time included route retrieval, winter safety checks, escort ration calculations and destination pricing. One Python reference profile recorded 7.58 million calls across a full command with ordinary copied views. It served to identify callers. Chromium handles the compact view differently, and its complete-turn latency is measured separately.

| Exclusive browser phase | Control ms | Candidate ms |
| --- | --- | --- |
| transport scheduling | 815.6 | 789.4 |
| economic planning | 256.5 | 248.8 |
| other strategic AI | 167.1 | 168.6 |
| military provisioning | 88.8 | 92.6 |
| arrivals | 104.4 | 107.0 |
| view construction | 149.1 | 149.8 |
| response encoding | 60.9 | 54.0 |
| validation | 108.0 | 109.4 |

The table uses one paired instrumented replay per build. Instrumentation adds overhead. Nested function timings and overlapping garbage collection are reported separately. The diagnostic candidate used the same rule engine as the final build and predates the added read-only reply recovery.

| Work during the July turn | Control | Candidate |
| --- | --- | --- |
| Scheduler route-search calls | 117 | 38 |
| Regional pages prepared across destinations | 0 | 64 |
| Regional source eligibility and pricing calculations | 1172 | 1172 |
| Granary donor evaluations | 1600 | 1175 |
| City capacity calculations | 3183 | 1879 |
| Economic plans | 82 | 82 |
| Base military budget calls | 82 | 82 |
| Seasonal physical projections | 1800 | 1800 |
| Commit handler calls | 22 | 22 |

494 distinct directed route/mode entries were actually read from the same path objects across the two phases, up from 0 in the reference. This is an observed reuse count for physical facts. The detailed profiler separates source preparation, route search, destination evaluation, and execution. Regional source-price computations still total 1172; reducing search calls did not remove that work.

The negotiation reduced the measured command reply from 6,105,825 to 5,323,138 bytes (12.82%). Both builds used 451,302 WASM bytes. The compressed Python bundle changed from 1,033,461 to 1,036,247 bytes. Worker-ready times in these two diagnostics were 2476 and 2434 ms. See the [control response breakdown](benchmarks/observer-faction-supply/response-control.json) and [candidate breakdown](benchmarks/observer-faction-supply/response-candidate.json) for bytes per field and exact equality across the turn.

## Decision data and invalidation

| Data read | Owner and lifetime | What gets recomputed |
| --- | --- | --- |
| Catalog roads, mode restrictions and equipment definitions | Existing verified catalog and route services | Catalog replacement gets a new identity and new graph. |
| Directed physical route books | The current strategy turn, one book for each faction and physical state | Reacquire for active road identity, the current weather snapshot, turn, ownership, allowed transit or mode-aware policy changes. The two policy booleans partition directed routes. Keep both directions, including failed searches. |
| Donors, appointments, slots and escorts | `SupplySources` for one economic decision | Build new facts after an order. Garrison absences and market-officer absences have different definitions. A diplomatic envoy's garrison can remain in its city. |
| Regional source inventory and offer limits | One planner and actual policy class per decision | Published market prices use the current turn, town, month, recorded stock/supply and economic rules. Actual available stock, gold, payroll protection, quota and receiving room are checked separately. Each caller receives its own price record. |
| Granary source eligibility | One network for an unchanged plan | Within that network, city, stock credit and urgent release permission select the result. Rebuild after an order. Preserve failures and the original target policy, order and shortlist. |
| Forecast inputs and enriched economic rows | Existing batch kernel, plus one recovery phase for the enriched row | Reuse a row only when the validated budget record is the same and dated inbound, uncertain cargo, conditional cargo, wharf receipts, reservations, military staging and winter reserves agree. Compare sparse arrival inputs before building the nine-turn native payload. |
| Compound offers and execution | Existing per-phase offer cache and authoritative order handlers | Known successful city orders invalidate both endpoints. Recheck reverse blockers and holds. Unknown and failed orders clear the mutable source results. Every selected order still verifies personnel, available books, funds, cargo, slots and access. |

Regional procurement prepares the exact set of policy-eligible directed pairs for a read-only page and searches missing pairs in batches. The existing single-destination path remains available for direct commands and differential tests. The source offer is priced once for each applicable stock-protection policy within the planner. Each destination still iterates its permitted sources and prices its own demand, deadline, market, cargo loss, capacity and return. The scheduler never shares a signed payable offer between urgent and follow-up phases. Phase transitions may change large numbers of city and personnel records together.

The weather optimization uses one sufficient condition. Every route ice-risk branch requires at least one reach with state 1 or higher. An all-clear weather snapshot can answer the risk query immediately. The existing cold/ice calculation runs for every potentially affected route when the snapshot contains a nonzero reach. The optimization uses observed weather and leaves RNG untouched.

## Arrivals, response transport and experiments

The July arrival batch contained 43 convoys and two military columns. One military column was due at entry. A native diagnostic attributed roughly 54 ms to resolving the actual tactical battle inside arrivals. Earlier arrivals can change the destination ownership of later columns. The measurements support keeping the existing chronological settlement and live permission rechecks. Building another due-event index for these two columns would address little of the observed cost.

The UTF-8 reply still transfers the worker-owned buffer. A client can now opt into references within a single response. The catalog's convoy array also exists in the authoritative game ledger. City employee rows also occur in the same response's civil-staff register. The producer checks object identity before emitting these references. The frontend restores independent writable copies before returning the full view. Existing text and compact protocols remain available. A missing employee, evicted catalog or unknown view format after a committed command triggers one plain state read. The restart test reloads the page, waits for the old worker to close, restores the compact save into the fresh worker, and checks the next authoritative turn. Both desktop and touch fault-injection cases observed one POST, one recovery GET and the correct turn-737 checksum. No previous turn's dynamic rows are needed during recovery.

The previous Rust granary prototype, shared round-trip price cache, and physical checkpoint-forecast cache did not establish gains on this workload. The present comparison reuses the validated WASM kernels. It does not introduce an additional worker, Rust port, search budget or order type. The 118 equal prices in the earlier audit were not sufficient evidence to reuse complete offers. The new evidence identifies actual reuse of directed physical facts separately.

| Exploratory build or comparison | July median ms | Scope |
| --- | --- | --- |
| Contemporary control calibration | 1,805.8 | 3 restores |
| Source snapshot | 1,681.8 | 3 restores |
| Shared physical books | 1,793.2 | 3 restores |
| Batched regional paths and sparse forecast inputs | 2,182.8 | 3 restores |
| Fully integrated, before reply recovery | 1,670.6 | 24 restores |
| Final engine | 1,599.0 | 24 paired restores |

The three-replay figures guided investigation. They are sensitive to startup and concurrent profiling. The first single-pass five-turn comparison also showed slower late windows; all these observations are retained. The repeated, counterbalanced final windows above resolve the order sensitivity. A separate source-first procurement experiment compared the existing page planner (1,574.10 ms) with transposed source iteration (1,565.05 ms), 12 restores each. The [patch](benchmarks/observer-faction-supply/source-major.patch), [raw sessions](benchmarks/observer-faction-supply/source-major-sessions.json) and differential receipts are available for independent review. The prototype won two of four session-median pairs; its 9.05 ms pooled gain was smaller than the variation between those sessions. It remains an experimental patch. An additional one-change comparison measured 1,614.90 ms with regional page batching and 1,634.55 ms with the single-destination reference. Session-level results varied in direction. The reduction in route-search calls is measurable; the standalone latency benefit is inconclusive. The full-branch July saving includes the economic and wire changes. [Ablation timings](benchmarks/observer-faction-supply/regional-batching-ablation.json).

## Validation and remaining work

| Memory run | Turns | Cold RSS MiB | Post-load RSS MiB | Peak sampled RSS MiB | Post-turn RSS MiB | Final linear heap MiB | Collections | Overlapping GC ms |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| desktop control | 100 | 899.9 | 1,988.7 | 2,090.9 | 1,311.9 | 281.0 | 6815 | 13,670 |
| desktop candidate | 100 | 898.4 | 1,988.3 | 1,997.5 | 1,557.4 | 281.0 | 6850 | 14,374 |
| touch control | 3 | 888.3 | 1,932.0 | 1,939.3 | 1,923.1 | 195.1 | 256 | 106 |
| touch candidate | 3 | 887.7 | 1,929.1 | 1,983.0 | 1,990.8 | 195.1 | 252 | 128 |

RSS is the sum for processes in this browser and can count shared pages twice. The peak is sampled during commands at approximately 200 ms. Each run records every post-turn reading, three save/reload cycles and a switch to the 184 scenario and back. Every transferred reply buffer detached in the worker. Desktop comparisons cover 100 consecutive turns. Touch coverage used Chromium mobile emulation for three turns and the fault-injection checks. Physical handset memory was unmeasured. These samples bound observed growth over the measured window. Both desktop heaps grew from 195.1 to 281.0 MiB. The candidate finished with higher RSS than the control despite its lower sampled peak. Its ten-turn RSS medians ranged from 1,491 to 1,612 MiB after restoration; save/reload cycles increased RSS in both builds. One process per build cannot establish lifetime leak freedom or attribute that retained-RSS difference to the new caches.

| Natural campaign | Turns | Exact reload checks | Final save SHA-256 |
| --- | --- | --- | --- |
| 227-02 / 850501 | 720 | 21 | `e4dcc124c8b4576771e3fde39898c6642343e2bd56158a8b02dd548dbf1621f9` |
| 184-02 / 850502, exceptional winter | 180 | 6 | `0a8916ab29e381d355618063ddb8dfc996b6e3775b8abdc41d54db34ca4b14f4` |

The comparison includes per-turn AI and RNG receipts plus yearly state checksums. Two fixtures specifically exercise same-turn changes to published market stock and eviction of an older reverse-shipment blocker from the bounded 100-entry history. A controlled regional market fixture checks positive quotes and source-specific failures on both sides of the 30-day stock threshold. An active two-feeder city relay was dispatched, saved compactly and restored before receipt. Its economic plan matched the uncached implementation on repeat reads. Additional coverage includes failed compound purchases, shared escort assignments, changed availability, diplomacy/ownership, severe ice, unknown references, incomplete replies, ordinary/compact saves, and read-only recovery after a successful command.

Local validation included both 96-test affected Python suites (three native-only cases skipped with the Python backend), a separate bounded-history eviction regression, the Rust crate and format check, the pinned WASM build, 24,689 Python/WASM parity vectors, all 66 Node tests, and real Pyodide desktop and touch runs. The [intermediate engine workflow](https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/48520814112) and exact report-commit CI are separate runs. The final report-commit run is identified with its SHA in the delivery message.

Functional parity held on the four checkpoints and both natural campaigns. The repeated windows and contemporaneous July median support an incremental performance improvement. The measured memory series ended without undetached reply buffers. The primary and preferred latency targets remain open. The development branch is the delivery surface.

The largest remaining cost is transport. Candidate coverage and the 330 regional destination evaluations stayed constant; shared physical searches and smaller responses saved a portion of their cost. The next hypothesis worth testing is whether the seasonal outbound and return projections of overlapping directed legs can share exact work at node boundaries. A prototype would have to carry fractional food and cargo totals, preserve each rounded arrival day and prove parity on ice and bounded forecasts before a WASM batch would be justified.

## Reproduce

Use a separate static export of each revision on loopback and the same four saves. Verify their SHA-256 values against the [machine-readable report](benchmarks/observer-faction-supply-context.json). The following tools use the public observer command and the actual worker.

| Measurement | Entry point and inputs |
| --- | --- |
| July sessions | `node tools/browser-tests/measure-saved-turn.mjs LOCAL_URL JULY_SAVE 3` in the recorded build order |
| Paired windows and complete views | `node tools/browser-tests/compare-supply-windows.mjs CONTROL_URL CANDIDATE_URL JULY_SAVE TURN721 TURN181 OPENING` |
| Browser phases and payload | `attribute-saved-turn.mjs` and `inspect-supply-response.mjs` under `tools/browser-tests`, each with a local URL and July save |
| Availability, search, pricing and commit counts | `PYTHONHASHSEED=0 MARCH_CORE_BACKEND=rust PYTHONPATH=SOURCE python3 -B tools/campaign-checkpoints/profile-supply-context.py JULY_SAVE` |
| Native action, order, RNG, save and view comparison | `compare_supply_offers.py` in the same directory, with all four saves and the appropriate source tree |
| Campaigns | `compare-observer-years.py OPENING --turns 720` and `compare-observer-years.py game/data/campaigns/184-02.json --opening-options docs/benchmarks/experiments/observer-cold-opening.json --turns 180` |
| Memory and recovery | `measure-supply-memory.mjs LOCAL_URL JULY_SAVE OTHER_SCENARIO_SAVE desktop 100` or `touch 3`, and `smoke-supply-view.mjs LOCAL_URL JULY_SAVE desktop` or `touch` |

Recompute the published results from the repository root. The second command enforces the strict release target.

```sh
python3 -B tools/campaign-checkpoints/verify-faction-supply.py docs/benchmarks/observer-faction-supply-context.json
python3 -B tools/campaign-checkpoints/verify-faction-supply.py docs/benchmarks/observer-faction-supply-context.json --require-subsecond
```
