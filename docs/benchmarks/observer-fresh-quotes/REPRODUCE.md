# Stage 4.8 reproduction

## Recalculate the archived result

Run from the evidence checkout with assertions enabled and Python 3.11 or newer. The source comparison and component probes use the Git identities in [builds.json](builds.json), so both commits must be available.

```sh
e=docs/benchmarks/observer-fresh-quotes
(cd "$e" && shasum -a 256 -c SHA256SUMS)
python3 -B "$e/verify.py" --profile | diff - "$e/profiles.json"
python3 -B "$e/verify.py" | diff - "$e/results.json"
python3 -B "$e/differential.py" | diff - "$e/differential.json"
python3 -B "$e/physical.py" | diff - "$e/physical.json"
python3 -B "$e/memory-review.py" | diff - "$e/memory-review.json"
```

The first two comparisons use the original Stage 4.4 decision functions with the raw directory redirected here. Baseline decisions and browser views also have to match the retained Stage 4.6 receipts. The synthetic comparison loads the exact cache, demand and page builder code at both commits. It compares batches of newly priced sources, ordered offers, rejection counts and order, and reuse counters. The 1,024 synthetic pages are distinct from the real game traces. A fixed seed varies source membership, supply, demand dates, book thresholds, order outcomes, active reservations and reverse-route blocks.

The physical comparison loads both versions of the travel, projection and cargo functions at their recorded Git commits. For every legal direction in the campaign route catalog, it compares original standalone calculations with scheduled quotes on copied routes. The four monthly observations are synthetic and keep the tick fixed. Each comparison includes a full route, a clipped route, a delayed conservative quote, daily meals, checkpoint cost and net cargo. Seeded loss profiles separately compare daily rolling loss and final remainder, including exhaustion. These tests do not use private campaign saves.

Run the focused backend suites from the candidate checkout with the native reference built. Set EVIDENCE to the absolute archive checkout path.

```sh
bash "$EVIDENCE/docs/benchmarks/observer-fresh-quotes/local-tests.sh"
```

## Fresh browser runs

Use clean revisions A and B from builds.json, a new absolute OUT directory, and a scratch checkout of the evidence with the raw directory initially empty. Preserve the archive. BASE contains the four private checkpoints with [these SHA-256 values](../observer-negative-lane-optimization/identity.json). The input files are 735.json and inputs/{000,180,720}.json.

Reproduce the [Stage 4.4 environment](../observer-allocations/REPRODUCE.md) including the two diagnostic modules. Use Node 23.7.0, Playwright from tools/browser-tests, Chromium 156.0.8078.4, and Python 3.14.2. On the test host Pyodide uses its original CPython and Rust/WASM binaries. For each ARM (A or B) run the following in the corresponding checkout with NAME set to control or candidate.

```sh
RUSTUP_TOOLCHAIN=1.93.0 python3 -B game/build_web.py --out "$OUT/site-$ARM" > "$OUT/$NAME.json"
```

Run the following from the scratch evidence checkout.

```sh
e=docs/benchmarks/observer-fresh-quotes
prev=docs/benchmarks/observer-allocations
mkdir -p "$e/raw"
cp build/alloc-44/sites.so "$OUT/sites.so"
python3 -B "$prev/builds.py" "$OUT" > "$e/builds.json"
node docs/benchmarks/observer-pymalloc/serve.cjs "$OUT/site-A" 18731 &
node docs/benchmarks/observer-pymalloc/serve.cjs "$OUT/site-B" 18732 &
a=http://127.0.0.1:18731/
b=http://127.0.0.1:18732/
for arm in A B; do
    url=$a
    if [ "$arm" = B ]; then url=$b; fi
    sh "$e/diagnostics.sh" "$BASE" "$arm" "$url"
    sh "$e/profile.sh" "$arm" "$url" "$BASE/735.json"
    sh "$e/check-pages.sh" "$arm" "$url" "$BASE"
done
python3 -B "$e/isolate.py" "$a" "$BASE/735.json"
sh "$e/benchmark.sh" "$BASE" "$a" "$b" "$OUT/other.json"
```

Keep all other tests, builds and profilers stopped during latency measurements. Only fresh uninstrumented Chromium commands determine the [timing decision](protocol.txt). Window measurements include five consecutive commands in each of two counterbalanced sessions per build and checkpoint. July restore tests reload the same input before every command in sessions of three. Timing includes simulation through rendering. Loading and subsequent verification are outside the interval. The gate uses nearest-rank P95, which equals the maximum for the 12-observation screen. There are no outcome-dependent extra samples.

## Interpreting work counts

- The work probe counts calls in disposable workers. A registered quote has no object entry yet in the current enumeration. A directed shape includes road ID, direction, duration, embark and water time, and river reaches. Physical request counts include repeated cache lookups. A distinct regional calendar is a combination of climate region, period and horizon. The count across a turn measures overlap. Factors are shared only inside each individual forecast batch.
- The isolated workers use the control export. The unmodified diagnostic control and each of four single-component workers run five commands from the original July input. isolate.py reads candidate function definitions from Git, including decorators. The route and cargo workers replace disjoint definitions in two shared modules. The economy worker installs the forecast and plan helpers. The receipt worker changes the offer pass. Wrappers count comparisons and bulk updates only in these additional probes. An absent counter means zero observed calls. An inlined loss calculation still charges every day. Per-lane rejection counts still go into the final counter.
- verify.py checks the same input, actions, RNG, saves and views across both exports. It compares the individual probes with control saves, RNG and logical operation counts. Original physical function calls may change for route inputs, calendar lookups and cargo helpers. Trip requests, projection intervals, distinct observations, military plans and logical offer counts must match. The command transcript and ordered rejection tests are separate from the worker-level counts.
- Phases, owners, functions and offers use separate instrumented commands. Their scopes overlap. Some diagnostic workers overlapped local checks. Only the uninstrumented combined build enters the timing gates.
- counts records CPython allocation requests including resizes. sites records the busiest 100 Python instruction sites. Requested bytes count repeated requests for the same memory. Live memory is checked separately by the browser memory runner.
- Desktop and emulated-touch probes cover compact save restoration, worker restart and three corrupt/stale response cases. A 20-turn memory diagnostic on a rejected timing candidate cannot establish the 100-turn retention criterion.

## Long campaigns

After browser measurement, run the following from each checkout, with ARM set as above. The two executions use the same Rust backend, catalogs and Python version.

```sh
PYTHON=python3 sh "$EVIDENCE/docs/benchmarks/observer-allocations/campaigns.sh" "$BASE/inputs/000.json" "$OUT/years-$ARM"
```

From the evidence checkout run the comparison below. Each scenario has one compressed copy of its two byte-identical streams.

```sh
python3 -B docs/benchmarks/observer-allocations/check_campaigns.py "$OUT/years-A" "$OUT/years-B" | diff - docs/benchmarks/observer-fresh-quotes/campaigns.json
```

## Offline quote observer

The first full CI run found a stale source-line marker in the historical quote recorder. The fix covers both old inline weather options and the candidate’s prepared tuple of options. All candidate and restored-runtime jobs use the same test registry. To repeat the offline hook checks, run the following on either checked technical revision using the CI Python version.

```sh
python3 -B tools/economy-balance/run_v3055_evidence_tests.py
```

The [memory review](memory-review.json) is descriptive only. The original verification script computes the decision using raw peak RSS and WASM high-water capacity.
