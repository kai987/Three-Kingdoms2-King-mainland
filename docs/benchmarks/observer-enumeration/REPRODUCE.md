# Reproduce the enumeration comparison

[Study](../../observer-enumeration.md) · [Precommitted rules](protocol.md) · [Source IDs](revisions.json) · [Raw evidence](raw/)

## Offline audit

Run in a full Git checkout at the evidence commit from the repository root with Python 3.11 or newer and assertions enabled. No private save files or network access are required to check the published measurements.

~~~sh
e=docs/benchmarks/observer-enumeration
(cd "$e" && shasum -a 256 -c SHA256SUMS)
python3 -B "$e/test_timing.py"
python3 -B "$e/audit58.py"
python3 -B "$e/study58.py" workers | diff - "$e/parity.json"
python3 -B "$e/study58.py" profiles | diff - "$e/profiles.json"
python3 -B "$e/study58.py" memory | diff - "$e/memory.json"
python3 -B "$e/timing.py" | diff - "$e/results.json"
~~~

The verifier replays the selection rules from ordered raw records, validates every completed checksum including excluded sessions, and checks the exact retained source and CI identities. The [prior implementation](../observer-integrated-planning/REPRODUCE.md) supplies the byte-level export audit, campaign archive, browser diagnostic and memory accounting helpers. The browser hooks run in separate disposable workers.

## Fresh measurements

Use a disposable copy with both locked Node tool directories installed, Playwright Chromium 156.0.8078.4, Node 23.7.0, Pyodide 314.0.7, Rust 1.93.0 with rustfmt and wasm32-unknown-unknown, and Python 3.13.16 for exports. Set PYTHON to the absolute path to the native Python 3.14.2 interpreter and BASE to the external directory containing 735.json and inputs/000.json, inputs/180.json and inputs/720.json. See [pinned hashes](../observer-negative-lane-optimization/identity.json). Original saves stay outside Git.

~~~sh
set -eu
export PYTHON
p=docs/benchmarks
e=$p/observer-enumeration
root=$PWD
out=$(mktemp -d)
mv "$e/raw" "$out/published"
mkdir "$e/raw"
for arm in A D E; do
  rev=$(python3 -B -c 'import json,sys;print(json.load(open(sys.argv[1]))["builds"][sys.argv[2]])' "$e/revisions.json" "$arm")
  bash "$p/observer-supply-isolation/prepare.sh" "$out" "$arm" "$rev"
  (cd "$out/$arm"
   export PYTHONPATH=source PYTHONHASHSEED=0
   sh "$root/$p/observer-allocations/campaigns.sh" "$BASE/inputs/000.json" "$out/years-$arm"
   "$PYTHON" -B "$root/$e/enumeration.py" "$BASE" > "$root/$e/raw/enum-$arm.json"
   "$PYTHON" -B "$root/$p/observer-economy-dependencies/profile_plans.py" "$BASE" 5 > "$root/$e/raw/plans-$arm.json"
   "$PYTHON" -B "$root/$p/observer-integrated-planning/overlap.py" "$BASE/735.json" > "$root/$e/raw/overlap-$arm.json"
   if [ "$arm" != A ]; then
     "$PYTHON" -B "$root/$e/reference58.py" "$BASE" > "$root/$e/raw/reference-$arm.json"
   fi)
done
(cd "$out/E"
 export PYTHONPATH=source PYTHONHASHSEED=0
 bash "$root/$p/observer-economy-dependencies/local.sh"
 "$PYTHON" -B "$root/$p/observer-economy-dependencies/shadow.py" "$BASE" > "$root/$e/shadow.json"
 "$PYTHON" -B "$root/$p/observer-supply-allocation/recheck.py" "$BASE" > "$root/$e/differential.json")
python3 -B "$e/study58.py" exports "$out" | diff - "$e/exports.json"
python3 -B "$e/study58.py" campaigns "$out" | diff - "$e/campaigns.json"
port=18880
for arm in A D E; do
  node "$p/observer-pymalloc/serve.cjs" "$out/site-$arm" "$port" &
  echo "$!" > "$out/server-$arm.pid"
  port=$((port+1))
done
port=18880
for arm in A D E; do
  bash "$e/replay.sh" "$BASE" "$arm" "http://127.0.0.1:$port/"
  port=$((port+1))
done
python3 -B "$e/study58.py" workers | diff - "$e/parity.json"
~~~

The independent scalar comparison calls the original uncached forecast for both weightings at each certified offset and checks every output field and its order. Reported call counts come from the unmodified enumeration probe. The reference replay performs extra work and is excluded from measurements. Regional visits count each holdings entry examined in the initial filter and each subsequent source traversal. They exclude unrelated eligibility calls.

## Quiet browser phase

Leave all three servers running, wait for a quiet host, and run each phase serially. The original used a ten-core M1 Pro. The macOS sampler uses aggregate CPU ticks and one-minute load. The timer spans the production observer command and completed UI update. Startup, input restore, hashes, memory probes and function tracing remain outside that interval.

~~~sh
bash "$e/diagnostic.sh" "$BASE/735.json"
python3 -B "$e/study58.py" profiles > "$e/profiles.json"
bash "$e/memory.sh" "$BASE" "$out/other.json"
python3 -B "$e/study58.py" memory > "$e/memory.json"
python3 -B "$e/driver58.py" "$out" "$BASE"
python3 -B "$e/timing.py" | diff - "$e/results.json"
~~~

The output directory must be fresh. Each timing pass reschedules only incomplete blocks and keeps the first match for every block ID. Both the first attempts and accepted samples are preserved. The confirmation phase is conditional on screen eligibility. A changed timing result can produce a different decision. For the original retained source, build retained.json's commit into "$out/site-final" with GITHUB_SHA set to that revision. Run python3 -B "$e/retained58.py" "$out" to verify the export. Stop the local servers by their own recorded PIDs afterwards.
