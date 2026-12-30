# Batched city grain forecasts

A faction planning pass sends its changed cities to the native or browser WASM `city_grain_forecasts` operation in one request. A Python-only run uses the scalar forecast. Both read an immutable snapshot during each quote. Settlement, order issuance, RNG and saves stay in the campaign engine.

Python supplies dated harvests, wages, garrison ration rates expressed as monthly grain, expected winter losses, bookings, and the timing of real receipts. Rust projects each installment, including cumulative-third rounding, the warehouse cap, the first missed payment, donor reserve, late receipts and the adverse harvest case. A wharf receipt can pay a meal on its arrival turn. An ordinary receipt on that turn becomes available after the meal. The returned balance for an installment is the balance immediately after payment, before an ordinary receipt is added.

The existing incremental scheduler memo still filters unchanged cities. Within one AI phase, the bridge also reuses a city's last result when every numeric forecast input, including both receipt streams, the opening installment and horizon, still matches. No cache is stored in campaign state. A fully cached pass makes zero bridge calls. One changed input invalidates the affected city. Caller order and the Python shape of a forecast are preserved.

## Reproduce the comparison

Build the native core with `RUSTUP_TOOLCHAIN=1.93.0 python3 -B game/build_march_core.py --check`. Use the two public observer inputs described in the [runtime verification report](runtime-verification/README.md). Then run:

```sh
python3 -B tools/campaign-checkpoints/compare_city_forecasts.py yellow1.json chibi44.json
```

Both arms keep the rest of the engine on the same Rust backend. For each refreshed city, the checker compares every returned forecast field to Python. It also compares ordered command-book charges, AI action reports and strategy records, RNG, exported saves and full views at every turn. The comparison reads the supplied saves and prints JSON to stdout.

For browser timings, build and serve the PR base and candidate separately. Use `tools/browser-tests/profile-observer.mjs --decisions` with the same two saves and seven turns. Compare the uninstrumented `control_ms` samples for speed and the per-turn save and view checksums for parity.
