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
