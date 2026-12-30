# Full browser spectator-turn optimization

July 247, turn 736 → 737 took **1,593.05 ms** at the median versus **1,970.45 ms** on the contemporary control. The saving was 377.40 ms (19.15%). The sub-second gate failed. The development branch contains the verified changes. The [raw results](benchmarks/observer-subsecond-runtime.json) include every timed sample, separate instrumented runs, unsuccessful prototypes, machine details and paired receipts.

## Builds and timing boundary

Control `5f9db86485ae09085a14870605ece0dedd07dfe0` and candidate engine `64fdd77e45a93bdf527e94098574bc98d729e23b` ran in Chromium 156.0.8078.4 with Pyodide 314.0.7 on the same Apple M1 Pro. Each of eight sessions restored the identical input before each of three replays. Both builds ran first and second in the sequence. Timing starts before the observer command and ends after the browser finishes handling and rendering its result. Restoring the save and independently computing checksums are outside the timed interval.

Both builds use the same 451,302-byte WASM file. The timed shells predate their code commits. All bundled Python entries, served JavaScript and WASM matched their respective Git revisions. An official rebuild at the exact candidate engine commit differed only in the build-identity manifest among 5,136 files. The input SHA-256 was `5b9b813dc06107b6e5d9c6852bac7421f7dfab840ea1686e74b91540a98b1f59`.

| July full-turn metric | Control | Candidate |
|---|---:|---:|
| minimum | 1,798.20 | 1,516.10 |
| median | 1,970.45 | 1,593.05 |
| mean | 1,971.71 | 1,643.20 |
| p95 | 2,251.60 | 1,854.90 |
| maximum | 2,251.60 | 1,854.90 |
| below 1000 | 0.00 | 0.00 |

Times are milliseconds. P95 is the nearest-rank estimate, rank 12 of 12. Each group includes its slowest replay.

| Five-turn window starting at | Control median ms | Candidate median ms |
|---:|---:|---:|
| 1 | 812.0 | 715.2 |
| 181 | 1,247.0 | 1,095.7 |
| 721 | 1,807.8 | 1,563.9 |
| 736 | 1,842.2 | 1,612.6 |

## Where the time went

The diagnostic worker tracks function entry, return, exception unwind and generator suspension. The table charges time to the innermost active phase. All rows in one column sum to one instrumented turn, up to rounding. The JSON function table separately lists call count, inclusive milliseconds, exclusive milliseconds and resumptions. Full-turn acceptance uses separate browsers with the hooks disabled.

| Disjoint instrumented scope | Control ms | Candidate ms |
|---|---:|---:|
| transport scheduling | 806.5 | 811.1 |
| economic planning | 261.0 | 249.5 |
| other strategic AI | 159.7 | 157.3 |
| view construction | 151.2 | 142.7 |
| validation | 119.2 | 109.0 |
| arrivals | 105.1 | 103.7 |
| military provisioning | 82.8 | 84.0 |
| response encoding | 59.2 | 62.1 |
| domestic orders | 60.2 | 60.9 |
| faction settlement | 59.1 | 59.1 |
| other Python | 33.9 | 34.0 |
| AI queue | 28.1 | 27.5 |
| transaction snapshot | 24.0 | 24.1 |
| offensive planning | 22.3 | 22.7 |
| reinforcement | 19.7 | 19.3 |
| diplomacy | 15.7 | 15.1 |
| convoy movement | 14.6 | 14.7 |
| view packing | 3.4 | 3.6 |
| Fetch outside Python, including worker handoff | 183.1 | 6.0 |
| Response decode and hydration | 83.1 | 37.1 |
| Map | 27.7 | 28.7 |
| Other render | 5.3 | 5.1 |
| Unclassified main-thread work | 12.8 | 8.0 |
| **Full instrumented turn** | **2337.7** | **2085.3** |

Uninstrumented helpers and ordinary object allocations are charged to their nearest measured caller. The candidate had 97 overlapping garbage collections, taking 33.5 ms in this sample. The counters do not measure the lifetime of every allocated object.

| Candidate hotspot | Calls | Inclusive ms | Exclusive ms |
|---|---:|---:|---:|
| `transport_candidates.Pass._city_routes` | 83 | 643.6 | 30.1 |
| `regional_procurement.Planner.options` | 330 | 250.3 | 59.8 |
| `granary_planning.Network.collect` | 83 | 104.2 | 27.5 |
| `transport_candidates.Pass._ordinary` | 272 | 48.5 | 15.2 |
| `faction_economy.plan` | 82 | 274.5 | 51.2 |
| `military_budget.budgets` | 82 | 123.6 | 77.7 |
| `winter_forecast._project` | 1,800 | 83.5 | 83.5 |
| `army_ration_budget.plan` | 252 | 68.8 | 58.4 |
| `travel.TravelCampaign._arrivals` | 1 | 118.4 | 91.5 |
| `campaign.Campaign.validate` | 1 | 104.8 | 31.2 |

