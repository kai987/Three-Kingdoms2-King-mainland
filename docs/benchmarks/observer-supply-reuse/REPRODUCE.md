# Stage 4.6 reproduction

## Recalculate the archived result

Run from the evidence checkout with assertions enabled and Python 3.11 or newer. The two source comparisons use the Git identities in [builds.json](builds.json), so both commits must be available.

```sh
e=docs/benchmarks/observer-supply-reuse
(cd "$e" && shasum -a 256 -c SHA256SUMS)
python3 -B "$e/verify.py" --profile | diff - "$e/profiles.json"
python3 -B "$e/verify.py" | diff - "$e/results.json"
python3 -B "$e/seasons.py" | diff - "$e/seasons.json"
```

The first two comparisons use the original Stage 4.4 decision functions with the raw directory redirected here. Baseline decisions and browser views also have to match the retained Stage 4.5 receipts. The seasonal comparison loads both versions of winter_forecast and winter_travel. It compares all projection fields with and without meal collection, every cumulative meal and the recorded digest.

The source-eligibility test runs from candidate checkout B. Set EVIDENCE to the absolute path of the archive checkout. With the native reference available, run the following.

```sh
e="$EVIDENCE/docs/benchmarks/observer-supply-reuse"
PYTHONPATH=source:tests MARCH_CORE_BACKEND=rust python3 -B "$e/eligibility.py" | diff - "$e/eligibility.json"
bash "$e/local-tests.sh"
```

The eligibility test imports the baseline ordinary and regional donor functions and compares their answers to B with equal, synthetic source inputs. It varies the two absence sets, military commitments, personal actions, cooldowns, health, strength, guard requirements and dispatch limits. It compares full selection and rejection results. These 512 configurations and the 3,600 seasonal quotes are deterministic checks separate from natural browser replays.

## Fresh browser runs

Use clean revisions A and B from builds.json, a new absolute OUT directory, and a scratch checkout of the evidence with the raw directory initially empty. Preserve the archive. BASE contains the four private checkpoints with [these SHA-256 values](../observer-negative-lane-optimization/identity.json). The input files are 735.json and inputs/{000,180,720}.json.

Reproduce the [Stage 4.4 environment](../observer-allocations/REPRODUCE.md) including the two diagnostic modules. Use Node 23.7.0, Playwright from tools/browser-tests, Chromium 156.0.8078.4, and Python 3.14.2. On the test host Pyodide uses its original CPython and Rust/WASM binaries. For each ARM (A or B) run the following in the corresponding checkout with NAME set to control or candidate.

```sh
RUSTUP_TOOLCHAIN=1.93.0 python3 -B game/build_web.py --out "$OUT/site-$ARM" > "$OUT/$NAME.json"
```

Run the following from the scratch evidence checkout.

```sh
e=docs/benchmarks/observer-supply-reuse
prev=docs/benchmarks/observer-allocations
mkdir -p "$e/raw"
cp build/alloc-44/sites.so "$OUT/sites.so"
python3 -B "$prev/builds.py" "$OUT" > "$e/builds.json"
node docs/benchmarks/observer-pymalloc/serve.cjs "$OUT/site-A" 18711 &
node docs/benchmarks/observer-pymalloc/serve.cjs "$OUT/site-B" 18712 &
a=http://127.0.0.1:18711/
b=http://127.0.0.1:18712/
for arm in A B; do
    url=$a
    if [ "$arm" = B ]; then url=$b; fi
    sh "$e/diagnostics.sh" "$BASE" "$arm" "$url"
    sh "$e/profile.sh" "$arm" "$url" "$BASE/735.json"
    sh "$e/probe.sh" "$arm" "$url" "$BASE/735.json"
done
sh "$e/benchmark.sh" "$BASE" "$a" "$b" "$OUT/other.json"
```

Keep all other tests, builds and profilers stopped during latency measurements. Only fresh uninstrumented Chromium commands determine the [timing decision](protocol.txt). Window measurements include five consecutive commands in each of two counterbalanced sessions per build and checkpoint. July restore tests reload the same input before every command in sessions of three. Timing includes simulation through rendering. Loading and subsequent verification are outside the interval. The gate uses nearest-rank P95, which equals the maximum for the 12-observation screen. There are no outcome-dependent extra samples.

## Interpreting work counts

- work.py wraps functions inside a disposable browser worker. It reports executed calls and selected distinct argument counts. The memo arrays are hit and miss deltas, in that order. Dictionary and object identities stay inside the worker. Its initial draft wrapped a static method as an instance method, causing a command failure before collecting samples. The corrected probe preserves the static method and validates all captured saves and RNG.
- phases, owners, functions and offers use separate instrumented commands. Their scopes overlap. Some diagnostic workers overlapped local checks. The profiles guide attribution and cannot establish isolated milliseconds saved. The work probe observes each normal rate request and the arguments of the published step. Cache reuse does not remove a route, calendar interval or meal from the simulation.
- counts records CPython allocation requests including resizes. sites records the busiest 100 Python instruction sites. Requested bytes count repeated requests for the same memory. Live memory is checked separately by the browser memory runner.
- Desktop and emulated-touch probes cover compact save restoration, worker restart and three corrupt/stale response cases. A 20-turn memory diagnostic on a rejected timing candidate cannot establish the 100-turn retention criterion.

## Long campaigns

After browser measurement, run the following from each checkout, with ARM set as above. The two executions use the same Rust backend, catalogs and Python version.

```sh
sh "$EVIDENCE/docs/benchmarks/observer-allocations/campaigns.sh" "$BASE/inputs/000.json" "$OUT/years-$ARM"
```

From the evidence checkout run the comparison below. Each scenario has one compressed copy of its two byte-identical streams.

```sh
python3 -B docs/benchmarks/observer-allocations/check_campaigns.py "$OUT/years-A" "$OUT/years-B" | diff - docs/benchmarks/observer-supply-reuse/campaigns.json
```
