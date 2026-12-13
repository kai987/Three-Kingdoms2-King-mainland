# Verify Stage 5.7

[Study](../../observer-integrated-planning.md) · [Frozen protocol](protocol.md) · [Source and input identities](revisions.json) · [Raw browser receipts](raw/) · [Timing](results.json)

## Public verification

Use a full Git clone at the evidence commit, Python 3.11 or newer with assertions enabled, and the repository root as the working directory. The checks below do not need private saves or a network connection.

~~~sh
set -eu
e=docs/benchmarks/observer-integrated-planning
(cd "$e" && shasum -a 256 -c SHA256SUMS)
python3 -B "$e/test_blocks.py"
python3 -B "$e/audit57.py"
python3 -B "$e/experiment.py" workers | diff - "$e/parity.json"
python3 -B "$e/attribution.py" | diff - "$e/attribution.json"
python3 -B "$e/experiment.py" memory | diff - "$e/memory.json"
python3 -B "$e/blocks.py" | diff - "$e/results.json"
python3 -B "$e/coverage57.py" | diff - "$e/coverage.json"
python3 -B "$e/tables.py"
~~~

The verifier compares the implementation commits and the archived campaign streams. It checks full ordered browser receipts against the previous control, verifies the shadow economic calculations and scalar supply probes, rebuilds session and memory distributions, and checks the selected build against the retained commit. The CI JSON files link to individual workflow jobs. Replaying the game itself requires the original local inputs.

## Rebuilding and replaying

Use a disposable checkout. Keep a copy of the published results. The study ran on a 10-core M1 Pro, macOS, Python 3.13.16 for exports, Python 3.14.2 for simulations, Rust 1.93.0 with rustfmt and wasm32-unknown-unknown, Node 23.7.0, Chromium 156.0.8078.4 and Pyodide 314.0.7. Install the locked dependencies for tools/web-runtime and tools/browser-tests and the matching Playwright browser. Set PYTHON to the absolute path of the simulation interpreter and BASE to the directory containing 735.json and inputs/000.json, inputs/180.json, inputs/720.json. See [input hashes](../observer-negative-lane-optimization/identity.json).

~~~sh
set -eu
export PYTHON
root=$PWD
p=docs/benchmarks
e=$p/observer-integrated-planning
out=$(mktemp -d)
mv "$e/raw" "$out/published"
mkdir "$e/raw"
for arm in A B C D; do
  rev=$(python3 -B -c 'import json,sys;print(json.load(open(sys.argv[1]))["builds"][sys.argv[2]])' "$e/revisions.json" "$arm")
  bash "$p/observer-supply-isolation/prepare.sh" "$out" "$arm" "$rev"
  (cd "$out/$arm"
   export PYTHONPATH=source PYTHONHASHSEED=0
   sh "$root/$p/observer-allocations/campaigns.sh" "$BASE/inputs/000.json" "$out/years-$arm"
   "$PYTHON" -B "$root/$p/observer-economy-dependencies/profile_plans.py" "$BASE" 5 > "$root/$e/raw/plans-$arm.json"
   "$PYTHON" -B "$root/$e/overlap.py" "$BASE/735.json" > "$root/$e/raw/overlap-$arm.json")
done
(cd "$out/D"
 export PYTHONPATH=source PYTHONHASHSEED=0
 bash "$root/$p/observer-economy-dependencies/local.sh"
 "$PYTHON" -B "$root/$p/observer-economy-dependencies/shadow.py" "$BASE" > "$root/$e/shadow.json"
 "$PYTHON" -B "$root/$p/observer-supply-allocation/recheck.py" "$BASE" > "$root/$e/differential.json")
python3 -B "$e/experiment.py" exports "$out" | diff - "$e/exports.json"
python3 -B "$e/experiment.py" campaigns "$out" | diff - "$e/campaigns.json"
port=18870
for arm in A B C D; do
  node "$p/observer-pymalloc/serve.cjs" "$out/site-$arm" "$port" &
  echo "$!" > "$out/server-$arm.pid"
  port=$((port+1))
done
port=18870
for arm in A B C D; do
  bash "$e/replay.sh" "$BASE" "$arm" "http://127.0.0.1:$port/"
  port=$((port+1))
done
python3 -B "$e/experiment.py" workers | diff - "$e/parity.json"
~~~

The Stage 5.6 shadow tool forces a fresh economic plan on each live decision, comparing the result with D and the earlier A digest. The Stage 5.5 supply tool checks routed, dated and scalar calculations against the same live inputs. The native overlap probe counts identical keys that missed both seasonal caches during a command. It runs in its own process, with no timing role.

## Browser diagnostics and measurement

Keep the four static servers running. Use a quiet host and stop other development jobs. Run each phase separately. Each diagnostic worker loads the July input and observes five consecutive turns, comparing saves, RNG and canonical views with the exact replay. The probes add overhead. They record Python function times, calls and generator resumes, cache events, forecast rows by caller, garbage collection, WASM heap size, buffer bytes, encode, copy, kernel and decode times. Inclusive timers and overlapping GC intervals must not be added to the phase totals. Forecast preparation counts include lower-level cache hits. The JS copy timer includes buffer allocation. It excludes freeing and Python serialization. The profiler does not identify all transient allocations.

~~~sh
bash "$e/diagnostic.sh" "$BASE/735.json"
python3 -B "$e/attribution.py" > "$e/attribution.json"
bash "$e/memory.sh" "$BASE" "$out/other.json"
python3 -B "$e/experiment.py" memory > "$e/memory.json"
python3 -B "$e/driver.py" "$out" "$BASE" 18870
python3 -B "$e/blocks.py" | diff - "$e/results.json"
~~~

The serial driver reuses the Stage 5.6 macOS sampler, the unchanged measure-saved-turn.mjs command and Stage 5.4 five-turn window harness. It reads each full session output, records host counters outside the worker and verifies checksums even on excluded attempts. Timing results vary by host. The main effect of each component in isolation is B minus A or C minus A. The interaction is D minus B minus C plus A on each block's medians. A positive interaction means the combined saving was smaller than the sum of both individual savings.

### Diagnostic completion in this study

The first block exhausted the allowed attempts. The [documented coverage procedure](diagnostic-coverage.md) pins its first 20 records. Original data are in raw/sessions.jsonl, while raw/supplement-1.jsonl contains only the two missing blocks. Running coverage57.py without arguments verifies those frozen files. Its acquisition mode is specific to this run. Do not apply the old digest or merge old block results into a new study. The eligibility decision always comes from results.json. The independent confirmation did not run. For this study the control A was retained.

For the recorded selection, build the technical commit in retained.json by setting GITHUB_SHA to that commit and exporting to "$out/site-final" with game/build_web.py from that revision. Run python3 -B "$e/retained57.py" "$out" to verify that only the two build identity files changed from the selected arm. Stop your loopback servers after testing.