## Architectural changes and stage decisions

1. **Measurement.** The first six control replays established the correct input and save checksum. Instrumentation then located the cost in channel enumeration, budgeting and response handling. The timed matrix and the development calibrations are recorded separately.
2. **Rust/WASM granary prototype.** Python checked current escorts, deadline and available room. Rust priced multiple lanes per target, searched the minimum affordable gross load and applied daily integer loss with the rolling remainder and seasonal cap. It matched 1,200 deterministic Python inputs and rejected three invalid requests. It also matched all four native replay traces. The 12-run median increased from 1,862.50 to 2,001.65 ms. The binary grew to 461,762 bytes. The shipping engine retains Python pricing. [Isolated patch](benchmarks/experiments/granary-pages.patch) and [differential check](benchmarks/experiments/check-granary-pages.py).
3. **Planning.** A quote-only granary network computes reserve profiles for eligible sources on demand. General reserve and relay planning retain the eager snapshot. Within one recovery scheduler each city has a personnel aggregate for active troops, payroll and buyer availability. Known city orders invalidate both endpoints. Failed or wider-scope orders clear the aggregate. Current budgets and resource commitments are rechecked before another order. Six calibration replays had a median of 1,800.4 ms.
4. **Dependencies across phases.** July had 1,910 logical offers and 440 freshly priced offers. All 118 identical fresh prices crossed from urgent to follow-up scheduling. They comprised 66 granary, 25 ordinary and 27 regional offers. The sampled endpoint wallet and roster fields matched. Command books changed in every case. Between the two matched plan pairs, 34 or 35 city records, four officers and multiple shared ledgers changed. These facts establish why endpoint equality alone cannot authorize a previous compound decision. A broader shared round-trip cache passed 19 focused tests and trace comparison but its six-run median of 1,944.7 ms gave no reason to retain it. [Isolated patch](benchmarks/experiments/shared-round-trip.patch).
5. **Other strategic work.** A synchronous read of marching officers can be shared by an economic plan, candidate pass or view. Callers get independent sets. The scope ends before a military, market, relief or personnel order can change availability. Combat, diplomacy and domestic priorities stay on their existing execution paths.
6. **Outside the AI.** The locked wire view extracts declared record fields and borrows already JSON-shaped values during synchronous encoding. Save exports and ordinary Python views stay detached. Staff settlement indexes short-term friendly transfers by destination. The validator checks every employed officer against one roster index. Arrivals still check a due column against the live list after an earlier conquest. The transactional state copy and rollback remain in use. The measured copy took about 24 ms. Replacing it with a domain-wide mutation journal would require proving rollback at every mutation site.
7. **Browser handoff.** Clients negotiate a transferable UTF-8 response. Older clients keep the text response. The comparison instrumented 152 ms for a 6,013,847-code-unit string conversion and 0.7 ms for transferring a 6,105,825-byte reply. Fresh writable opening previews are eagerly reconstructed from cached JSON. A negative-zero fallback preserves its numeric representation. A six-run intermediate build measured 1,631.3 ms. No render or simulation step was moved beyond the command boundary.
8. **Physical checkpoint experiment.** A July probe found 3,444 repeated forecasts of individual physical legs and 4,391 distinct ones, plus 394 daily-meal queries. The prototype preserved unrounded accumulators, checked weather and retained the bounded-horizon reference. All four native traces matched. In 12 full-turn replays it took 1,586.95 ms against 1,580.80 ms for the retained engine. The checkpoint cache increased median time by 6.15 ms. [Isolated patch](benchmarks/experiments/physical-checkpoint-forecast.patch).

## Interoperability, memory and setup

The candidate made 73 synchronous WASM calls, carrying 199,858 request bytes and 945,102 reply bytes. On the diagnostic run, JS encoding, allocation and copy took 1.6 ms in total, the WASM call took 13.7 ms and JS reply decoding took 0.9 ms. Python JSON encoding took 5.7 ms and decoding 12.8 ms. These measurements are nested in the phase table. Caller-side preparation and result materialization are included in the corresponding Python functions. The ABI samples give the operation name, both sizes and the three JS-side times. The previous two-worker route experiment saved about one millisecond in isolation, so this round kept authoritative execution sequential.

