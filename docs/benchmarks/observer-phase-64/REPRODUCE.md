# Stage 6.4 reproduction

Run from the root of a full clone at the evidence revision with Python 3.11 or newer, assertions enabled and a clean tree. No saves or network access are needed to regrade the collected data. The Git history supplies the protocol, control and candidate trees.

~~~sh
set -eu
e=docs/benchmarks/observer-phase-64
(cd "$e" && shasum -a 256 -c SHA256SUMS)
python3 -B "$e/test_timing.py"
python3 -B "$e/audit64.py"
python3 -B "$e/tables64.py"
python3 -B "$e/timing.py" | cmp - "$e/results.json"
python3 -B "$e/study64.py" workers | cmp - "$e/parity.json"
~~~

K is the Stage 6.3 simulation from the development tree, verified against the release. L is the Stage 6.4 candidate. The adapters map A to K for earlier harnesses. See revisions.json for the protocol commit and both trees. The 720-turn and 180-turn reference streams are in observer-physical.

travel64.py uses the native strategic backend and Python march reference in an untimed replay. It hashes ordered movement, dated segment prices, departure checks, validated journeys and complete cargo histories independently on K and L. Every turn also matches its reference RNG and save checksum. Counters distinguish route entries yielded from calls to the iterator, which include exhaustion. Calendar scans count active_city_ids across a complete turn. Travel fractions are Fraction constructor calls made directly by winter_travel. Counts are diagnostic and never enter the timing stream.

links64.py independently compares legal directed roads at each checkpoint. It tests departure, one third of a day of progress and the last work unit, using public meal dates at offsets 0, 1 and 13. The proof covers movement, expected time and cost, daily cargo exposure and each dated budget. It verifies that the save checksum stays unchanged. The count includes a road again when it occurs on a different checkpoint.

The shadow test independently rebuilds each economic plan without its phase or order memo. The Stage 6.3 archive provides the prior K control, including real browser receipts and scalar price checks.

The generation61 script counts supply stages inside each freshly requested group and checks each complete command against the original save and RNG digests. Distinct sources use plan identity and city ID. The Stage 6.0 work60 script observes the real scheduler in separate, untimed replays. It counts function calls inside fresh city groups. Whole-turn scans use the turn_ prefix and include validation, planning, revalidation and actual orders. It holds object references to prevent address recycling while counting distinct inputs. It never reads an address to select an action. The counts measure Python work separately from browser latency. The reference58 script verifies every successful clear-weather price against the full seasonal estimate with both weightings at the actual departure offset. The supply-allocation recheck compares real batch outputs to the corresponding per-route calculations. The number of these cross-checks depends on how often a build uses a batch. The grading script requires ordered fresh group, full page and rejection equality even where the number of calculations changes.

## Fresh runs

Use a disposable checkout with the project's locked Node dependencies installed, the identical worker runtime, Rust 1.93.0, Chromium 156.0.8078.4 and an otherwise quiet ten-core M1 Pro. Set PYTHON to the absolute Python 3.14 executable. Set BASE to a private folder containing 735.json and inputs/000.json, inputs/180.json and inputs/720.json matching the pinned hashes in ../observer-negative-lane-optimization/identity.json. Use an absolute path for BASE. The replay scripts use exclusive creation for several files. Keep the published evidence intact in the original checkout. Do not commit input saves, local exports or machine-specific logs.

~~~sh
set -eu
export PYTHON
root=$PWD
p=$root/docs/benchmarks
e=$p/observer-phase-64
out=$(mktemp -d)
mv "$e/raw" "$out/published"
mkdir "$e/raw"
for arm in K L; do
  rev=$(python3 -B -c 'import json,sys;print(json.load(open(sys.argv[1]))["builds"][sys.argv[2]])' "$e/revisions.json" "$arm")
  bash "$p/observer-supply-isolation/prepare.sh" "$out" "$arm" "$rev"
  (cd "$out/$arm"
   export PYTHONPATH=source PYTHONHASHSEED=0
   sh "$p/observer-allocations/campaigns.sh" "$BASE/inputs/000.json" "$out/years-$arm"
   "$PYTHON" -B "$e/links64.py" "$BASE" > "$e/raw/links-$arm.json"
   "$PYTHON" -B "$e/travel64.py" "$BASE" > "$e/raw/travel-$arm.json"
   "$PYTHON" -B "$p/observer-candidates-61/generation61.py" "$BASE" > "$e/raw/generation-$arm.json"
   "$PYTHON" -B "$p/observer-transport-60/work60.py" "$BASE" > "$e/raw/work60-$arm.json"
   "$PYTHON" -B "$p/observer-enumeration/enumeration.py" "$BASE" > "$e/raw/enum-$arm.json"
   "$PYTHON" -B "$p/observer-enumeration/reference58.py" "$BASE" > "$e/raw/reference-$arm.json"
   "$PYTHON" -B "$p/observer-economy-dependencies/profile_plans.py" "$BASE" 5 > "$e/raw/plans-$arm.json"
   "$PYTHON" -B "$p/observer-integrated-planning/overlap.py" "$BASE/735.json" > "$e/raw/overlap-$arm.json")
done
(cd "$out/L"
 export PYTHONPATH=source PYTHONHASHSEED=0
 bash "$e/local.sh"
 "$PYTHON" -B "$p/observer-economy-dependencies/shadow.py" "$BASE" > "$e/shadow.json"
 "$PYTHON" -B "$p/observer-supply-allocation/recheck.py" "$BASE" > "$e/differential.json")
python3 -B "$e/study64.py" exports "$out" > "$e/exports.json"
python3 -B "$e/study64.py" campaigns "$out" > "$e/campaigns.json"
node "$p/observer-pymalloc/serve.cjs" "$out/site-K" 18940 & e_pid=$!
node "$p/observer-pymalloc/serve.cjs" "$out/site-L" 18941 & f_pid=$!
trap 'kill "$e_pid" "$f_pid"' EXIT
sleep 2
bash "$e/replay.sh" "$BASE" K http://127.0.0.1:18940/
bash "$e/replay.sh" "$BASE" L http://127.0.0.1:18941/
python3 -B "$e/study64.py" workers > "$e/parity.json"
bash "$e/diagnostic.sh" "$BASE/735.json"
python3 -B "$e/study64.py" profiles > "$e/profiles.json"
bash "$e/memory.sh" "$BASE" "$out/opening.json"
python3 -B "$e/study64.py" memory > "$e/memory.json"
sleep 35
python3 -B "$e/driver64.py" "$out" "$BASE"
python3 -B "$e/timing.py" | cmp - "$e/results.json"
~~~

Only start the timing driver after all other tests, builds and profiles on the host have ended. Session qualification, ordering, retry limits, selection and confirmation are fixed in protocol.md, timing.py and the shared host checks. A new run can select a different build. The archived study's retained.json and CI records apply only to its original technical revisions. To recheck the retained export, build that exact technical commit with GITHUB_SHA set to its full revision and pass the same output directory containing site-K, site-L and site-final to retained64.py.
