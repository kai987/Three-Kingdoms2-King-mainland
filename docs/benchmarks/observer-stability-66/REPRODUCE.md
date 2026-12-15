# Stage 6.6 reproduction

Run from the root of a full clone at the evidence revision with Python 3.11 or newer, assertions enabled and a clean tree. No saves or network access are needed to regrade the collected data. The Git history supplies the protocol, control and candidate trees.

~~~sh
set -eu
e=docs/benchmarks/observer-stability-66
(cd "$e" && shasum -a 256 -c SHA256SUMS)
python3 -B "$e/test_timing.py"
python3 -B "$e/audit66.py"
python3 -B "$e/tables66.py"
python3 -B "$e/timing.py" | cmp - "$e/results.json"
python3 -B "$e/study66.py" workers | cmp - "$e/parity.json"
~~~

K is the released Stage 6.3 engine on the Stage 6.5 evidence branch. The deployment and development baseline differ in the cloud-save configuration, the cloud-save UI and the build script. Engine sources, Rust, WASM and the worker agree. N changes worker-private scenario preview storage. L and M reproduce the previous two candidates separately in trace sessions only. The adapters map the historic control name A to K. The archive in observer-physical holds the long campaign reference streams.

Use `python3 -B "$e/positions66.py"` for each position in the original July restore screen. Use `python3 -B "$e/traces.py" | cmp - "$e/diagnostics.json"` for the separate trace checks. The layout probe counts distinct dictionaries and lists by object identity across two simultaneously live sets of opening previews, hashes the encoded rows and the full opening response and checks independent Python views. It excludes scalar values. The worker trace samples allocator data at API boundaries, records CPython collection callbacks and operation spans, and matches Chromium GC events to marked command intervals. The trace runs under Playwright with added hooks. Its timings cannot select the candidate.

The generation61 script counts supply stages inside each freshly requested group and checks each complete command against the original save and RNG digests. Distinct sources use plan identity and city ID. The Stage 6.0 work60 script observes the real scheduler in separate, untimed replays. It counts function calls inside fresh city groups. Whole-turn scans use the turn_ prefix and include validation, planning, revalidation and actual orders. It holds object references to prevent address recycling while counting distinct inputs. It never reads an address to select an action. The counts measure Python work separately from browser latency. The reference58 script verifies every successful clear-weather price against the full seasonal estimate with both weightings at the actual departure offset. The supply-allocation recheck compares real batch outputs to the corresponding per-route calculations. The number of these cross-checks depends on how often a build uses a batch. The grading script requires ordered fresh group, full page and rejection equality even where the number of calculations changes.

## Fresh runs

Use a disposable checkout with the project's locked Node dependencies installed, the identical worker runtime, Rust 1.93.0, Chromium 156.0.8078.4 and an otherwise quiet ten-core M1 Pro. Set PYTHON to the absolute Python 3.14 executable. Set BASE to a private folder containing 735.json and inputs/000.json, inputs/180.json and inputs/720.json matching the pinned hashes in ../observer-negative-lane-optimization/identity.json. Use an absolute path for BASE. The replay scripts use exclusive creation for several files. Keep the published evidence intact in the original checkout. Do not commit input saves, local exports or machine-specific logs.

~~~sh
set -eu
export PYTHON
root=$PWD
p=$root/docs/benchmarks
e=$p/observer-stability-66
out=$(mktemp -d)
mv "$e/raw" "$out/published"
mkdir "$e/raw"
for arm in K M L N; do
  rev=$(python3 -B -c 'import json,sys;r=json.load(open(sys.argv[1]));print((r["builds"]|r["diagnostics"])[sys.argv[2]])' "$e/revisions.json" "$arm")
  bash "$p/observer-supply-isolation/prepare.sh" "$out" "$arm" "$rev"
done
for arm in K N; do
  (cd "$out/$arm"
   export PYTHONPATH=source PYTHONHASHSEED=0
   sh "$p/observer-allocations/campaigns.sh" "$BASE/inputs/000.json" "$out/years-$arm"
   "$PYTHON" -B "$p/observer-enumeration/reference58.py" "$BASE" > "$e/raw/reference-$arm.json"
   "$PYTHON" -B "$p/observer-economy-dependencies/profile_plans.py" "$BASE" 5 > "$e/raw/plans-$arm.json"
   "$PYTHON" -B "$p/observer-integrated-planning/overlap.py" "$BASE/735.json" > "$e/raw/overlap-$arm.json")
done
for arm in K N; do
  (cd "$out/$arm"
   export PYTHONPATH=source PYTHONHASHSEED=0
   "$PYTHON" -B "$e/layout.py" "$out/site-$arm" > "$e/raw/layout-$arm.json"
   "$PYTHON" -B "$p/observer-candidates-61/generation61.py" "$BASE" > "$e/raw/generation-$arm.json"
   "$PYTHON" -B "$p/observer-transport-60/work60.py" "$BASE" > "$e/raw/work60-$arm.json"
   "$PYTHON" -B "$p/observer-enumeration/enumeration.py" "$BASE" > "$e/raw/enum-$arm.json")
done
(cd "$out/N"
 export PYTHONPATH=source PYTHONHASHSEED=0
 bash "$e/local.sh"
 "$PYTHON" -B "$p/observer-economy-dependencies/shadow.py" "$BASE" > "$e/shadow.json"
 "$PYTHON" -B "$p/observer-supply-allocation/recheck.py" "$BASE" > "$e/differential.json")
python3 -B "$e/study66.py" exports "$out" > "$e/exports.json"
python3 -B "$e/study66.py" campaigns "$out" > "$e/campaigns.json"
node "$p/observer-pymalloc/serve.cjs" "$out/site-K" 18960 & e_pid=$!
node "$p/observer-pymalloc/serve.cjs" "$out/site-N" 18961 & f_pid=$!
node "$p/observer-pymalloc/serve.cjs" "$out/site-L" 18962 & g_pid=$!
node "$p/observer-pymalloc/serve.cjs" "$out/site-M" 18963 & h_pid=$!
trap 'kill "$e_pid" "$f_pid" "$g_pid" "$h_pid"' EXIT
sleep 2
bash "$e/replay.sh" "$BASE" K http://127.0.0.1:18960/
bash "$e/replay.sh" "$BASE" N http://127.0.0.1:18961/
python3 -B "$e/study66.py" workers > "$e/parity.json"
bash "$e/diagnostic.sh" "$BASE/735.json"
python3 -B "$e/study66.py" profiles > "$e/profiles.json"
bash "$e/traces.sh" history "$BASE"
bash "$e/traces.sh" paired "$BASE"
python3 -B "$e/traces.py" > "$e/diagnostics.json"
bash "$e/memory.sh" "$BASE" "$out/opening.json"
python3 -B "$e/study66.py" memory > "$e/memory.json"
sleep 35
python3 -B "$e/driver66.py" "$out" "$BASE"
python3 -B "$e/timing.py" | cmp - "$e/results.json"
~~~

Only start the timing driver after all other tests, builds and profiles on the host have ended. Session qualification, ordering, retry limits, selection and confirmation are fixed in protocol.md, timing.py and the shared host checks. A new run can select a different build. The archived study's retained.json and CI records apply only to its original technical revisions. To recheck the retained export, build that exact technical commit with GITHUB_SHA set to its full revision and pass the same output directory containing site-K, site-N and site-final to retained66.py.
