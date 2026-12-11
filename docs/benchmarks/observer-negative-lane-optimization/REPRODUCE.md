# Reproducing the ordered-lane experiment

Use a clean checkout containing these diagnostics, a scratch directory, Playwright Chromium, and two independently built loopback exports. The revisions, export content digests, engine assets and four input SHA-256 values are in [identity.json](identity.json). The control build and the starting evidence head share the accepted game source. The experimental commit includes the focused unit fixtures. Run from the repository root. The referenced private benchmark saves remain external to Git.

The input directory contains `735.json` and `inputs/{000,180,720}.json`. Build each revision with `python3 -B game/build_web.py --out <output>`, using the repository's pinned Rust, WASM and vendored Pyodide runtime. Use independent loopback static servers with correct MIME types and the same Chromium executable for both exports. Set `BASE`, `SCRATCH`, `CONTROL` and `CANDIDATE` accordingly. Use an expendable evidence checkout for fresh runs, since preflight writes the raw evidence directory. Preserve the originally submitted measurements.

```sh
set -eu
e=docs/benchmarks/observer-negative-lane-optimization
n=docs/benchmarks/observer-native-faction-recovery
mkdir -p "$SCRATCH"
sh "$e/diagnose.sh" "$SCRATCH" "$BASE" "$CONTROL"
sh "$e/preflight.sh" "$SCRATCH" "$BASE/735.json" "$CONTROL" "$CANDIDATE"
python3 -B "$e/compare.py"
sh "$n/gate.sh" screen "$BASE/735.json" "$SCRATCH/raw" "$CONTROL" "$CANDIDATE"
```

For the four initial baselines, use `node tools/browser-tests/measure-saved-turn.mjs "$CONTROL" "$SAVE" 3` on each input. Keep detailed counts, grouped feasibility pricing, integrated cost probes and uninstrumented gate sessions in separate browser processes. Independent confirmation uses the same gate script with `confirm`, conditional on a passing screen. Apply the [original stopping rule](../observer-incremental-faction-planning/protocol.txt). Screen and confirmation scripts refuse to overwrite scheduled samples.

To recompute the submitted measurements from a verified checkout, use Python 3.11+.

```sh
e=docs/benchmarks/observer-negative-lane-optimization
python3 -B "$e/compare.py"
python3 -B "$e/analyze.py"
python3 -B docs/benchmarks/observer-prepared-cargo-evaluation/recompute.py "$e/raw" --stage screen
(cd "$e" && shasum -a 256 -c SHA256SUMS)
```

`probe.py` times real grouped boundaries and rotates the order of nine-repeat cost models. `price_index.py` prices a read-only replacement against the same live input. `integrated.py` captures boundary item sequences, original missing groups, phase-local allocation estimates and weak-reference lifetimes. Set DETAIL through the shell drivers. The architecture receipt driver takes configuration A for **both** exports to enable the shipped WASM services. The two lifecycle calls take variant `control` to inject a post-payment exception irrespective of the lane implementation. Receipt/diagnostic timings never enter either performance gate.

For the separate mutation ledger and grouped candidate rejection cost, append `mutations.py` to the low-overhead integrated probe and run one candidate restore.

```sh
{ echo DETAIL=False; cat "$e/integrated.py" "$e/mutations.py"; } > "$SCRATCH/mutation.py"
node "$n/measure.mjs" "$CANDIDATE" "$BASE/735.json" "$SCRATCH/mutations-B.json" "$SCRATCH/mutation.py" 1
```