| Separate setup observation | Control | Candidate |
|---|---:|---:|
| Worker ready, ms | 2,367.8 | 2,341.4 |
| Pyodide linear heap after turn, MiB | 155.1 | 195.1 |
| Aggregate browser RSS before turn, MiB | 2,403.8 | 1,933.1 |
| Aggregate browser RSS after turn, MiB | 2,533.6 | 1,949.7 |
| Navigation to ready, ms | 4,023.0 | 3,471.8 |
| First restore, ms | 1,532.9 | 1,121.1 |
| Second restore, ms | 1,013.5 | 763.7 |

The candidate reserved 39.94 MiB more Pyodide linear memory. Sampled aggregate browser RSS was lower. RSS can count shared pages more than once. These are before/after observations, not a peak or a leak test. Navigation and restore medians are descriptive measurements from two cold browser sessions per build.

## Determinism, campaigns and technical checks

All 2,100 chronological AI order/action entries matched across the four five-turn windows. The paired comparison checked the candidate and rejection event digests, convoy departures, counts of freshly priced and reused offers, personnel and resource data in the save, RNG states, native save/view and reconstructed browser-view checksums. Published offers still pass normal live execution checks.

- The February 227 opening, seed 850501, ran for 720 turns in each build. Per-turn AI and RNG receipts, annual state checksums and 21 save/reload round trips matched. Both finished at turn 721 with checksum `e4dcc124c8b4576771e3fde39898c6642343e2bd56158a8b02dd548dbf1621f9`. [Twenty-year receipts](benchmarks/observer-subsecond/227-02-20y.jsonl).
- A February 184 opening with exceptional winter enabled, seed 850502, ran for 180 turns in each build. Six save/reload checkpoints matched. It exercised 335 battles, three faction eliminations, severity-3 snow, state-3 ice, empty markets, active relief and two simultaneous convoys from a source. No active city relay was sampled at a turn boundary in that campaign. Controlled transshipment and flood regressions supply coverage for those paths. [Opening rules](benchmarks/experiments/observer-cold-opening.json) and [five-year receipts](benchmarks/observer-subsecond/yellow-turban-5y.jsonl).
- The exact engine commit passed full GitHub Actions CI, including Python and Rust campaign shards, Rust/WASM, Pyodide, Chromium desktop/touch, and campaign soak. The workflow completed 34 jobs successfully and skipped three conditional jobs. Local Node 23 passed 64/66, with two PNG rebuild hashes differing. A complete rerun under the CI major, Node 24.18.0, passed 66/66. Rust format, the crate tests, the reproducible native/WASM build and 24,689 Python-to-WASM reference vectors also passed locally. [Full engine CI](https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/47412915335).

## Reproduction and decision

Run the verifier from the repository root. Adding `--require-subsecond` exits unsuccessfully for these results.

```sh
python3 tools/campaign-checkpoints/verify-observer-runtime.py docs/benchmarks/observer-subsecond-runtime.json
```

To rerun the measurements use Node with `tools/browser-tests/measure-saved-turn.mjs LOCAL_GAME_URL SAVE_JSON 3` for the recorded session sequence. Run `tools/browser-tests/profile-observer.mjs --decisions LOCAL_GAME_URL 5 SAVE_736 SAVE_721 SAVE_181 SAVE_1` for each build. The manifest records the checkpoint hashes. Use `compare_supply_offers.py` and `trace-offer-rechecks.py` in `tools/campaign-checkpoints/` with the relevant revision on PYTHONPATH. For the long comparison use `compare-observer-years.py SAVE_1 --turns 720` or `compare-observer-years.py game/data/campaigns/184-02.json --opening-options docs/benchmarks/experiments/observer-cold-opening.json --turns 180`, with the Rust backend and PYTHONHASHSEED=0. The report stores both independently obtained receipt-file hashes.

Functional parity, reproducible speed improvement, and exact-engine CI passed. The primary gate missed by 593.05 ms, so this round stays on the development branch. Transport scheduling is still the largest exclusive AI phase. The next engineering target is a single faction-wide comparison of current donor eligibility, market stock, commitments and receiving room, with explicit invalidation after each order. A useful first test is whether those verified inputs can eliminate work across the urgent/follow-up boundary that produced the 118 repeated prices. The failed Rust experiment shows the importance of measuring that whole boundary before moving more arithmetic.
