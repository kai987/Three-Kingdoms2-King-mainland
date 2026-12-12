# Replaying Stage 5.0

[Study and decision](../../observer-resident-planning.md) · [Precommitted protocol](protocol.md) · [Build identities](builds.json)

## Verify the published measurements

Run from the repository root at the evidence revision with full Git history and Python 3.11 or newer. Leave assertions enabled. These checks need no private saves.

```sh
e=docs/benchmarks/observer-resident-planning
(cd "$e" && shasum -a 256 -c SHA256SUMS)
python3 -B "$e/checks.py"
python3 -B "$e/verify.py" | diff - "$e/results.json"
python3 -B "$e/july-cost.py" | diff - "$e/july-cost.json"
```

The verifier checks the four pinned inputs, the AI receipts and all browser views against the archived control, resolution and release of every planner, route digests, bridge accounting, the ordered sessions and all timed outputs. It also checks the campaign hashes against the earlier published, byte-identical streams. The two fresh campaign outputs were compared directly before referencing those streams. The offline CI check verifies the saved job lists and revision identities. Use the linked Actions runs for GitHub's job logs.

## Try the actual prototype

Use a fresh output name outside the checkout. With the pinned Pyodide dependency already installed, the following builds both static sites from Git without checking out a different revision. Install the dependency with `npm ci --prefix tools/web-runtime --ignore-scripts` if needed. The measured exports used Python 3.13.16 for the static build, Node 23.7.0, Playwright 1.64.1, Chromium 156.0.8078.4 and Pyodide 314.0.7. The Python interpreter inside the worker and the native campaign interpreter were 3.14.2. Use Rust 1.93.0 with rustfmt and the wasm32-unknown-unknown target to compile from source.

```sh
e=docs/benchmarks/observer-resident-planning
OUT="$(mktemp -d)/pair"
python3 -B "$e/export.py" "$OUT"
python3 -B "$e/builds.py" "$OUT" | diff - "$e/builds.json"
node docs/benchmarks/observer-pymalloc/serve.cjs "$OUT/site-B" 18752
```

Open http://127.0.0.1:18752/ to use B. Stop the local server with Ctrl+C. The pinned commits carry the exact WASM and manifest. The script checks each file against its index and each export against the measured identities. The retained build was also checked with `python3 -B "$e/retained.py" "$OUT/site-A" "$RETAINED_SITE"` using the static export of the exact revision in [retained.json](retained.json).

## Fresh comparisons

A full rerun requires the original external files. BASE must be an absolute directory with 735.json and inputs/{000,180,720}.json matching the [input digests](../observer-negative-lane-optimization/identity.json). The published evidence contains no private save. Use a separate disposable copy of the evidence tree, preserving the original study. Install tools/browser-tests from its lockfile and install Chromium. Run the commands from the repository root. Set PYTHON to an absolute path to the native Python 3.14.2 executable. Set BASE and OUT as above.

To run the focused local tests, extract the candidate revision into an empty scratch directory and run the archived local script from there. Exported static sites already include the measured code.

```sh
e=docs/benchmarks/observer-resident-planning
ROOT="$PWD"
export PYTHON
mkdir "$OUT/integrated"
git archive 5ba3b57589c22246c2f5197ac8c3b363b8f244d4 | tar -xf - -C "$OUT/integrated"
(cd "$OUT/integrated" && bash "$ROOT/$e/local.sh")
bash "$e/prepare-native.sh" "$OUT"
(cd "$OUT/A" && PYTHONPATH=source MARCH_CORE_BACKEND=rust "$PYTHON" -B "$ROOT/$e/preflight.py" \
  "$BASE/735.json" "$BASE/inputs/720.json" "$BASE/inputs/180.json" "$BASE/inputs/000.json") \
  | diff - "$e/preflight.json"
sh "$e/campaigns.sh" "$OUT" "$BASE/inputs/000.json" | diff - "$e/campaigns.json"
```

The two native processes read the same unmodified catalog data, configuration and tools. Each uses its own compiled library. Keep the campaign checks and local test suites outside the browser timing interval.

In the disposable evidence copy, keep the old output out of the new raw directory. The new measurements will replace summary files in this copy only. Launch the two loopback servers, then run the probes and timing in sequence.

```sh
mv "$e/raw" "$OUT/published-raw"
mkdir "$e/raw"
node docs/benchmarks/observer-pymalloc/serve.cjs "$OUT/site-A" 18751 &
pid_a=$!
node docs/benchmarks/observer-pymalloc/serve.cjs "$OUT/site-B" 18752 &
pid_b=$!
trap 'kill "$pid_a" "$pid_b"' EXIT
a=http://127.0.0.1:18751/
b=http://127.0.0.1:18752/
sh "$e/replay.sh" "$BASE" A "$a" receipts
sh "$e/replay.sh" "$BASE" B "$b" receipts
sh "$e/diagnose.sh" "$BASE" "$a" "$b"
sh "$e/benchmark.sh" "$BASE" "$a" "$b"
sh "$e/july-cost.sh" "$BASE" "$a" "$b"
python3 -B "$e/checks.py"
```

A timing run is intentionally single-use. A different machine or a change in host load can change the latency decision. Retain each complete run separately. The original session had a pause between the consecutive commands and the isolated restores. The [load samples](raw/conditions.jsonl) document the interruption. The timing scripts use the unchanged public observer command. No instrumentation runs inside a timed session.

## Units and transfer scope

Each sample in the transfer files covers a real worker command. Paired browser and Pyodide records identify the same synchronous ABI call. Bytes count UTF-8 request and response payloads. No payload bodies or save contents are included. The JSON fields in [results.json](results.json) give individual turns under first and totals over the next five commands including the first under five.

- `routing` counts the dense route forest or the persistent graph calls including teardown. `bridge` covers all operations passing through the AI JSON bridge. `by_op` separates other work such as preparing dated legs.
- `request_ms` includes Python JSON, the Pyodide to JavaScript crossing, JavaScript encoding and buffer handling, WASM processing and Python decoding. `wasm_ms` is the time inside march_call including Rust serialization. `outside_wasm_ms` is the remainder. It includes timing overhead.
- `json_ms` and `abi_ms` measure Python conversion and JavaScript buffer work respectively. `bridge_ms` encloses the JavaScript and WASM calls. These times overlap.
- `inclusive_with_close_ms` covers the native quote method plus the close requests. It includes Python graph construction and path reconstruction. The shared preparation of dated legs occurs upstream. The Python work outside the calls is `route_assembly_ms`. `quote_construction_ms` is nested inside that work.
- `solved` counts an origin once for each graph where it is searched. Each search computes both modes. `origins_reused` counts distinct origins for each subsequent batch which already have search results. `auxiliary_wasm_bytes` records the maximum observed linear-memory capacity of the Rust module. Application resident memory requires a separate measurement.
- The separate three-pair July diagnostic checks that non-timing fields, payload lengths, call sequences, outputs and request identities repeat. Each column median is computed independently. Timer granularity can produce zero durations for small calls.
