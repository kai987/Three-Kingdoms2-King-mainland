# Stage 6.5 reproduction

Run from the root of a full clone at the evidence revision with Python 3.11 or newer, assertions enabled and a clean tree. No saves or network access are needed to regrade the collected data. The Git history supplies the protocol, control and candidate trees.

~~~sh
set -eu
e=docs/benchmarks/observer-offers-65
(cd "$e" && shasum -a 256 -c SHA256SUMS)
python3 -B "$e/test_timing.py"
python3 -B "$e/audit65.py"
python3 -B "$e/tables65.py"
python3 -B "$e/timing.py" | cmp - "$e/results.json"
python3 -B "$e/study65.py" workers | cmp - "$e/parity.json"
~~~

K is the accepted Stage 6.3 game from the Stage 6.4 evidence tip. Both source and crates match the public release. M is the candidate. J is the Stage 6.2 feasibility patch applied only to the sources of K, re-executed for attribution. The three arms use the same native library. J did not enter any scored timing. No earlier timings contribute to this comparison. Revisions and intermediate source blob IDs are in revisions.json and patch-blobs.json. The adapters map A to K for older harnesses. The archive in observer-physical holds the long campaign reference streams.

The untimed fresh65.py probe compares ranked choices to a fresh scalar call outside the pricing window. It hashes every ordered direction and native forest answer, counts physical summaries built inside the native answer adapter and compares every batched provision calculation against winter_transport.seasonal_meals using the current live troops. Only M has the additional provision hook. The Stage 6.2 feasibility probe independently prices both legs and checks every early rejection, the original failure order, escort selection, ordinary offers and available grain. Its distinct trip key includes the scheduler pass, both directions, escort units, divisor and strictness. The bounds test compares seven departure offsets and both weightings per eligible direction on all four graphs.

The shadow test independently rebuilds each economic plan without phase or order memoization. The Stage 6.4 archive supplies the prior K control. Checkpoints, fresh offers, rejections and browser state are validated even when a build computes less work. Measurements are counts of calls in instrumented replays. A lower call count alone cannot demonstrate a latency improvement.

The generation61 script counts supply stages inside each freshly requested group and checks each complete command against the original save and RNG digests. Distinct sources use plan identity and city ID. The Stage 6.0 work60 script observes the real scheduler in separate, untimed replays. It counts function calls inside fresh city groups. Whole-turn scans use the turn_ prefix and include validation, planning, revalidation and actual orders. It holds object references to prevent address recycling while counting distinct inputs. It never reads an address to select an action. The counts measure Python work separately from browser latency. The reference58 script verifies every successful clear-weather price against the full seasonal estimate with both weightings at the actual departure offset. The supply-allocation recheck compares real batch outputs to the corresponding per-route calculations. The number of these cross-checks depends on how often a build uses a batch. The grading script requires ordered fresh group, full page and rejection equality even where the number of calculations changes.

## Fresh runs

Use a disposable checkout with the project's locked Node dependencies installed, the identical worker runtime, Rust 1.93.0, Chromium 156.0.8078.4 and an otherwise quiet ten-core M1 Pro. Set PYTHON to the absolute Python 3.14 executable. Set BASE to a private folder containing 735.json and inputs/000.json, inputs/180.json and inputs/720.json matching the pinned hashes in ../observer-negative-lane-optimization/identity.json. Use an absolute path for BASE. The replay scripts use exclusive creation for several files. Keep the published evidence intact in the original checkout. Do not commit input saves, local exports or machine-specific logs.

