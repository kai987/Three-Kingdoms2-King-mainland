# Observer AI compute kernels

**July turn 736 missed the 1,000 ms acceptance gate.** The median complete Chromium command fell from 1,987.65 ms to 1,813.75 ms on the same Apple M1 Pro. The candidate took 8.75% less time. Its fastest replay took 1,745.80 ms.

The comparison used commit `27e22e0726877a9f47793da5da5e3f239056a24d` as the control. The earlier 2,022.45 ms median was measured in a separate run. Both distributions used Chromium 156.0.8078.4, Pyodide, the shipping WASM build and instant spectator speed. Four fresh browser sessions ran in control, candidate, candidate, control order with six reloads of the same save per session. Save loading and checksum verification were outside the turn timer.

## Four campaign checkpoints

Each row shows the uninstrumented median of five consecutive turns starting at the named checkpoint. All twenty full browser-view hashes, saves, RNG states and ordered decisions matched the control. The trace contained 2,100 AI order entries. The 2 ms opening difference is within the resolution of this short comparison.

| Starting turn | Control (ms) | Candidate (ms) |
|---:|---:|---:|
| 736 | 1,952.9 | 1,780.4 |
| 721 | 2,015.4 | 1,813.1 |
| 181 | 1,307.5 | 1,230.9 |
| 1 | 819.2 | 817.2 |

## What changed

- Rust prices both land and mixed-route search trees in one request for multiple origins sharing a directed graph. The host supplies current access and weather-adjusted edge costs. The predecessor trees preserve catalog edge order and city tie breaks. Each order still spends from live personnel, grain and transport capacity.
- City payroll, active troops and buyer availability share a roster scan. Fixed expenses and dated production schedules have separate dependencies from wallets, convoy commitments and daily grain balances. Offer enumeration shares one read-only commitment ledger. The next order obtains a new ledger.
- The browser references registered road sections by catalog position when validating or quoting their legs. Generated civil-servant identities have a bounded cache keyed by seed, serial number, names and legacy mode. Validators compare the actual record on every call.

## Where the time went

The following measurements include instrumentation. The strategic AI row includes transport and economy.

| July phase | Control (ms) | Candidate (ms) |
|---|---:|---:|
| Strategic AI | 1291.2 | 1171.9 |
| Transport decisions | 649.3 | 609.7 |
| Economic planning | 286.6 | 202.5 |
| Other strategic AI | 355.3 | 359.7 |
| State validation | 115.4 | 105.3 |

The instrumented Python/WASM boundary recorded 65 control calls and 73 candidate calls. Requests fell from 473,000 to 199,858 UTF-8 bytes. Replies increased from 803,062 to 945,102 bytes because Rust now returns predecessor trees. The full browser measurement includes both conversions.

All 459 numeric city forecast inputs in the 56 remaining batches were distinct. Sorting-key construction and final offer selection together took about 5.6 ms of exclusive instrumented time. Of 440 freshly priced offers, 118 had the same final terms as an earlier offer. Matching final terms alone cannot establish that an escort, market or warehouse was available before repricing.

The parallel experiment replayed eight actual July route batches. Splitting each batch by origin between two warm workers preserved every predecessor. Their median total was 3.75 ms versus 4.90 ms on one warm worker. Initializing the workers took 33.60 ms. The candidate keeps a single worker and executes orders in their original sequence. The isolated trial can be repeated with Node using `tools/browser-tests/benchmark-supply-workers.mjs LOCAL_GAME_URL SAVE_JSON`.

## Reproduction

Use `tools/browser-tests/measure-saved-turn.mjs LOCAL_GAME_URL SAVE_JSON 6` in each of the four sessions. For consecutive turns, run `tools/browser-tests/profile-observer.mjs --decisions LOCAL_GAME_URL 5 SAVE_736 SAVE_721 SAVE_181 SAVE_1` using Node. Run `tools/campaign-checkpoints/compare_supply_offers.py` on each revision to compare the AI orders and RNG. The input hashes, raw times, checkpoints, checksums, and kernel measurements are in the [measurement data](benchmarks/observer-kernels.json).
