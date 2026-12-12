# Stage 4.7 reproduction

## Recalculate the archived result

Run from the evidence checkout with assertions enabled and Python 3.11 or newer. The source comparison and component probes use the Git identities in [builds.json](builds.json), so both commits must be available.

```sh
e=docs/benchmarks/observer-offer-assembly
(cd "$e" && shasum -a 256 -c SHA256SUMS)
python3 -B "$e/verify.py" --profile | diff - "$e/profiles.json"
python3 -B "$e/verify.py" | diff - "$e/results.json"
python3 -B "$e/differential.py" | diff - "$e/differential.json"
```

The first two comparisons use the original Stage 4.4 decision functions with the raw directory redirected here. Baseline decisions and browser views also have to match the retained Stage 4.6 receipts. The synthetic comparison loads the exact cache, demand and page builder code at both commits. It compares batches of newly priced sources, ordered offers, rejection counts and order, and reuse counters. The 1,024 synthetic pages are distinct from the real game traces. A fixed seed varies source membership, supply, demand dates, book thresholds, order outcomes, active reservations and reverse-route blocks.

Run the focused backend suites from the candidate checkout with the native reference built. Set EVIDENCE to the absolute archive checkout path.

```sh
bash "$EVIDENCE/docs/benchmarks/observer-offer-assembly/local-tests.sh"
```

## Fresh browser runs

Use clean revisions A and B from builds.json, a new absolute OUT directory, and a scratch checkout of the evidence with the raw directory initially empty. Preserve the archive. BASE contains the four private checkpoints with [these SHA-256 values](../observer-negative-lane-optimization/identity.json). The input files are 735.json and inputs/{000,180,720}.json.

Reproduce the [Stage 4.4 environment](../observer-allocations/REPRODUCE.md) including the two diagnostic modules. Use Node 23.7.0, Playwright from tools/browser-tests, Chromium 156.0.8078.4, and Python 3.14.2. On the test host Pyodide uses its original CPython and Rust/WASM binaries. For each ARM (A or B) run the following in the corresponding checkout with NAME set to control or candidate.

```sh
RUSTUP_TOOLCHAIN=1.93.0 python3 -B game/build_web.py --out "$OUT/site-$ARM" > "$OUT/$NAME.json"
```

Run the following from the scratch evidence checkout.

```sh
e=docs/benchmarks/observer-offer-assembly
prev=docs/benchmarks/observer-allocations
mkdir -p "$e/raw"
cp build/alloc-44/sites.so "$OUT/sites.so"
python3 -B "$prev/builds.py" "$OUT" > "$e/builds.json"
node docs/benchmarks/observer-pymalloc/serve.cjs "$OUT/site-A" 18721 &
node docs/benchmarks/observer-pymalloc/serve.cjs "$OUT/site-B" 18722 &
a=http://127.0.0.1:18721/
b=http://127.0.0.1:18722/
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

- The work probe wraps functions in a disposable browser worker. Each page records the number of sources and a list giving fresh source counts per city in target order. A zero-length list means no city targets. In the original loop the lane read count equals the sum of fresh and reused pairs. The candidate counts source visits inside blocks, including misses, and skips the lane scan entirely on an empty cache. The counter-update figure counts bulk updates at page level. Rejection reasons still have to be accumulated inside blocks and for fresh offers.
- isolate.py uses three more control workers. Each has exactly one component changed for call counts on the same five July turns. The first loads the candidate recovery function, the second adds the key descriptor, the third replaces the offer cache and candidate assembly. verify.py checks each worker against the control's save, RNG and page shape. The separate worker measurements cannot determine individual latency savings.
- Phases, owners, functions and offers use separate instrumented commands. Their scopes overlap. Some diagnostic workers overlapped local checks. Only the uninstrumented combined build enters the timing gates.
- counts records CPython allocation requests including resizes. sites records the busiest 100 Python instruction sites. Requested bytes count repeated requests for the same memory. Live memory is checked separately by the browser memory runner.
- Desktop and emulated-touch probes cover compact save restoration, worker restart and three corrupt/stale response cases. A 20-turn memory diagnostic on a rejected timing candidate cannot establish the 100-turn retention criterion.

## Long campaigns

After browser measurement, run the following from each checkout, with ARM set as above. The two executions use the same Rust backend, catalogs and Python version.

```sh
sh "$EVIDENCE/docs/benchmarks/observer-allocations/campaigns.sh" "$BASE/inputs/000.json" "$OUT/years-$ARM"
```

From the evidence checkout run the comparison below. Each scenario has one compressed copy of its two byte-identical streams.

```sh
python3 -B docs/benchmarks/observer-allocations/check_campaigns.py "$OUT/years-A" "$OUT/years-B" | diff - docs/benchmarks/observer-offer-assembly/campaigns.json
```
