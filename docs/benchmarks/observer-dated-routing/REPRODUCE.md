# Replaying Stage 5.1

[Study and decision](../../observer-dated-routing.md) · [Precommitted protocol](protocol.md) · [Build identities](builds.json)

## Verify the published measurements

Run from the repository root at the evidence revision with full Git history and Python 3.11 or newer. Leave assertions enabled. These checks need no private saves.

```sh
e=docs/benchmarks/observer-dated-routing
(cd "$e" && shasum -a 256 -c SHA256SUMS)
python3 -B "$e/checks.py"
python3 -B "$e/verify.py" | diff - "$e/results.json"
python3 -B "$e/july-cost.py" | diff - "$e/july-cost.json"
```

The verifier checks the four pinned inputs, the AI receipts and all browser views against the archived control, the number of dated batches and both route modes, route digests, bridge accounting, the ordered sessions and all timed outputs. It also checks the campaign hashes against the earlier published, byte-identical streams. The two fresh campaign outputs were compared directly before referencing those streams. The offline CI check verifies the saved job lists and revision identities. Use the linked Actions runs for GitHub's job logs.

## Try the actual prototype

Use a fresh output name outside the checkout. With the pinned Pyodide dependency already installed, the following builds both static sites from Git without checking out a different revision. Install the dependency with `npm ci --prefix tools/web-runtime --ignore-scripts` if needed. The measured exports used Python 3.13.16 for the static build, Node 23.7.0, Playwright 1.64.1, Chromium 156.0.8078.4 and Pyodide 314.0.7. The Python interpreter inside the worker and the native campaign interpreter were 3.14.2. Use Rust 1.93.0 with rustfmt and the wasm32-unknown-unknown target to compile from source.

```sh
e=docs/benchmarks/observer-dated-routing
OUT="$(mktemp -d)/pair"
python3 -B "$e/export.py" "$OUT"
python3 -B "$e/builds.py" "$OUT" | diff - "$e/builds.json"
node docs/benchmarks/observer-pymalloc/serve.cjs "$OUT/site-B" 18762
```

Open http://127.0.0.1:18762/ to use B. Stop the local server with Ctrl+C. The pinned commits carry the exact WASM and manifest. The script checks each file against its index and each export against the measured identities. The retained build was also checked with `python3 -B "$e/retained.py" "$OUT/site-A" "$RETAINED_SITE"` using the static export of the exact revision in [retained.json](retained.json).

## Fresh comparisons

A full rerun requires the original external files. BASE must be an absolute directory with 735.json and inputs/{000,180,720}.json matching the [input digests](../observer-negative-lane-optimization/identity.json). The published evidence contains no private save. Use a separate disposable Git checkout of the evidence tree, preserving the original study. Install tools/browser-tests from its lockfile and install Chromium. Run the commands from the repository root. Set PYTHON to an absolute path to the native Python 3.14.2 executable. Set BASE and OUT as above.

To run the focused local tests, extract the candidate revision into an empty scratch directory and run the archived local script from there. Exported static sites already include the measured code.

```sh
e=docs/benchmarks/observer-dated-routing
ROOT="$PWD"
export PYTHON
mkdir "$OUT/integrated"
git archive 041f57dbe66cac2eb8438f17efda4c59685ef430 | tar -xf - -C "$OUT/integrated"
(cd "$OUT/integrated" && bash "$ROOT/$e/local.sh")
bash "$e/prepare-native.sh" "$OUT"
sh "$e/campaigns.sh" "$OUT" "$BASE/inputs/000.json" | diff - "$e/campaigns.json"
```

The two native processes read the same unmodified catalog data, configuration and tools. Each uses its own compiled library. Keep the campaign checks and local test suites outside the browser timing interval.

In the disposable evidence copy, keep the old output out of the new raw directory. The new measurements will replace summary files in this copy only. Launch the two loopback servers, then run the probes and timing in sequence.

```sh
mv "$e/raw" "$OUT/published-raw"
mkdir "$e/raw"
node docs/benchmarks/observer-pymalloc/serve.cjs "$OUT/site-A" 18761 &
pid_a=$!
node docs/benchmarks/observer-pymalloc/serve.cjs "$OUT/site-B" 18762 &
pid_b=$!
trap 'kill "$pid_a" "$pid_b"' EXIT
a=http://127.0.0.1:18761/
b=http://127.0.0.1:18762/
sh "$e/replay.sh" "$BASE" A "$a" receipts
sh "$e/replay.sh" "$BASE" B "$b" receipts
sh "$e/diagnose.sh" "$BASE" "$a" "$b"
sh "$e/benchmark.sh" "$BASE" "$a" "$b"
sh "$e/july-cost.sh" "$BASE" "$a" "$b"
python3 -B "$e/checks.py"
```

A timing run is intentionally single-use. A different machine or a change in host load can change the latency decision. Retain each complete run separately. The timing scripts use the unchanged public observer command. No instrumentation runs inside a timed session.

## Units and transfer scope

Each sample in the transfer files covers a real worker command. In the control, preparation takes place before the native forest method. In the experiment, any winter water preparation takes place within that method. Paired browser and Pyodide records identify the same synchronous ABI call. Bytes count UTF-8 request and response payloads. No payload bodies or save contents are included. The JSON fields in [results.json](results.json) give individual turns under first and totals over the next five commands including the first under five.

- `routing` counts the original leg preparation and dense forest calls or the integrated forest, exact winter water preparation and any subsequent dense extensions. `bridge` covers all operations passing through the AI JSON bridge. `by_op` separates operations, while `by_kind` separates strategic preparation from save validation even when both use the same operation.
- `request_ms` includes Python JSON, the Pyodide to JavaScript crossing, JavaScript encoding and buffer handling, WASM processing and Python decoding. `wasm_ms` is the time inside march_call including Rust serialization. `outside_wasm_ms` is the remainder. It includes timing overhead.
- `json_ms` and `abi_ms` measure Python conversion and JavaScript buffer work respectively. `bridge_ms` encloses the JavaScript and WASM calls. These times overlap.
- `inclusive_quote_ms` is the native quote method plus any strategic preparation request **outside** that method. `route_assembly_ms` subtracts the routing calls once from this figure. `quote_construction_ms` is nested. `all_supply_paths_ms` is the broader time inside the Python supply path entry, including graph construction, access checks and scalar branches. Diagnostic SHA calculation is outside this timer. The probes still have clock and counter overhead.
- `solved` counts sources per graph. Each source search covers both route modes. `prepared_directions` counts two checks per new physical road plus separate strategic preparation checks. It includes forbidden directions. A fresh direction yields a compact ordinary-land record, a complete priced leg or a blocked result. A reused direction keeps its original position. `validation` is the independently observed restore operation outside this path.
- `auxiliary_wasm_bytes` is observed linear memory capacity in the Rust module. It does not measure application RSS.
- The separate three-pair July diagnostic checks that non-timing fields, payload lengths, call sequences, outputs and request identities repeat. Each column median is computed independently. Timer granularity can produce zero durations for small calls.