~~~sh
set -eu
export PYTHON
root=$PWD
p=$root/docs/benchmarks
e=$p/observer-offers-65
out=$(mktemp -d)
mv "$e/raw" "$out/published"
mkdir "$e/raw"
for arm in K M; do
  rev=$(python3 -B -c 'import json,sys;print(json.load(open(sys.argv[1]))["builds"][sys.argv[2]])' "$e/revisions.json" "$arm")
  bash "$p/observer-supply-isolation/prepare.sh" "$out" "$arm" "$rev"
  (cd "$out/$arm"
   export PYTHONPATH=source PYTHONHASHSEED=0
   sh "$p/observer-allocations/campaigns.sh" "$BASE/inputs/000.json" "$out/years-$arm"
   "$PYTHON" -B "$p/observer-enumeration/reference58.py" "$BASE" > "$e/raw/reference-$arm.json"
   "$PYTHON" -B "$p/observer-economy-dependencies/profile_plans.py" "$BASE" 5 > "$e/raw/plans-$arm.json"
   "$PYTHON" -B "$p/observer-integrated-planning/overlap.py" "$BASE/735.json" > "$e/raw/overlap-$arm.json")
done
# Reconstruct the intermediate source only. Use K's unchanged game assets and library.
mkdir -p "$out/J/build"
rev=$(git rev-parse 4aef818e)
git archive "$rev" source/remake | tar -xf - -C "$out/J"
patchrev=$(git rev-parse 39f20cc5)
for name in $(git diff --name-only "$patchrev^" "$patchrev" -- source); do
  git show "$patchrev:$name" > "$out/J/$name"
done
ln -s "$out/K/game" "$out/J/game"
ln -s "$out/K/build/march-core" "$out/J/build/march-core"
for arm in K J M; do
  (cd "$out/$arm"
   export PYTHONPATH=source PYTHONHASHSEED=0
   "$PYTHON" -B "$p/observer-candidates-61/generation61.py" "$BASE" > "$e/raw/generation-$arm.json"
   "$PYTHON" -B "$p/observer-transport-60/work60.py" "$BASE" > "$e/raw/work60-$arm.json"
   "$PYTHON" -B "$p/observer-enumeration/enumeration.py" "$BASE" > "$e/raw/enum-$arm.json"
   "$PYTHON" -B "$p/observer-feasibility-62/feasibility62.py" "$BASE" > "$e/raw/feasibility-$arm.json"
   "$PYTHON" -B "$e/fresh65.py" "$BASE" > "$e/raw/fresh-$arm.json")
done
(cd "$out/M"
 export PYTHONPATH=source PYTHONHASHSEED=0
 bash "$e/local.sh"
 "$PYTHON" -B "$p/observer-feasibility-62/bounds62.py" "$BASE" > "$e/bounds.json"
 "$PYTHON" -B "$p/observer-economy-dependencies/shadow.py" "$BASE" > "$e/shadow.json"
 "$PYTHON" -B "$p/observer-supply-allocation/recheck.py" "$BASE" > "$e/differential.json")
python3 -B "$e/study65.py" exports "$out" > "$e/exports.json"
python3 -B "$e/study65.py" campaigns "$out" > "$e/campaigns.json"
node "$p/observer-pymalloc/serve.cjs" "$out/site-K" 18950 & e_pid=$!
node "$p/observer-pymalloc/serve.cjs" "$out/site-M" 18951 & f_pid=$!
trap 'kill "$e_pid" "$f_pid"' EXIT
sleep 2
bash "$e/replay.sh" "$BASE" K http://127.0.0.1:18950/
bash "$e/replay.sh" "$BASE" M http://127.0.0.1:18951/
python3 -B "$e/study65.py" workers > "$e/parity.json"
bash "$e/diagnostic.sh" "$BASE/735.json"
python3 -B "$e/study65.py" profiles > "$e/profiles.json"
bash "$e/memory.sh" "$BASE" "$out/opening.json"
python3 -B "$e/study65.py" memory > "$e/memory.json"
sleep 35
python3 -B "$e/driver65.py" "$out" "$BASE"
python3 -B "$e/timing.py" | cmp - "$e/results.json"
~~~

Only start the timing driver after all other tests, builds and profiles on the host have ended. Session qualification, ordering, retry limits, selection and confirmation are fixed in protocol.md, timing.py and the shared host checks. A new run can select a different build. The archived study's retained.json and CI records apply only to its original technical revisions. To recheck the retained export, build that exact technical commit with GITHUB_SHA set to its full revision and pass the same output directory containing site-K, site-M and site-final to retained65.py.
