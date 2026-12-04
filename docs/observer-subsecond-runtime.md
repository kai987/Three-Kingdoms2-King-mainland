# Spectator turn 736, July 247

The development baseline is `5f9db86485ae09085a14870605ece0dedd07dfe0`. The benchmark restores the July checkpoint before each replay and measures the full browser command through rendering. The control's Python bundle members and WASM bytes match this revision. Its previously built shell records the earlier build commit. The [measurement file](benchmarks/observer-subsecond-runtime.json) contains raw samples and the instrumented function table.

## Baseline attribution

One instrumented Chromium turn took 2,399.5 ms and produced the expected final save checksum. The following wall times partition that turn. Per-function rows in the measurement file contain call count, inclusive milliseconds, exclusive milliseconds and generator resumptions. Exclusive times subtract nested monitored functions. Allocation and uninstrumented helpers are charged to their nearest measured caller.

| Scope | ms |
| --- | ---: |
| Strategic AI | 1567.4 |
| Other Python, including movement, validation, view and JSON | 507.7 |
| Browser fetch outside the monitored Python dispatcher, including worker and response handoff | 187.3 |
| Response reading, decoding and view hydration | 90.1 |
| Map rendering | 33.1 |
| Other rendering | 5.4 |
| Remaining main-thread command work | 8.5 |

The worker was ready at 2,335 ms after its time origin. Pyodide linear memory was 162,660,352 bytes before and after the turn. The 99 Python collections occupied 38.2 ms inside the measured phases. The 73 calls into JavaScript for native computation occupied 21.5 ms inside Python. The JSON file records the request and reply lengths in Unicode characters. Neither diagnostic is additive to the wall-time table. The elapsed-time residual inside fetch includes unclassified work. Hooks change execution cost, so only separate uninstrumented replays count for acceptance.

Run `tools/browser-tests/attribute-saved-turn.mjs` with Node, the local release URL and July save. It instruments only its disposable browser worker. For uninstrumented samples use `tools/browser-tests/measure-saved-turn.mjs` with the same inputs and an explicit repetition count.

## Strategic granary batch experiment

The prototype batches each eligible target's granary lanes. Python checks current escort, deadlines, source safety and receiving room. Rust finds a minimum payable load, simulates daily integer cargo loss and applies the seasonal projection. The host constructs signed quotes and commits from live resources in the original order. The Python quote remains the reference.

Across 12 uninstrumented replays per build the prototype took **2,001.65 ms** versus **1,862.50 ms** for the control. Both produced the expected July save. Native five-turn replays on all four checkpoints matched every recorded supply decision, fresh/reused count, order trace, save, view and RNG. A differential run passed 1,200 deterministic lanes and rejected three invalid requests. Moving this work to WASM failed the full-turn performance gate. Production retains Python shipment pricing.

The isolated [source patch](benchmarks/experiments/granary-pages.patch) applies to the baseline. Build the core using the repository's pinned compiler, then run the [differential check](benchmarks/experiments/check-granary-pages.py) with PYTHONPATH=source and MARCH_CORE_BACKEND=rust. Raw timings include all slow replays.

## Planning and repeated offers

A decision-only granary network now computes source profiles when eligibility reaches the reserve check. Reserve management and relay planning still build all profiles. During one recovery scheduler, staff totals belong to each city. A purchase or ordinary, granary or regional dispatch invalidates both endpoint totals. Compound or unsuccessful orders clear all totals. Stocks, commitments, capacity and candidate selection are rechecked after payment. Six initial July calibration replays had a median of 1,800.4 ms. The four-checkpoint native trace matched and 50 targeted tests passed.

All 118 repeated fresh prices crossed from the urgent scheduler to the follow-up scheduler: 66 granary, 25 ordinary and 27 regional. None repeated in the same scheduler. Diplomacy, army deployment, appointments and city wallets can change in between. This finding supports sharing the physical inputs while continuing to establish current eligibility.

A second attribution run identified 150.4 ms in Pyodide's conversion of a 6,013,847-character JSON response into JavaScript, before main-thread decoding. Main-thread response parsing took 18.2 ms and catalog hydration 63 ms. These are samples from a separately instrumented run.

## Further experiments and integration

The [cross-phase round-trip experiment](benchmarks/experiments/shared-round-trip.patch) shared physical trip prices between separate passes on the same weather snapshot. It matched the native decision suite and passed 19 focused tests. Its six-run median of 1,944.7 ms did not justify retaining the extra lookup path. The integrated build instead shares marching membership only while evaluating a synchronous read. Recipients get independent sets. The scope ends before the scheduler can commit a purchase, dispatch, relief or personnel order.

The worker can send a JS-owned UTF-8 buffer when the current client requests it. This avoids converting the full Python response to a JavaScript Unicode string. Legacy clients continue to receive text. Local save responses retain their existing API. The locked wire view copies declared dataclass fields and references JSON-shaped values only through synchronous encoding. Public Python views and save exports remain independently writable.

The roster validator indexes actual city membership once and still checks each person. Short-term incoming transfers are grouped by destination for civil-staff settlement and display. Arrivals recheck live membership for due columns, including cancellations caused by a previous conquest. Scenario hydration eagerly reconstructs the same writable JSON objects. In a separate browser microbenchmark on the 7,564,974-byte opening preview array, the six parsing samples took 17.4–25.1 ms versus 64.9–72.5 ms for structured cloning. Negative zero retains its exact value on the clone path.
