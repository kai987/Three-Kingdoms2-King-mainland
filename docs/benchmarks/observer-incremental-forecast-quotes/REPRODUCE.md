# Reproducing Stage 2.1

## Sources and inputs

Use three independent checkouts: the evidence branch (run commands here), the stock web export at restored revision `0b48a1cb5d9507336f7f483054271a6f15b97df9`, and the experimental Python engine at `4be4a9cdadbbcf8add2548082e834e7a29681053`. Stock game, crate and Python source trees match the fetched development head `086fc5d38fb5befb595395f865a75fc368494220`. The native experiment is a separate diagnostic crate in this evidence folder. Do not add its WASM to a game export.

Use the [checkpoint reconstruction](../../observer-incremental-faction-planning.md#reproduction) for the July save. Its SHA-256 must be `5b9b813dc06107b6e5d9c6852bac7421f7dfab840ea1686e74b91540a98b1f59`. Install the [pinned Chromium, Pyodide, CPython and Rust prerequisites](../observer-runtime-architecture/REPRODUCE.md). From each game checkout run `RUSTUP_TOOLCHAIN=1.93.0 python3 -B game/build_march_core.py --check` followed by `python3 -B game/build_web.py --out build/comparison`. Serve each build/comparison directory on its own loopback port, with Content-Length, JavaScript/WASM MIME types and identity encoding. The original runs used static Node servers on ports 18670/18671. For example, run `python3 -m http.server 18670 --bind 127.0.0.1 --directory "$CONTROL_CHECKOUT/build/comparison"` in a separate terminal. Use 18671 for the candidate. Compare the asset SHA-256 values in environment.json before running.

Use absolute JULY, OUT (fresh directory), PY (native CPython 3.14.2) and PROTOTYPE paths. Keep one measurement process active at a time. The following commands use the real command/UI path and the previously checked-in benchmark drivers.

```sh
set -eu
e=docs/benchmarks/observer-incremental-forecast-quotes
a=docs/benchmarks/observer-runtime-architecture
n=docs/benchmarks/observer-native-faction-recovery
A=http://127.0.0.1:18670/
B=http://127.0.0.1:18671/
mkdir -p "$OUT/raw"
raw="$OUT/raw"
measure() { node "$n/measure.mjs" "$1" "$JULY" "$raw/$2.json" "$3" "$4"; }

node tools/browser-tests/measure-saved-turn.mjs "$A" "$JULY" 3 > "$raw/baseline-turns.json"
measure "$A" baseline-phases "$n/profile.py" 1
measure "$A" baseline-boundaries "$n/differential.py" 1
node "$a/browser.mjs" "$A" "$JULY" A receipts "$raw/baseline-offers.json"
node "$a/browser.mjs" "$A" "$JULY" A timing "$raw/baseline-view.json"
measure "$A" forecast-control "$e/forecast_probe.py" 3
measure "$A" lanes "$e/quotes.py" 3
measure "$B" python-boundaries "$n/differential.py" 1
node "$a/browser.mjs" "$B" "$JULY" A receipts "$raw/python-offers.json"
node "$a/browser.mjs" "$B" "$JULY" A timing "$raw/python-view.json"
measure "$B" python-shadow "$e/compare_forecasts.py" 3
measure "$A" cost-A "$e/probe_cost.py" 3
measure "$B" cost-B "$e/probe_cost.py" 3
```

Compare the 221 boundaries, 70 pages, ordered receipts and three view/save/RNG triples before running timing. The screen contains AB/BA/BA/AB paired fresh sessions, restoring July three times in each. It is a feasibility screen; the 5% materiality threshold appears in protocol.txt.

```sh
sh "$n/gate.sh" screen "$JULY" "$raw" "$A" "$B"
export RUSTUP_TOOLCHAIN=1.93.0
cargo fetch --locked --manifest-path "$e/interface/Cargo.toml"
cargo build --release --target wasm32-unknown-unknown --offline --locked \
  --manifest-path "$e/interface/Cargo.toml" --target-dir "$OUT/target"
wasm="$OUT/target/wasm32-unknown-unknown/release/forecast_interface_probe.wasm"
node "$e/interface.mjs" "$A" "$JULY" "$wasm" json "$raw/interface-json.json"
measure "$A" provider-cost "$e/provider_cost.py" 3
measure "$A" cross-phase "$e/cross_phase.py" 1
for slot in binary-1 binary-2 json-2; do
  node "$e/interface.mjs" "$A" "$JULY" "$wasm" "${slot%-*}" "$raw/interface-$slot.json"
done
for label in A B; do
  case "$label" in A) site=$A ;; B) site=$B ;; esac
  node "$e/faults.mjs" "$site" "$JULY" "$raw/fault-$label.json"
  node "$n/lifecycle.mjs" "$site" "$JULY" "$raw/lifecycle-$label.json" control
done
for format in json binary; do
  node "$e/interface.mjs" "$A" "$JULY" "$wasm" "$format" "$raw/interface-full-$format.json" complete
done
cat "$e/quotes.py" "$e/lane_detail.py" > "$OUT/all-lanes.py"
measure "$A" quote-witnesses "$OUT/all-lanes.py" 1
measure "$A" route-witness "$e/route_proof.py" 1
measure "$A" gross-A "$e/gross.py" 3
measure "$A" assembly "$e/assembly.py" 3
measure "$B" cache-footprint "$e/memory.py" 1
node "$e/interface-check.mjs" "$wasm" "$raw/interface-recovery.json"
PYTHONPATH="$PROTOTYPE/source" "$PY" -B "$e/rebase-check.py" "$raw/rebase-check.json"
```

For native-C/D, run the prior architecture native.py from its repository-relative location inside the prototype checkout with arguments C or D, JULY, timing, output path and `--export "$PROTOTYPE/build/comparison"`, and PYTHONHASHSEED=0. It loads the prototype Python source, uses explicit Python/Rust contexts and runs the shipped JS hydrator. For the backend test result use `MARCH_CORE_BACKEND=python` and `rust` with PYTHONPATH=source:tests and `python -B -m unittest -v test_remake_transport_coordination test_remake_economy_v2 test_remake_grain_economy test_remake_regional_market test_remake_strategic_granary test_remake_personnel_reservation test_remake_browser_runtime test_remake_grain_market test_remake_strategic_granary_v3021 test_remake_winter_weather`. Check cargo fmt on both crates and run `node tests/march_wasm_parity.cjs`. The exact test names and conditional skips are in local-checks.json.

The initial format comparison does not have the later cost-to-apply fields. The two supplemental runs add independent fresh Python reconstruction of all nine columns and measure end-to-end projection through applied outputs and cleanup. Those additional checks do not feed decisions or enter the uninstrumented screen. Reuse counters are taken at their real cache branches. High-volume witness runs are for attribution only; they do not replace the separately timed provider run.

## Verifying the submitted data

```sh
python3 -B "$e/analyze.py" "$OUT/recomputed"
for f in "$OUT/recomputed"/*.json; do cmp "$f" "$e/$(basename "$f")"; done
(cd "$e" && shasum -a 256 -c SHA256SUMS)
```

The analyzer reads the submitted raw directory relative to itself. To analyze a fresh run, copy the evidence directory into a checkout at the same relative path and replace its raw directory with your fresh measurements. The additional constructor-level route witness and its reproduction snippet are in [supplemental route evidence](route-reproduction.md). Runtime assets, dependency inventory, raw and derived files are identified separately so ordinary host timing variation cannot alter expected workload or deterministic checksums.
