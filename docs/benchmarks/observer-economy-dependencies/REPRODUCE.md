# Reproduce Stage 5.6

[Study](../../observer-economy-dependencies.md) · [Protocol](protocol.md) · [Builds](revisions.json) · [Work and parity](parity.json) · [Timing](results.json)

## Public verification

Use a full Git clone at the evidence revision with Python 3.11 or newer and assertions enabled. Run from the repository root. This section works without the private game saves.

~~~sh
e=docs/benchmarks/observer-economy-dependencies
(cd "$e" && shasum -a 256 -c SHA256SUMS)
python3 -B "$e/test_schedule.py"
python3 -B "$e/checks.py"
python3 -B "$e/study.py" parity | diff - "$e/parity.json"
python3 -B "$e/schedule.py" | diff - "$e/results.json"
~~~

The checker compares the two complete sets of browser receipts to the Stage 5.4 control. It verifies each offer group in order, each supply page and AI digest, RNG state and draws, all five views per checkpoint, every economic plan against an independent uncached read and the recovery cases. Native campaign digests refer to the identical archived streams under ../observer-physical. The CI records include links to individual jobs. The published files contain hashes and measurements. To re-execute the simulations, the original inputs are required.

## New run

Use a disposable copy of the evidence checkout and preserve its original raw directory. The measured machine was a 10-core M1 Pro with 32 GiB RAM. Use Python 3.13.16 for exporting, Rust 1.93.0 with rustfmt and wasm32-unknown-unknown, Node 23.7.0, the tools/web-runtime and tools/browser-tests lockfiles, Playwright 1.64.1, Chromium 156.0.8078.4 and Pyodide 314.0.7. Set PYTHON to the absolute path to native Python 3.14.2. Set BASE to the absolute path of the original external directory containing 735.json and inputs/000.json, inputs/180.json and inputs/720.json. The [input identifiers](../observer-negative-lane-optimization/identity.json) pin the saves.

~~~sh
set -eu
e=docs/benchmarks/observer-economy-dependencies
prior=docs/benchmarks/observer-supply-isolation
root=$PWD
out=$(mktemp -d)
export PYTHON
mv "$e/raw" "$out/published"
mkdir "$e/raw"
export PYTHONHASHSEED=0
for arm in A B; do
  rev=$(python3 -B -c 'import json,sys;print(json.load(open(sys.argv[1]))["builds"][sys.argv[2]])' "$e/revisions.json" "$arm")
  bash "$prior/prepare.sh" "$out" "$arm" "$rev"
  (cd "$out/$arm" && sh "$root/docs/benchmarks/observer-allocations/campaigns.sh" "$BASE/inputs/000.json" "$out/years-$arm")
  (cd "$out/$arm" && PYTHONPATH=source PYTHONHASHSEED=0 "$PYTHON" -B "$root/$e/profile_plans.py" "$BASE" 5) > "$e/raw/plans-$arm.json"
done
python3 -B "$e/study.py" exports "$out" | diff - "$e/exports.json"
python3 -B "$e/study.py" campaigns "$out" | diff - "$e/campaigns.json"
(cd "$out/B" && bash "$root/$e/local.sh")
~~~

The native probe wraps economic planning and direct budget reads in cProfile. Use calls for work comparisons. Cumulative function times overlap and native probes can run during other correctness checks. Keep them separate from browser latency. The native campaign comparison requires the exact original save. The opening control starts from the archived scenario options.

~~~sh
port=18860
for arm in A B; do
  node docs/benchmarks/observer-pymalloc/serve.cjs "$out/site-$arm" "$port" &
  echo "$!" > "$out/server-$arm.pid"
  port=$((port+1))
done
port=18860
for arm in A B; do
  bash "$e/replay.sh" "$BASE" "$arm" "http://127.0.0.1:$port/"
  port=$((port+1))
done
(cd "$out/B" && PYTHONPATH=source PYTHONHASHSEED=0 "$PYTHON" -B "$root/$e/shadow.py" "$BASE") > "$out/shadow.json"
diff "$out/shadow.json" "$e/shadow.json"
cp "$out/shadow.json" "$e/shadow.json"
python3 -B "$e/study.py" parity | diff - "$e/parity.json"
~~~

The shadow command reprices each faction at the same point in the turn, disabling both the phase dictionary and caller memos for the comparison. It checks values and representation including dictionary order. Every plan also has to match the corresponding A digest in order. Receipts include economic rows selected for numerical preparation. Counts at that boundary can include hits in lower-level caches.

## Full browser timing

Only proceed after the correctness checks pass. Keep both loopback servers running and wait for the host to become quiet. Do not run profiling, tests, builds or campaigns during timing. The driver uses the previous macOS measurement functions and the unchanged production browser command. All samples are saved in launch order, including all telemetry failures. A fresh run writes its own results.

~~~sh
python3 -B "$e/measure.py" "$out" "$BASE" 18860
python3 -B "$e/schedule.py" | diff - "$e/results.json"
~~~

Only if latency_passed is true, run the memory trial.

~~~sh
sh "$e/memory.sh" "$BASE" http://127.0.0.1:18860/ http://127.0.0.1:18861/ "$out/other.json"
python3 -B "$e/memcheck.py" > "$e/memory.json"
~~~

## Selection and runtime verification

The single schedule records all attempts. The [protocol](protocol.md) defines the initial, load-matched and quiet subsets and the stop rule. Keep every complete pair in the original order. If the minimum quiet sample is missing, the decision retains A. The stricter follow-up July and memory trials run only after their prerequisites pass.

The final source check uses the commit in retained.json, built with GITHUB_SHA set to that commit and game/build_web.py --output "$out/site-final". Run python3 -B "$e/chosen.py" "$out" to compare every file to the selected arm. Only the build and engine identity records may change. Stop both loopback servers using their recorded PIDs after testing.

## CI test inventory

The initial candidate exported as B predates its test inventory entry. The original full workflow rejected that unregistered test. [Inventory correction](inventory.json) records the failure and the direct child commit used for the corrected full run. The verifier checks that the two commits differ only by this single test registration. To exercise the CI inventory manually, use the corrected revision and list the six shards for each backend.

~~~sh
for backend in python rust; do
  for shard in 1 2 3 4 5 6; do
    MARCH_CORE_BACKEND=$backend python3 -B tools/ci/run_campaign_tests.py --shards 6 --shard "$shard" --list-only
  done
done
~~~
