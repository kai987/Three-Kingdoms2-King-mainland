# Reproduce Stage 5.5

[Study](../../observer-supply-allocation.md) · [Protocol](protocol.md) · [Builds](revisions.json) · [Work and parity](parity.json) · [Timing](results.json)

## Public verification

Use a full Git clone at the evidence revision with Python 3.11 or newer and assertions enabled. Run from the repository root. This section works without the private game saves.

~~~sh
e=docs/benchmarks/observer-supply-allocation
(cd "$e" && shasum -a 256 -c SHA256SUMS)
python3 -B "$e/test_schedule.py"
python3 -B "$e/checks.py"
python3 -B "$e/study.py" parity | diff - "$e/parity.json"
python3 -B "$e/schedule.py" | diff - "$e/results.json"
~~~

The checker compares the three complete sets of browser receipts to the Stage 5.4 control. It verifies each offer group in order, each supply page and AI digest, RNG state and draws, all five views per checkpoint, the scalar control results and the recovery cases. Native campaign digests refer to the identical archived streams under ../observer-physical. The CI records include links to individual jobs. The published files contain hashes and measurements. To re-execute the simulations, the original inputs are required.

## New run

Use a disposable copy of the evidence checkout and preserve its original raw directory. The measured machine was a 10-core M1 Pro with 32 GiB RAM. Use Python 3.13.16 for exporting, Rust 1.93.0 with rustfmt and wasm32-unknown-unknown, Node 23.7.0, the tools/web-runtime and tools/browser-tests lockfiles, Playwright 1.64.1, Chromium 156.0.8078.4 and Pyodide 314.0.7. Set PYTHON to the absolute path to native Python 3.14.2. Set BASE to the absolute path of the original external directory containing 735.json and inputs/000.json, inputs/180.json and inputs/720.json. The [input identifiers](../observer-negative-lane-optimization/identity.json) pin the saves.

~~~sh
set -eu
e=docs/benchmarks/observer-supply-allocation
prior=docs/benchmarks/observer-supply-isolation
root=$PWD
out=$(mktemp -d)
export PYTHON
mv "$e/raw" "$out/published"
mkdir "$e/raw"
for arm in A R C; do
  rev=$(python3 -B -c 'import json,sys;print(json.load(open(sys.argv[1]))["builds"][sys.argv[2]])' "$e/revisions.json" "$arm")
  bash "$prior/prepare.sh" "$out" "$arm" "$rev"
  (cd "$out/$arm" && sh "$root/docs/benchmarks/observer-allocations/campaigns.sh" "$BASE/inputs/000.json" "$out/years-$arm")
  (cd "$out/$arm" && PYTHONPATH=source "$PYTHON" -B "$root/$e/scout.py" "$BASE") > "$e/raw/scout-$arm.json"
  for mode in fresh warm clear; do
    (cd "$out/$arm" && PYTHONPATH=source "$PYTHON" -B "$root/$e/cache_probe.py" "$BASE" "$mode") > "$e/raw/route-181-$arm-$mode.json"
  done
done
python3 -B "$e/study.py" exports "$out" | diff - "$e/exports.json"
python3 -B "$e/study.py" campaigns "$out" | diff - "$e/campaigns.json"
(cd "$out/C" && bash "$root/docs/benchmarks/observer-supply-batches/local.sh")
~~~

scout.py uses a native profiler only during fresh generator enumeration, pausing it while callers use each yielded item. The counters include small and wide groups. Inclusive times overlap. The native probes run in separate processes from browser timing. cache_probe.py compares turn 181 from a fresh process with the same turn preceded by 736 and 721, then repeats that sequence with just the seasonal route cache cleared before 181.

~~~sh
port=18850
for arm in A R C; do
  node docs/benchmarks/observer-pymalloc/serve.cjs "$out/site-$arm" "$port" &
  echo "$!" > "$out/server-$arm.pid"
  port=$((port+1))
done
port=18850
for arm in A R C; do
  bash "$e/replay.sh" "$BASE" "$arm" "http://127.0.0.1:$port/"
  port=$((port+1))
done
(cd "$out/C" && PYTHONPATH=source "$PYTHON" -B "$root/$e/recheck.py" "$BASE") > "$out/differential.json"
diff "$out/differential.json" "$e/differential.json"
python3 -B "$e/study.py" parity | diff - "$e/parity.json"
~~~

The differential run extends the previous route-only audit with source checks, including ordered reasons for rejected escorts. It compares scalar limits against full capacity reports, undated cargo against the original sorting estimate, and indexed commitments against current army reservations. It is never used to measure latency.

## Full browser timing

Only proceed after the correctness checks pass. Keep all three loopback servers running and wait for the host to become quiet. Do not run profiling, tests, builds or campaigns during timing. The driver uses the previous macOS measurement functions and the unchanged production browser command. All samples are saved in launch order, including all telemetry failures. A fresh run writes its own results.

~~~sh
python3 -B "$e/measure.py" "$out" "$BASE" 18850
python3 -B "$e/schedule.py" | diff - "$e/results.json"
~~~

Only if latency_passed is true, run the memory trial.

~~~sh
sh "$e/memory.sh" "$BASE" http://127.0.0.1:18850/ http://127.0.0.1:18852/ "$out/other.json"
python3 -B "$e/memcheck.py" > "$e/memory.json"
~~~

Stop the local servers you started. On the original published results, independently rebuild the retained commit from retained.json as arm final with the same prepare.sh helper. Run python3 -B "$e/chosen.py" "$out" and compare against retained.json. The verifier expects the same Python package and static assets as the selected build and checks the two build identifiers separately.

## Matched background comparison

The published [primary timeout](results.json) is frozen in the revision recorded by stop.txt. The [supplement](matched-protocol.md) uses the same commands and builds with separate absolute and relative environmental limits. It cannot change the adoption decision. The full offline recomputation is available using the following command.

~~~sh
python3 -B "$e/matched.py" | diff - "$e/matched.json"
~~~

To rerun the supplement in a disposable checkout, retain the original raw/sessions.jsonl and results.json. Restore the private saves and serve the three verified exports on ports 18850 through 18852 as above. Move raw/matched.jsonl out of the way in the disposable copy. Run the following command.

~~~sh
python3 -B "$e/matched.py" "$out" "$BASE" 18850
~~~

Each attempted triplet contains one fresh Chromium launch per arm. The matched summary applies its host thresholds to the whole triplet. The first series keeps all complete initial attempts. The strict subset requires a matched block to meet the original guard on all three sessions. Neither the supplement nor a favorable timing in an excluded block authorizes a change to the original verdict.
