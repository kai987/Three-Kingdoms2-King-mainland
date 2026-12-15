# Stage 6.3 reproduction

Run from the root of a full clone at the evidence revision with Python 3.11 or newer, assertions enabled and a clean tree. No saves or network access are needed to regrade the collected data. The Git history supplies the protocol, control and candidate trees.

~~~sh
set -eu
e=docs/benchmarks/observer-planning-63
(cd "$e" && shasum -a 256 -c SHA256SUMS)
python3 -B "$e/test_timing.py"
python3 -B "$e/audit63.py"
python3 -B "$e/tables63.py"
python3 -B "$e/timing.py" | cmp - "$e/results.json"
python3 -B "$e/study63.py" workers | cmp - "$e/parity.json"
~~~

H is the released Stage 6.1 simulation from the development tree. K is the Stage 6.3 trial. Both revisions are in revisions.json. The adapters use H for the input checksum when older scripts request A. Git supplies the ancestry and code scope. The 720-turn and 180-turn archived campaign streams are in the observer-physical directory.

planning63.py profiles native Python calls during complete commands, using the same march and strategic backends as enumeration.py. It counts direct calls from simulation modules to dict.get and dict.copy, including recursive coordinate normalization separately. It checks each price row before enrichment and again at plan return. Calls are counts, not bytes or timings. The shadow replay independently recomputes every economic plan. Stage 6.2 provides the prior H browser receipts. Scalar supply checks use the original Stage 6.1 H differential since the Stage 6.2 differential belongs to its rejected trial.

The generation61 script counts supply stages inside each freshly requested group and checks each complete command against the original save and RNG digests. Distinct sources use plan identity and city ID. The Stage 6.0 work60 script observes the real scheduler in separate, untimed replays. It counts function calls inside fresh city groups. Whole-turn scans use the turn_ prefix and include validation, planning, revalidation and actual orders. It holds object references to prevent address recycling while counting distinct inputs. It never reads an address to select an action. The counts measure Python work separately from browser latency. The reference58 script verifies every successful clear-weather price against the full seasonal estimate with both weightings at the actual departure offset. The supply-allocation recheck compares real batch outputs to the corresponding per-route calculations. The number of these cross-checks depends on how often a build uses a batch. The grading script requires ordered fresh group, full page and rejection equality even where the number of calculations changes.

## Fresh runs

Use a disposable checkout with the project's locked Node dependencies installed, the identical worker runtime, Rust 1.93.0, Chromium 156.0.8078.4 and an otherwise quiet ten-core M1 Pro. Set PYTHON to the absolute Python 3.14 executable. Set BASE to a private folder containing 735.json and inputs/000.json, inputs/180.json and inputs/720.json matching the pinned hashes in ../observer-negative-lane-optimization/identity.json. Use an absolute path for BASE. The replay scripts use exclusive creation for several files. Keep the published evidence intact in the original checkout. Do not commit input saves, local exports or machine-specific logs.

~~~sh
set -eu
export PYTHON
root=$PWD
p=$root/docs/benchmarks
e=$p/observer-planning-63
out=$(mktemp -d)
mv "$e/raw" "$out/published"
mkdir "$e/raw"
for arm in H K; do
  rev=$(python3 -B -c 'import json,sys;print(json.load(open(sys.argv[1]))["builds"][sys.argv[2]])' "$e/revisions.json" "$arm")
  bash "$p/observer-supply-isolation/prepare.sh" "$out" "$arm" "$rev"
  (cd "$out/$arm"
   export PYTHONPATH=source PYTHONHASHSEED=0
   sh "$p/observer-allocations/campaigns.sh" "$BASE/inputs/000.json" "$out/years-$arm"
   "$PYTHON" -B "$e/planning63.py" "$BASE" > "$e/raw/planning-$arm.json"
   "$PYTHON" -B "$p/observer-candidates-61/generation61.py" "$BASE" > "$e/raw/generation-$arm.json"
   "$PYTHON" -B "$p/observer-transport-60/work60.py" "$BASE" > "$e/raw/work60-$arm.json"
   "$PYTHON" -B "$p/observer-enumeration/enumeration.py" "$BASE" > "$e/raw/enum-$arm.json"
   "$PYTHON" -B "$p/observer-enumeration/reference58.py" "$BASE" > "$e/raw/reference-$arm.json"
   "$PYTHON" -B "$p/observer-economy-dependencies/profile_plans.py" "$BASE" 5 > "$e/raw/plans-$arm.json"
   "$PYTHON" -B "$p/observer-integrated-planning/overlap.py" "$BASE/735.json" > "$e/raw/overlap-$arm.json")
done
(cd "$out/K"
 export PYTHONPATH=source PYTHONHASHSEED=0
 bash "$e/local.sh"
 "$PYTHON" -B "$p/observer-economy-dependencies/shadow.py" "$BASE" > "$e/shadow.json"
 "$PYTHON" -B "$p/observer-supply-allocation/recheck.py" "$BASE" > "$e/differential.json")
python3 -B "$e/study63.py" exports "$out" > "$e/exports.json"
python3 -B "$e/study63.py" campaigns "$out" > "$e/campaigns.json"
node "$p/observer-pymalloc/serve.cjs" "$out/site-H" 18930 & e_pid=$!
node "$p/observer-pymalloc/serve.cjs" "$out/site-K" 18931 & f_pid=$!
trap 'kill "$e_pid" "$f_pid"' EXIT
sleep 2
bash "$e/replay.sh" "$BASE" H http://127.0.0.1:18930/
bash "$e/replay.sh" "$BASE" K http://127.0.0.1:18931/
python3 -B "$e/study63.py" workers > "$e/parity.json"
bash "$e/diagnostic.sh" "$BASE/735.json"
python3 -B "$e/study63.py" profiles > "$e/profiles.json"
bash "$e/memory.sh" "$BASE" "$out/opening.json"
python3 -B "$e/study63.py" memory > "$e/memory.json"
sleep 35
python3 -B "$e/driver63.py" "$out" "$BASE"
python3 -B "$e/timing.py" | cmp - "$e/results.json"
~~~

Only start the timing driver after all other tests, builds and profiles on the host have ended. Session qualification, ordering, retry limits, selection and confirmation are fixed in protocol.md, timing.py and the shared host checks. A new run can select a different build. The archived study's retained.json and CI records apply only to its original technical revisions. To recheck the retained export, build that exact technical commit with GITHUB_SHA set to its full revision and pass the same output directory containing site-H, site-K and site-final to retained63.py.
