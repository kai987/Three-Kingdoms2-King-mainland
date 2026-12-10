# Reproducing the connected trip study

Use the Apple arm64/Pyodide toolchain described in the [Cython pilot build record](../observer-cython-pilot/BUILD.md). The measured worker runs CPython 3.14.2, Pyodide 314.0.7 and the existing march WASM. Build the extensions ahead of time with Emscripten 5.0.3, ABI 2026_0, pyodide-build 0.39.4 and Cython 3.3.2. The retained game, the synthetic boundary and the functional extension are distinct artifacts. The experiment commit is `a0f61424781a282bacded6b5f4318c3e4ded133b`. The benchmark builds were exported immediately before that commit from the exact same kernel diff. [Freeze manifest](freeze.json)

Start with the control revision specified in the manifest. Install the repository's normal web-build and Playwright prerequisites. Build separately into `build/connected-trip/control` and `build/connected-trip/candidate`. Expose `build/connected-trip/` at a loopback HTTP origin with correct HTML, JavaScript and Wasm MIME types. Copy the evidence directory from the final evidence head into the working checkout. Use the July 736 input with the manifest SHA. [Checkpoint reconstruction](../../observer-incremental-faction-planning.md#reproduction)

## Build

```sh
d="$PWD/build/connected-trip"
e="$PWD/docs/benchmarks/observer-connected-trip"
python3 -B game/build_web.py --out "$d/control"
mkdir -p "$d/probe-src"
cp "$e/setup.py" "$e/trip_probe.pyx" docs/benchmarks/observer-cython-pilot/pyproject.toml "$d/probe-src/"
(cd "$d/probe-src" && pyodide build --no-isolation)
unzip -jo "$d"/probe-src/dist/*.whl '*.so' -d "$d"
```

The observed wheel is provided with its member hash. A fresh wheel can have new ZIP timestamps. Check out the experiment revision for the functional build, leaving the baseline export available.

```sh
python3 -B game/prepare_trip_kernel.py "$d/kernel"
(cd "$d/kernel" && pyodide build --no-isolation)
python3 -B game/build_web.py --out "$d/candidate" --trip-wheel "$d"/kernel/dist/*.whl
```

## Measure a live decision

The diagnostic worker extracts the accepted Python method using its source, inserts two outer clocks and a miss counter, and runs the ordinary browser command. Count mode adds hooks and reports opportunities by the live shortlist, demand and channel. It runs separately from the two-clock reference. Capture mode records complete oracle facts and projections. In registered mode a separate worker executes the real call sequence. Each full-route forecast has its ordinary or conservative departure determined from the previous result. Mismatching trip inputs stop the replay. The resident probe constructs cache entries and fresh Python results using the oracle’s numeric fields. It exercises the shared route LRU with synthetic cold projection values. The hypothetical arithmetic and warming of lower rate tables are uncharged. Only the bounded static geometry index can survive a weather scope. No turn work is shifted into the restore.

```sh
url=http://127.0.0.1:18665/control/
node "$e/check.mjs" "$url" "$SAVE" capture "$d/capture.json" 1
node "$e/check.mjs" "$url" "$SAVE" counts "$d/detail.json"
for pair in 1 2 3 4; do
  case "$pair" in 1|4) modes='scope registered';; *) modes='registered scope';; esac
  for mode in $modes; do
    node "$e/check.mjs" "$url" "$SAVE" "$mode" "$d/budget-$pair-$mode.json"
  done
  node tools/browser-tests/measure-saved-turn.mjs "$url" "$SAVE" 3 >"$d/budget-$pair-control.json"
done
node "$e/check.mjs" "$url" "$SAVE" crossing "$d/calibration.json"
python3 "$e/budget.py" "$d"
```

The crossing calibration borrows a complete result across the CPython extension boundary eight times per real request. A separate four-iteration calibration creates and releases the expected and conservative result dictionaries using the actual observed miss/hit patterns. Neither calibration is a game speed measurement. Clock resolution and reference ownership make these descriptive submeasurements. The single timed lifecycle and its phase release determine the budget.

## Verify behavior and full browser latency

The normal benchmark has no diagnostic hooks. Each invocation starts a fresh browser, restores three times, and measures the public observer command through simulation, validation, reply, hydration and render. Startup, checkpoint restoration and independent hashing are outside the interval. Run serially.

```sh
for b in control candidate; do
  for mode in edges short coverage fixtures; do
    node "$e/functional.mjs" "http://127.0.0.1:18665/$b/" "$SAVE" "$mode" "$d/$mode-$b.json"
  done
done
i=0
for b in control candidate candidate control candidate control control candidate; do
  i=$((i+1))
  node tools/browser-tests/measure-saved-turn.mjs "http://127.0.0.1:18665/$b/" "$SAVE" 3 >"$d/screen-$i-$b.json"
done
python3 docs/benchmarks/observer-prepared-cargo-evaluation/recompute.py "$d"
```

Use the [frozen protocol](../observer-incremental-faction-planning/protocol.txt) for the independent confirmation, four-window tolerance and stopping rules. The functional harness also accepts `window` for five actual worker turns with full receipts, `startup` for cold diagnostics, and `campaign-720` / `campaign-180` for the long domain sequences when the gates permit. Reuse the repository's existing memory and recovery harnesses. No private save is included.
