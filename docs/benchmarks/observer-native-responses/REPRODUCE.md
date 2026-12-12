# Stage 4.0 verification

Use the Python 3.14.2 interpreter, the pinned Playwright installation under `tools/browser-tests`, and Chromium 156.0.8078.4 on the same host. The two archives need only game, source and the existing campaign receipt tools. The four original save inputs remain external. Point BASE at the directory containing `inputs/000.json`, `inputs/180.json`, `inputs/720.json`, and `735.json`. Their SHA-256 values are pinned in [the checked baseline](../observer-negative-lane-optimization/identity.json).

## Recompute submitted results

From the repository root, use the evidence directory as committed. The analyzer checks ordered offer, alternative, failure, command, RNG and save receipts. It compares the rendered view hashes for the same revision on each independent browser, recomputes the window medians and reruns the original gate calculator over the scheduled samples.

```sh
e=docs/benchmarks/observer-native-responses
(cd "$e" && shasum -a 256 -c SHA256SUMS)
python3 -B "$e/analyze.py" | diff - "$e/results.json"
```

## Reproduce with fresh inputs

Use an expendable scratch directory. Set PY to the absolute path of the Python interpreter. The two local server processes should have matching environments. The scripts run one at a time and always close their loopback servers. A fresh output directory protects the submitted timings.

```sh
set -eu
e=docs/benchmarks/observer-native-responses
scratch=$(mktemp -d)
mkdir "$scratch/control" "$scratch/candidate"
git archive 790b47442ff0af98285e394538da70aa1c8b60fb game source tools/campaign-checkpoints | tar -xf - -C "$scratch/control"
git archive a04367fa8b34f22622070229fdabd42b7ed80f1e game source tools/campaign-checkpoints | tar -xf - -C "$scratch/candidate"
mkdir -p "$scratch/candidate/$e/raw"
cp "$e/"*.py "$e/local.mjs" "$scratch/candidate/$e/"
cp -R docs/benchmarks/observer-prepared-cargo-evaluation docs/benchmarks/observer-negative-lane-optimization "$scratch/candidate/docs/benchmarks/"
ln -s "$PWD/tools/browser-tests" "$scratch/candidate/tools/browser-tests"
cd "$scratch/candidate"
export MARCH_CORE_BACKEND=python PYTHONHASHSEED=0
(cd "$scratch/control" && "$PY" -B "$scratch/candidate/$e/receipts.py" "$BASE") > "$e/raw/orders-A.json"
"$PY" -B "$e/receipts.py" "$BASE" > "$e/raw/orders-B.json"
cmp "$e/raw/orders-A.json" "$e/raw/orders-B.json"
for device in desktop touch; do
  node "$e/local.mjs" "$PY" . "$BASE/735.json" "$device" "$e/raw/$device.json"
done
"$PY" -B "$e/run.py" "$scratch/control" "$BASE"
(cd "$scratch/control" && "$PY" -B "$scratch/candidate/$e/server_cost.py" "$BASE/735.json" A) > "$e/raw/server-A.json"
"$PY" -B "$e/server_cost.py" "$BASE/735.json" B > "$e/raw/server-B.json"
"$PY" -B "$e/analyze.py" > "$e/results.json"
```

The extra receipt check wraps the candidate replay in the same encoding context used during an HTTP command. It should produce the exact control receipt bytes.

```sh
PYTHONPATH=source "$PY" -B - "$e/receipts.py" "$BASE" > "$scratch/encoded-orders.json" <<'PY'
from remake.view_transport import encoding_response
import runpy, sys
sys.argv=sys.argv[1:]
with encoding_response():
    runpy.run_path(sys.argv[0],run_name='__main__')
PY
cmp "$scratch/encoded-orders.json" "$e/raw/orders-A.json"
```

## Reading the diagnostics

The `details` sessions wrap fetch, Response.json, hydration and render. Transfer is resource timing from response start to response end and can overlap fetch and body consumption. The separate `server_cost` process times the server's pack, json.dumps and gzip.compress calls on three independent restores. JSON timing excludes the final UTF-8 encode. Neither set of probes enters the acceptance samples. Window sessions run five consecutive public commands after one load. Gate sessions restore before each of three separately timed commands. The measured interval ends after the public command resolves, before canonical hashing and save export.

Worker and HTTP clients share the existing decoder. A new local observer game or a loaded observer save primes the cache. Recovery fixtures simulate a cleared cache and invalid JSON after the actual server committed. Both require one POST and exactly one full state read. Browser memory samples use performance.memory (approximate, potentially quantized) and server resident memory sampled after each turn. They measure growth over a running sequence and can miss transient peaks.

## Additional checks

From the measured technical checkout after installing the local native library and pinned web dependencies, run the following focused suites.

```sh
for backend in python rust; do
  PYTHONPATH=source:tests MARCH_CORE_BACKEND="$backend" "$PY" -B -m unittest -v test_remake_http_server test_remake_view_transport test_remake_browser_runtime
done
node --test tests/test_remake_view_cache.cjs tests/test_remake_browser_client.cjs tests/test_remake_browser_boot.cjs
RUSTUP_TOOLCHAIN=1.93.0 python3 -B game/build_web.py --out "$scratch/static"
```

Serve the resulting static output on a loopback URL with WASM and module MIME types and set STATIC to that URL. Verify the build commit in `runtime/build.json` and run the separate worker-recovery tests.

```sh
for device in desktop touch; do
  node tools/browser-tests/smoke-supply-view.mjs "$STATIC" "$BASE/735.json" "$device"
done
```

Check each fault for a single command and a single state read, compare the control checksum, and verify the restart checksum equals the native continuation checksum. These runs cover the shared decoder and fallback across both entry points.
