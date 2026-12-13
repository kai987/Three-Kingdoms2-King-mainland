# Replaying Stage 5.3

[Study and decision](../../observer-supply-batches.md) · [Precommitted protocol](protocol.md) · [Build identities](builds.json)

## Verify the published measurements

Run from the repository root at the evidence revision with full Git history and Python 3.11 or newer. Leave assertions enabled. These checks need no private saves.

```sh
e=docs/benchmarks/observer-supply-batches
(cd "$e" && shasum -a 256 -c SHA256SUMS)
python3 -B "$e/checks.py"
python3 -B "$e/verify.py" | diff - "$e/results.json"
```

The verifier checks the four pinned inputs, the AI receipts and all browser views against the archived control, phase trace checksums and RNG, identical planning coverage, strategic work counts, the ordered sessions and all timed outputs. It also checks the campaign hashes against the earlier published, byte-identical streams. The two fresh campaign outputs were compared directly before referencing those streams. The offline CI check verifies the saved job lists and revision identities. Use the linked Actions runs for GitHub's job logs.

## Try the actual prototype

Use a fresh output name outside the checkout. With the pinned Pyodide dependency already installed, the following builds both static sites from Git without checking out a different revision. Install the dependency with `npm ci --prefix tools/web-runtime --ignore-scripts` if needed. The measured exports used Python 3.13.16 for the static build, Node 23.7.0, Playwright 1.64.1, Chromium 156.0.8078.4 and Pyodide 314.0.7. The Python interpreter inside the worker and the native campaign interpreter were 3.14.2. Use Rust 1.93.0 with rustfmt and the wasm32-unknown-unknown target to compile from source.

```sh
e=docs/benchmarks/observer-supply-batches
OUT="$(mktemp -d)/pair"
python3 -B "$e/export.py" "$OUT"
python3 -B "$e/builds.py" "$OUT" | diff - "$e/builds.json"
node docs/benchmarks/observer-pymalloc/serve.cjs "$OUT/site-B" 18793
```

Open http://127.0.0.1:18793/ to use B. Stop the local server with Ctrl+C. The pinned commits carry the exact WASM and manifest. The script checks each file against its index and each export against the measured identities. [The restored runtime](retained.json) was checked against the control using `python3 -B "$e/retained.py" "$OUT/site-A" "$RETAINED_SITE"` with the exported technical revision. The pinned builds remain available from the earlier commits.

The browser and campaign builds use 17706b2cbd4d328a5786a067017c4d844dbce339. Commit 20cecb71abb178fd0928b064dcc8ae3519ec4a37 changes only the granary test double to accept and check the optional batch parameter. It is the revision for the successful local checks and candidate CI. [Initial Python failure](initial-python-failure.txt) records the preceding exception.

## Fresh comparisons

A full rerun requires the original external files. BASE must be an absolute directory with 735.json and inputs/{000,180,720}.json matching the [input digests](../observer-negative-lane-optimization/identity.json). The published evidence contains no private save. Use a separate disposable Git checkout of the evidence tree, preserving the original study. Install tools/browser-tests from its lockfile and install Chromium. Run the commands from the repository root. Set PYTHON to an absolute path to the native Python 3.14.2 executable. Set BASE and OUT as above.

To run the focused local tests, extract the candidate revision into an empty scratch directory and run the archived local script from there. Exported static sites already include the measured code.

```sh
e=docs/benchmarks/observer-supply-batches
ROOT="$PWD"
export PYTHON
mkdir "$OUT/integrated"
git archive 20cecb71abb178fd0928b064dcc8ae3519ec4a37 | tar -xf - -C "$OUT/integrated"
(cd "$OUT/integrated" && bash "$ROOT/$e/local.sh")
bash "$e/prepare-native.sh" "$OUT"
(cd "$OUT/B" && PYTHONPATH=source "$PYTHON" -B "$ROOT/$e/differential.py" "$BASE") | diff - "$e/differential.json"
sh "$e/campaigns.sh" "$OUT" "$BASE/inputs/000.json" | diff - "$e/campaigns.json"
```

