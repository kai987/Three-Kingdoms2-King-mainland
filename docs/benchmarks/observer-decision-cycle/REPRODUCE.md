# Replaying Stage 5.2

[Study and decision](../../observer-decision-cycle.md) · [Precommitted protocol](protocol.md) · [Build identities](builds.json)

## Verify the published measurements

Run from the repository root at the evidence revision with full Git history and Python 3.11 or newer. Leave assertions enabled. These checks need no private saves.

```sh
e=docs/benchmarks/observer-decision-cycle
(cd "$e" && shasum -a 256 -c SHA256SUMS)
python3 -B "$e/checks.py"
python3 -B "$e/verify.py" | diff - "$e/results.json"
python3 -B "$e/memory.py" | diff - "$e/memory.json"
```

The verifier checks the four pinned inputs, the AI receipts and all browser views against the archived control, phase trace checksums and RNG, identical planning coverage, strategic work counts, the ordered sessions and all timed outputs. It also checks the campaign hashes against the earlier published, byte-identical streams. The two fresh campaign outputs were compared directly before referencing those streams. The offline CI check verifies the saved job lists and revision identities. Use the linked Actions runs for GitHub's job logs.

## Try the actual prototype

Use a fresh output name outside the checkout. With the pinned Pyodide dependency already installed, the following builds both static sites from Git without checking out a different revision. Install the dependency with `npm ci --prefix tools/web-runtime --ignore-scripts` if needed. The measured exports used Python 3.13.16 for the static build, Node 23.7.0, Playwright 1.64.1, Chromium 156.0.8078.4 and Pyodide 314.0.7. The Python interpreter inside the worker and the native campaign interpreter were 3.14.2. Use Rust 1.93.0 with rustfmt and the wasm32-unknown-unknown target to compile from source.

```sh
e=docs/benchmarks/observer-decision-cycle
OUT="$(mktemp -d)/pair"
python3 -B "$e/export.py" "$OUT"
python3 -B "$e/builds.py" "$OUT" | diff - "$e/builds.json"
node docs/benchmarks/observer-pymalloc/serve.cjs "$OUT/site-B" 18772
```

Open http://127.0.0.1:18772/ to use B. Stop the local server with Ctrl+C. The pinned commits carry the exact WASM and manifest. The script checks each file against its index and each export against the measured identities. Stage 5.2 retained the measured candidate on the development branch. The evidence commits only add documentation, replay tools and measurements.

## Fresh comparisons

A full rerun requires the original external files. BASE must be an absolute directory with 735.json and inputs/{000,180,720}.json matching the [input digests](../observer-negative-lane-optimization/identity.json). The published evidence contains no private save. Use a separate disposable Git checkout of the evidence tree, preserving the original study. Install tools/browser-tests from its lockfile and install Chromium. Run the commands from the repository root. Set PYTHON to an absolute path to the native Python 3.14.2 executable. Set BASE and OUT as above.

To run the focused local tests, extract the candidate revision into an empty scratch directory and run the archived local script from there. Exported static sites already include the measured code.

```sh
e=docs/benchmarks/observer-decision-cycle
ROOT="$PWD"
export PYTHON
mkdir "$OUT/integrated"
git archive 2f934b06f52afbf52c6ac23a6ea5d6d8f948750c | tar -xf - -C "$OUT/integrated"
(cd "$OUT/integrated" && bash "$ROOT/$e/local.sh")
bash "$e/prepare-native.sh" "$OUT"
sh "$e/campaigns.sh" "$OUT" "$BASE/inputs/000.json" | diff - "$e/campaigns.json"
```

The two native processes read the same unmodified catalog data, configuration and tools. Each uses its own compiled library. Keep the campaign checks and local test suites outside the browser timing interval.

In the disposable evidence copy, keep the old output out of the new raw directory. The new measurements will replace summary files in this copy only. Launch the two loopback servers, then run the probes and timing in sequence.

```sh
mv "$e/raw" "$OUT/published-raw"
mkdir "$e/raw"
node docs/benchmarks/observer-pymalloc/serve.cjs "$OUT/site-A" 18771 &
pid_a=$!
node docs/benchmarks/observer-pymalloc/serve.cjs "$OUT/site-B" 18772 &
pid_b=$!
trap 'kill "$pid_a" "$pid_b"' EXIT
a=http://127.0.0.1:18771/
b=http://127.0.0.1:18772/
sh "$e/replay.sh" "$BASE" A "$a" receipts
sh "$e/replay.sh" "$BASE" B "$b" receipts
sh "$e/phases.sh" "$BASE" A "$a"
sh "$e/phases.sh" "$BASE" B "$b"
sh "$e/work.sh" "$BASE" A "$a"
sh "$e/work.sh" "$BASE" B "$b"
sh "$e/benchmark.sh" "$BASE" "$a" "$b"
# Continue only when the new results report latency_passed as true.
sh "$e/memory.sh" "$BASE" "$a" "$b" "$OUT/other.json"
python3 -B "$e/memory.py" > "$e/memory.json"
```

A timing run is intentionally single-use. A different machine or a change in host load can change the latency decision. Retain each complete run separately. The timing scripts use the unchanged public observer command. No instrumentation runs inside a timed session.

## What is measured

The work counters run only during the strategic AI phase in disposable workers. They count function calls. Distinct staging routes and directed leg descriptions describe inputs, not permission to reuse a result across mutations. The demand key counter measures evaluations of its getter, including the first fill for a cached property. A call that moves into an inline expression no longer appears as a function call.

Each phase trace covers five commands. The independent owner trace covers the July command. Timings from these instrumented workers are descriptive. Never add inclusive times to exclusive times or use a profiled run as a latency sample.

The legacy screen result in each raw folder uses the shared comparison tool. [verify.py](verify.py) also applies the stricter July median limit and P95 condition in this study. Only a qualifying July screen starts confirmation. The pooled median uses all restores. The paired wins use the median of each three-restore session. Five-command windows also check every save and view. All restore times include worker processing, transfers and UI application. The input restore and checksum calculation are outside the timer.

## Memory and reloads

The auxiliary file for the scenario switch comes from the public cold opening configuration. Use an unused path. The memory script verifies the digest, starts a fresh Chromium per arm and runs A first. There are 100 complete observer turns per build. The memory probe polls process RSS while each command is outstanding, captures JS and worker memory, restores a compact save three times, changes scenarios and returns to the compact save. The last checksum must match both the pre-reload save and the other arm.

The development limit compares sampled aggregate peak RSS during commands and the highest observed Pyodide capacity. The memory verifier also reports the maximum including startup, scenario switches and reloads. Aggregate RSS includes shared pages and depends on launch order. These two runs cannot isolate the effect of individual caches.
