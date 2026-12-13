# Reproduce Stage 5.4

[Design and gates](protocol.md) · [Build revisions](revisions.json) · [Static exports](builds.json) · [Observed decisions and work](parity.json) · [Primary decision](results.json) · [Descriptive comparison](diagnostic.json)

## Public checks

Use a full Git clone at the evidence revision with Python 3.11 or newer and assertions enabled. Run from the repository root. No private inputs are needed for these checks.

~~~sh
e=docs/benchmarks/observer-supply-isolation
(cd "$e" && shasum -a 256 -c SHA256SUMS)
python3 -B "$e/test_analysis.py"
python3 -B "$e/checks.py"
python3 -B "$e/analysis.py" | diff - "$e/results.json"
python3 -B "$e/describe.py" | diff - "$e/diagnostic.json"
~~~

The checker compares each worker with the archived Stage 5.3 control. It checks the order of each fresh set of offers, action and RNG receipts, the save and view digests, four recovery cases per device, agreement with the original scalar calls, campaign hashes and CI identities. The two common campaign streams already exist under ../observer-physical. Each new output was compared byte for byte against the new control and by row against those streams. GitHub Actions retains the CI logs separately.

The primary run stopped after the fourth matched block failed the host guard twice. The [continuation plan](diagnostic.md) was frozen before inspecting elapsed times. The decision is final. The separate descriptive pass covers the remaining schedule. The timing audit reads raw/sessions.jsonl followed by raw/remaining.jsonl in launch order. The start and end CPU ticks give the system idle fraction for each interval. All load values are one-minute host loads. The monitor runs in the parent process. The restore command uses tools/browser-tests/measure-saved-turn.mjs unchanged. The consecutive window uses the same windowFor function as tools/browser-tests/compare-supply-windows.mjs in a single new browser. The checker also verifies that function against the checked-in harness. Hashing and load sampling stay outside the game command.

## Rebuild locally

For the measured environment use Python 3.13.16 to export, Rust 1.93.0 with rustfmt and wasm32-unknown-unknown, Node 23.7.0, the lockfiles for tools/web-runtime and tools/browser-tests, Playwright 1.64.1 and Chromium 156.0.8078.4. The campaign interpreter and Pyodide worker use Python 3.14.2. Set PYTHON to the absolute native Python 3.14.2 executable. Use a disposable checkout, since the commands for new probes write to the evidence folder. The source trees are extracted from Git, with links to the common docs directory.

~~~sh
e=docs/benchmarks/observer-supply-isolation
p=docs/benchmarks/observer-supply-batches
root=$PWD
out=$(mktemp -d)
export PYTHON
for arm in A R F B; do
  rev=$(python3 -B -c 'import json,sys; print(json.load(open(sys.argv[1]))["builds"][sys.argv[2]])' "$e/revisions.json" "$arm")
  bash "$e/prepare.sh" "$out" "$arm" "$rev"
done
python3 -B "$e/builds.py" "$out" | diff - "$e/builds.json"
for arm in R F; do
  (cd "$out/$arm" && bash "$root/$p/local.sh")
done
~~~

## New measurements with the original inputs

Set BASE to the absolute directory with 735.json and inputs/000.json, inputs/180.json and inputs/720.json. The replay checker requires the pinned SHA-256 values in [the original identity record](../observer-negative-lane-optimization/identity.json). No user save is included.

~~~sh
mv "$e/raw" "$out/published"
mkdir "$e/raw"
for arm in A R F B; do
  (cd "$out/$arm" && sh "$root/docs/benchmarks/observer-allocations/campaigns.sh" "$BASE/inputs/000.json" "$out/years-$arm")
done
python3 -B "$e/native.py" "$out" | diff - "$e/campaigns.json"
port=18840
for arm in A R F B; do
  node docs/benchmarks/observer-pymalloc/serve.cjs "$out/site-$arm" "$port" &
  echo "$!" > "$out/server-$arm.pid"
  port=$((port+1))
done
for item in A18840 B18843 R18841 F18842; do
  arm=$(printf '%s' "$item" | cut -c1)
  port=$(printf '%s' "$item" | cut -c2-)
  bash "$e/replay.sh" "$BASE" "$arm" "http://127.0.0.1:$port/"
done
python3 -B "$e/parity.py" | diff - "$e/parity.json"
for arm in R F B; do
  (cd "$out/$arm" && PYTHONPATH=source "$PYTHON" -B "$root/$e/differential.py" "$BASE" "$arm") | diff - "$e/differential-$arm.json"
done
~~~

Only proceed after all comparisons match. On a ten-core Mac with the specified quiet conditions, run the following with no other local tests, builds or profiling. Timing and host values will vary. Keep the measurements for a new run separate from the published evidence.

~~~sh
python3 -B "$e/benchmark.py" "$out" "$BASE" 18840
python3 -B "$e/analysis.py" | diff - "$e/results.json"
~~~

For this published run, complete.py continued only the remaining blocks after the specific host stop in the fourth block. It checks that exact condition and writes raw/remaining.jsonl. A fresh run with a different outcome should follow the original protocol. To reproduce that specific continuation after an identical stop, use the commands below.

~~~sh
python3 -B "$e/complete.py" "$BASE" 18840
python3 -B "$e/describe.py"
~~~

If and only if latency_passed is true, use the selected candidate's URL as X and run the memory stage before stopping the local servers.

~~~sh
sh "$e/memory.sh" "$BASE" http://127.0.0.1:18840/ "$X" "$out/other.json"
python3 -B "$e/memory.py" > "$e/memory.json"
~~~

Stop the four loopback servers you started. To verify the published retained build independently, use the original results and the commit field in retained.json. Extract that revision as arm final using prepare.sh. Run python3 -B "$e/retained.py" "$out" and compare it to retained.json.
