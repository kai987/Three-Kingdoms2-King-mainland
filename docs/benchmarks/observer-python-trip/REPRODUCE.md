# Reproducing the Python trip comparison

Use separate clean exports of A (`58f1e2f1be54d38bbe01ee1fcfcbe2fe138e0265`) and C (`5a8661023c6828a5f2b1f5c67c210b98dca3e864`). B (`a0f61424781a282bacded6b5f4318c3e4ded133b`) supplies the archived connected source and an additional behavior reference. Only A and C enter timing. Use this evidence directory in the measurement checkout and the repository's normal web/browser prerequisites.

## Generation

```sh
e="$PWD/docs/benchmarks/observer-python-trip"
d="$PWD/build/python-trip"
mkdir -p "$d"
python3 -B "$e/generate.py" "$d/regenerated.py" >"$d/regenerated.json"
git show 5a8661023c6828a5f2b1f5c67c210b98dca3e864:source/remake/trip_layout.py >"$d/from-git.py"
cmp "$d/from-git.py" "$d/regenerated.py"
cmp "$e/generation.json" "$d/regenerated.json"
```

Generation stages the four exact archived inputs in a temporary directory and runs the original standard-library extraction script. It removes the Cython directive line and expands the single include with the generated projection and fact functions. No Cython, wheel or Emscripten compiler is needed for the experiment. The existing march WASM module and the Pyodide distribution use the normal build prerequisites.

From each revision run `python3 -B game/build_web.py --out "$d/control"` or `--out "$d/candidate"`. Capture their JSON stdout as `control-build.json` and `candidate-build.json`. Serve `$d` as the document root on one loopback origin with correct JavaScript and WebAssembly MIME types. See the [checkpoint reconstruction](../../observer-incremental-faction-planning.md#reproduction) for 227-02, seed 850501. Its July save is immediately before the command at turn 736.

## Correctness and timing

```sh
url=http://127.0.0.1:18665
save="$PWD/build/bench/base/prior/prior/old/735.json"
for build in control candidate; do
  for mode in short edges fixtures coverage; do
    node "$e/check.mjs" "$url/$build/" "$save" "$mode" "$d/$mode-$build.json"
  done
done
node "$e/check.mjs" "$url/candidate/" "$save" lifetimes "$d/lifetimes.json"
python3 -B "$e/freeze.py" "$d" >"$d/freeze.json"
i=0
for build in control candidate candidate control candidate control control candidate; do
  i=$((i+1))
  node tools/browser-tests/measure-saved-turn.mjs "$url/$build/" "$save" 3 >"$d/screen-$i-$build.json"
done
python3 docs/benchmarks/observer-prepared-cargo-evaluation/recompute.py "$d"
```

Use the [frozen protocol](../observer-incremental-faction-planning/protocol.txt) for a passing screen. The independent confirmation order is BA AB AB BA AB BA BA AB. Preserve three restores for each build in each pair. Give confirmation its own files and recompute with `--stage confirm`. Run the four distinct five-turn windows when a candidate reaches confirmation. Use `compare-supply-windows.mjs` for timing and full rendered views, then the `window` diagnostic for semantic receipts. Their outputs serve different purposes. The 720-/180-turn comparisons, 27 reloads, 100-turn memory and extended desktop/touch recovery follow only if all preceding gates pass.

The harness verifies the source loader, module bytes and Python code-object origins. All instrumented runs are separate from timed acceptance. Coverage performs three restores in one worker. The isolated cache-bound test touches 1,025 directed layouts, promotes the oldest before eviction and switches catalog. For descriptive cold costs the `startup` mode launches a fresh browser, records the verified bundle fetch and unpack and compares linear-memory capacity and tracked Python objects after equivalent states. Use three independent cold sessions per build. These measurements are local to Chromium and the loopback server.

The archived report can be audited with `python3 -B "$e/verify.py"` and `(cd "$e" && shasum -a 256 -c SHA256SUMS)`.
