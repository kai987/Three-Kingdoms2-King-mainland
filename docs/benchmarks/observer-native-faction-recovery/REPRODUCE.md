# Reproducing the faction recovery evaluation

The immutable control revision and the prototype commit are recorded in [freeze.json](freeze.json). Use separate clean source checkouts for the control and candidate, and put this evidence directory at its repository-relative location in both checkouts. The prototype source and its Rust/WASM module are in the prototype's Git tree. Diagnostic hooks are installed only in the indicated measurement processes.

1. Follow the [checkpoint instructions](../../observer-incremental-faction-planning.md#reproduction) for the 227-02 seed 850501 save at offset 735. Match its file SHA-256 against freeze.json.
2. Follow the [architecture setup](../observer-runtime-architecture/REPRODUCE.md) for native CPython 3.14.2, Playwright Chromium, the pinned Pyodide distribution, Node and Rust 1.93.0. In each source checkout run `RUSTUP_TOOLCHAIN=1.93.0 python3 -B game/build_march_core.py --check` and `python3 -B game/build_web.py --out build/comparison`. Serve the two build/comparison directories on distinct loopback ports. Match the frozen asset hashes. The control export was built at 40aafbe0, with identical runtime trees at fc327627. Only the build identity differs when exporting a different documentary commit.
3. Set CONTROL and CANDIDATE to the trailing-slash static URLs, JULY to the verified save, PY to the exact native Python, and OUT to a new scratch directory. Run each command from the corresponding checkout. No shadow comparison belongs inside a performance sample.

```sh
set -eu
e=docs/benchmarks/observer-native-faction-recovery
a=docs/benchmarks/observer-runtime-architecture
mkdir -p "$OUT"
for item in phases services; do
  script=profile.py
  if [ "$item" = services ]; then script=services.py; fi
  node "$e/measure.mjs" "$CONTROL" "$JULY" "$OUT/browser-$item.json" "$e/$script"
  MARCH_CORE_BACKEND=python PYTHONHASHSEED=0 "$PY" -B "$e/measure.py" "$JULY" build/comparison "$OUT/native-$item.json" "$e/$script"
done
node "$e/measure.mjs" "$CONTROL" "$JULY" "$OUT/browser-cut.json" "$e/cut.py"
node "$e/measure.mjs" "$CONTROL" "$JULY" "$OUT/control-differential.json" "$e/differential.py" 1
node "$e/measure.mjs" "$CANDIDATE" "$JULY" "$OUT/candidate-differential.json" "$e/differential.py" 1
node "$e/measure.mjs" "$CANDIDATE" "$JULY" "$OUT/candidate-coverage.json" "$e/coverage.py"
node "$a/browser.mjs" "$CANDIDATE" "$JULY" A receipts "$OUT/candidate-receipts.json"
# In the prototype source checkout, including its native dylib.
MARCH_CORE_BACKEND=rust PYTHONHASHSEED=0 "$PY" -B "$e/fixtures.py" "$JULY" build/comparison "$OUT/fault-cases.json"
```

Check both differential traces, the independent ordinal/rational keys and the completed fault cases before scheduling timings. Run the [frozen rubric](../observer-incremental-faction-planning/protocol.txt) one browser at a time. Gate scripts refuse to overwrite a completed session. Run confirmation only after a passing screen.

```sh
sh "$e/gate.sh" screen "$JULY" "$OUT" "$CONTROL" "$CANDIDATE"
if python3 -c 'import json,sys;sys.exit(not json.load(open(sys.argv[1]))["passed"])' "$OUT/screen.json"; then
  sh "$e/gate.sh" confirm "$JULY" "$OUT" "$CONTROL" "$CANDIDATE"
fi
node "$e/kernel.mjs" "$CANDIDATE" "$JULY" "$OUT/kernel.json"
node "$e/lifecycle.mjs" "$CONTROL" "$JULY" "$OUT/lifecycle-control.json" control
node "$e/lifecycle.mjs" "$CANDIDATE" "$JULY" "$OUT/lifecycle-candidate.json" candidate
```

To check the **archived** results, run the following from the evidence checkout. Use the library and build manifests at the exact revisions for new experiments. The report separates Python delivery and setup, Rust execution, total allocations and authoritative commit costs.

```sh
python3 -B "$e/analyze.py" | diff - "$e/analysis.json"
(cd "$e" && shasum -a 256 -c SHA256SUMS)
```
