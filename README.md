# Batched city forecast validation

Engine [fe3e6f95](https://github.com/kai987/Three-Kingdoms2-King-mainland/commit/fe3e6f95d2efc7ef3340c4ca9894164295287be5), baseline dc83642a600a81cfd5839e6684e737192f4d6c80. [Pull request](https://github.com/kai987/Three-Kingdoms2-King-mainland/pull/137). [CI](https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/47329198713).

Each browser build used seven distinct turns twice per save in fresh Chromium contexts, on an Apple M1 Pro. The execution order was base, candidate, candidate, base. Times are uninstrumented wall-clock milliseconds including the browser command and rendering. P95 uses nearest rank (maximum for 14 samples). Timing differences are descriptive for these saves.

| Scenario | Python median | Rust/WASM median | Python P95 | Rust/WASM P95 |
|---|---:|---:|---:|---:|
| 184-02 | 582.3 | 581.2 | 819.1 | 776.3 |
| 208-10 | 1031.1 | 1028.9 | 1322.5 | 1344.8 |

The save and view digests agree on every compared browser turn. All forecast fields, ordered AI command charges, reported actions, strategy state, RNG, save checksum and view digest also agree in the native replay. The original pre-port function and the batched planner independently produced identical per-turn sequences of city forecasts. Input hashes and per-turn results are in the JSON files. Local checks included Python and Rust campaign regressions, crate tests, the pinned reproducible build and real WASM ABI parity.

For reproduction, see the [source instructions](https://github.com/kai987/Three-Kingdoms2-King-mainland/blob/fe3e6f95d2efc7ef3340c4ca9894164295287be5/docs/city-grain-forecast.md). The A/B JSONL files are the raw browser outputs. Run original_comparison.py from each source checkout with PYTHONPATH=source and MARCH_CORE_BACKEND=rust, supplying the two public test saves in the documented order. No player saves are included.
