# Stage 4.1 reproduction

The experiment compares the self-contained browser application served locally from two static exports. Chromium runs its normal Pyodide worker and existing game WASM. The Python HTTP game server is outside this measurement. See [protocol.txt](protocol.txt) for the frozen schedule.

## Check the archive

Run from the evidence checkout with Python 3.11 or later.

```sh
e=docs/benchmarks/observer-pyodide-runtime
(cd "$e" && shasum -a 256 -c SHA256SUMS)
python3 -B "$e/compare.py"
python3 -B "$e/analyze.py" | diff - "$e/results.json"
```

The original four input saves are external to Git. Their hashes are in [the input registry](../observer-negative-lane-optimization/identity.json). BASE points to the directory with `735.json` and `inputs/000.json`, `inputs/180.json`, `inputs/720.json`. Replays use the complete save, including the original RNG state.

## Build two static exports

Use clean source trees from these commits, with the pinned dependencies and Rust 1.93.0 available. Set OUT to a new absolute scratch directory. From each checkout run `RUSTUP_TOOLCHAIN=1.93.0 python3 -B game/build_web.py --out "$OUT/control"` or use `"$OUT/candidate"` for the experimental checkout.

| Export | Commit | Active CPython allocator |
| --- | --- | --- |
| control | a657b831986ccf2fda65b5d16ec9701db3c69b9c | malloc |
| candidate | 359093fc05d754b04d2690a4bb95d05a176d4fbb | mimalloc |

The exporter verifies the pinned Pyodide 314.0.7 hashes. Both arms use the same CPython 3.14.2 binary. The candidate passes `env: {PYTHONMALLOC: 'mimalloc'}` at interpreter startup. No third-party library rebuild is required. Check the exact exported bytes with `python3 -B "$e/builds.py" "$OUT"`. The HTML worker hash, worker script, build identity and associated manifest are the only differences.

Serve each export in a separate terminal, e.g. `python3 -m http.server 18681 --bind 127.0.0.1 --directory "$OUT/control"` and port 18682 for the candidate. The measured runs used a loopback Node file server with standard MIME types. Keep the server and host environment identical across arms. Run fresh experiments from a disposable copy of the evidence checkout with an empty raw directory. The drivers write samples relative to this checkout.

```sh
set -eu
e=docs/benchmarks/observer-pyodide-runtime
A=http://127.0.0.1:18681/
B=http://127.0.0.1:18682/
sh "$e/preflight.sh" "$BASE" "$A" "$B"
sh "$e/bench.sh" "$BASE" "$A" "$B"
sh "$e/recovery.sh" "$BASE" "$A" "$B"
n=20
if test -e "$e/raw/confirm.json" && python3 -c 'import json,sys;sys.exit(not json.load(open(sys.argv[1]))["passed"])' "$e/raw/confirm.json"; then
  n=100
fi
sh "$e/memory.sh" "$BASE" "$A" "$B" "$OUT/other.json" "$n"
python3 -B "$e/analyze.py"
```

## Measurement boundaries

- The preflight hook reads CPython's active allocator via its exported function at boot, after loading, and after the fifth public turn. It records the Pyodide linear-memory buffer capacity. A separate game session inside that worker produces ordered decision receipts for the same five turns. The browser's own live run also supplies the canonical reconstructed view, save and RNG for each turn. Instrumented clocks are excluded from latency acceptance.
- The two complete five-turn timing blocks use the existing `compare-supply-windows.mjs`. Each window includes five consecutive commands, each measured through render. Every timing view and save is compared to preflight. The July gate uses `measure-saved-turn.mjs` with a restore before each command. Cold startup and loading are outside that interval. The separate diagnostic readiness figures include worker interception.
- Both recovery modes use `smoke-supply-view.mjs` to inject invalid employee references, stale catalogs and unsupported reply versions. Each committed order can trigger a single full state read. The script also reloads a compact save with a fresh worker and verifies continuation. Touch tests emulate a mobile device in Chromium.
- The memory run uses `measure-supply-memory.mjs` and a generated year 184 exceptional-winter campaign for switching away and back. It samples aggregate browser RSS approximately every 200 ms during commands, records separate V8 heaps and WASM capacity, checks transferred buffers, performs three reloads, and verifies the restored checksum. Aggregate RSS can include shared pages multiple times. WASM capacity is the addressable buffer size and can exceed resident memory. The shorter run on a rejected timing candidate is diagnostic only.