The two native processes read the same unmodified catalog data, configuration and tools. Each uses its own compiled library. Keep the campaign checks and local test suites outside the browser timing interval.

In the disposable evidence copy, keep the old output out of the new raw directory. The new measurements will replace summary files in this copy only. Launch the two loopback servers, then run the probes and timing in sequence.

```sh
mv "$e/raw" "$OUT/published-raw"
mkdir "$e/raw"
node docs/benchmarks/observer-pymalloc/serve.cjs "$OUT/site-A" 18791 &
pid_a=$!
node docs/benchmarks/observer-pymalloc/serve.cjs "$OUT/site-B" 18793 &
pid_b=$!
trap 'kill "$pid_a" "$pid_b"' EXIT
a=http://127.0.0.1:18791/
b=http://127.0.0.1:18793/
sh "$e/replay.sh" "$BASE" A "$a" receipts
sh "$e/replay.sh" "$BASE" B "$b" receipts
sh "$e/phases.sh" "$BASE" A "$a"
sh "$e/phases.sh" "$BASE" B "$b"
sh "$e/work.sh" "$BASE" A "$a"
sh "$e/work.sh" "$BASE" B "$b"
sh "$e/benchmark.sh" "$BASE" "$a" "$b"
# Continue only when the new results report latency_passed as true.
if python3 -B -c 'import json,sys;sys.exit(0 if json.load(open(sys.argv[1]))["latency_passed"] else 1)' "$e/results.json"; then
    sh "$e/memory.sh" "$BASE" "$a" "$b" "$OUT/other.json"
    python3 -B "$e/memory.py" > "$e/memory.json"
fi
```

A timing run is intentionally single-use. A different machine or a change in host load can change the latency decision. Retain each complete run separately. The timing scripts use the unchanged public observer command. No instrumentation runs inside a timed session.

## What is measured

[work.py](work.py) counts calls during new city supply quotations in disposable workers. Small groups have one or two source cities. Wide groups have at least three. Each row in the group list records width, demand count, offer counts by channel, and a SHA-256 digest of the ordered fresh candidate representations. These include the quote bodies. Empty lists keep the digest of an empty stream. Width times demand count describes the scope, including rejected or excluded pairs. It does not count executable shipments. Distinct keys are counted within each group and summed. An object or input seen again in a later group is counted again.

[batches.py](batches.py) times the generator separately on three fresh July runs per build. This excludes time spent consuming yielded values. Each diagnostic must reproduce the corresponding input group shape, total fresh offers, save checksum and RNG. Median component times need not sum to the median total.

[differential.py](differential.py) runs the actual four save sequences against the local Rust library through the worker-style JSON bridge. It independently compares the batched outcomes with the original single-route math, including individual forecast fields, cargo sizing, escort food and physical limits. These checks are isolated from timed sessions.

Each phase trace covers five commands. The independent owner trace covers the July command. Timings from these instrumented workers are descriptive. Never add inclusive times to exclusive times or use a profiled run as a latency sample.

The legacy screen result in each raw folder uses the shared comparison tool. [verify.py](verify.py) also applies the stricter July median limit and P95 condition in this study. Only a qualifying July screen starts confirmation. The pooled median uses all restores. The paired wins use the median of each three-restore session. Five-command windows also check every save and view. All restore times include worker processing, transfers and UI application. The input restore and checksum calculation are outside the timer.

## Conditional memory test (not reached)

This step describes how a qualifying comparison would be run. The auxiliary file for the scenario switch comes from the public cold opening configuration. Use an unused path. The memory script verifies the digest, starts a fresh Chromium per arm and runs A first. There are 100 complete observer turns per build. The memory probe polls process RSS while each command is outstanding, captures JS and worker memory, restores a compact save three times, changes scenarios and returns to the compact save. The last checksum must match both the pre-reload save and the other arm.

The development limit compares sampled aggregate peak RSS during commands and the highest observed Pyodide capacity. The memory verifier also reports the maximum including startup, scenario switches and reloads. Aggregate RSS includes shared pages and depends on launch order. These two runs cannot isolate the effect of individual caches.
