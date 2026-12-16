# Stage 6.8 reproduction

Run from the root of a full clone at the evidence revision with Python 3.11 or newer, assertions enabled and a clean tree. No saves or network access are needed to regrade the collected data. The Git history supplies the protocol, control and candidate trees.

~~~sh
set -eu
e=docs/benchmarks/observer-lanes-68
(cd "$e" && shasum -a 256 -c SHA256SUMS)
python3 -B "$e/test_timing.py"
python3 -B "$e/audit68.py"
python3 -B "$e/tables68.py"
python3 -B "$e/timing.py" | cmp - "$e/results.json"
python3 -B "$e/study68.py" workers | cmp - "$e/parity.json"
~~~

K is the retained Stage 6.3 engine at the Stage 6.7 evidence revision. P is the exact Stage 6.7 prototype. Q uses its source classifications and changes the cache of prior offers. See revisions.json for all commits and exports.json for artifact checks. Only K against Q enters the selection logic. The separate P versus Q comparison runs after selection. Regrade the latter with `python3 -B "$e/isolate68.py" | cmp - "$e/isolation.json"`.

The lane probe brackets each real page. It counts ordinary per-source dictionary reads independently from the invalidation path. For each indexed read, it reconstructs the flat result with the same demand and spending gates. It checks missing cities in budget order, each offer by identity and each repeated reason including first appearance in a seeded counter. The read-only audit scans are outside the measured commands. The saved page digest also includes the complete sequence of emitted offers and failures including injected or previously recorded reasons.

The saved receipts permit offline grading with no campaign files. The July position table comes from `python3 -B "$e/positions68.py"`. The paired worker traces use the Stage 6.6 instrumentation, run separately from timing. Reproduce the collection summaries with `python3 -B "$e/traces.py" | cmp - "$e/diagnostics.json"`.

The Stage 6.7 reprice67 check starts a separate planner at each live group with no visited routes or donor rows. It reads the same plan, balances, blockers, dates, commitments, classifications of demand and local command limits. Each group must match in ordered offers and in rejection order and multiplicity within each source and destination. The two independently generated digest streams must also match each other. The regular unmodified browser replay and the enumeration probe separately cover the AI queue, complete ranked pages and aggregate rejection order. Repricing instrumentation never participates in the timing trials.

The scalar verification in the Stage 6.7 recheck67.py script independently discards source classifications at each new plan on Q. The entire ledger of checks then has to match K and the archived reference. During normal operation, the five scalar counts associated with source checks can fall. All other scalar counts and all outputs must still match for each turn.

The source classification count adds the ordinary donor rows inspected by the helper, granary donor evaluations and regional source evaluations. Distinct options for emergency reserve release or stock protection can require more than one assessment per city. The crew and eligibility probes are nested and stay separate. The raw regional rejection counters in generation refer only to calls that actually ran. Use the enum receipts to compare the full reason counts including reuse.

The generation61 script counts supply stages inside each freshly requested group and checks each complete command against the original save and RNG digests. Distinct sources use plan identity and city ID. The Stage 6.0 work60 script observes the real scheduler in separate, untimed replays. It counts function calls inside fresh city groups. Whole-turn scans use the turn_ prefix and include validation, planning, revalidation and actual orders. It holds object references to prevent address recycling while counting distinct inputs. It never reads an address to select an action. The counts measure Python work separately from browser latency. The reference58 script verifies every successful clear-weather price against the full seasonal estimate with both weightings at the actual departure offset. The supply-allocation recheck compares real batch outputs to the corresponding per-route calculations. The number of these cross-checks depends on how often a build uses a batch. The grading script requires ordered fresh group, full page and rejection equality even where the number of calculations changes.

## Fresh runs

Use a disposable checkout with the project's locked Node dependencies installed, the identical worker runtime, Rust 1.93.0, Chromium 156.0.8078.4 and an otherwise quiet ten-core M1 Pro. Set PYTHON to the absolute Python 3.14 executable. Set BASE to a private folder containing 735.json and inputs/000.json, inputs/180.json and inputs/720.json matching the pinned hashes in ../observer-negative-lane-optimization/identity.json. Use an absolute path for BASE. The replay scripts use exclusive creation for several files. Keep the published evidence intact in the original checkout. Do not commit input saves, local exports or machine-specific logs.

~~~sh
set -eu
export PYTHON
root=$PWD
p=$root/docs/benchmarks
e=$p/observer-lanes-68
out=$(mktemp -d)
mv "$e/raw" "$out/published"
mkdir "$e/raw"
for arm in K P Q; do
  rev=$(python3 -B -c 'import json,sys;r=json.load(open(sys.argv[1]));print((r["builds"]|r["isolated"])[sys.argv[2]])' "$e/revisions.json" "$arm")
  bash "$p/observer-supply-isolation/prepare.sh" "$out" "$arm" "$rev"
done
for arm in K P Q; do
  (cd "$out/$arm"
   export PYTHONPATH=source PYTHONHASHSEED=0
   "$PYTHON" -B "$e/lanes68.py" "$BASE" > "$e/raw/lanes-$arm.json")
done
for arm in K Q; do
  (cd "$out/$arm"
   export PYTHONPATH=source PYTHONHASHSEED=0
   sh "$p/observer-allocations/campaigns.sh" "$BASE/inputs/000.json" "$out/years-$arm"
   "$PYTHON" -B "$p/observer-enumeration/reference58.py" "$BASE" > "$e/raw/reference-$arm.json"
   "$PYTHON" -B "$p/observer-economy-dependencies/profile_plans.py" "$BASE" 5 > "$e/raw/plans-$arm.json"
   "$PYTHON" -B "$p/observer-integrated-planning/overlap.py" "$BASE/735.json" > "$e/raw/overlap-$arm.json")
done
for arm in K Q; do
  (cd "$out/$arm"
   export PYTHONPATH=source PYTHONHASHSEED=0
   "$PYTHON" -B "$p/observer-scheduling-67/recheck67.py" "$BASE" > "$e/raw/scalar-fresh-$arm.json"
   "$PYTHON" -B "$p/observer-scheduling-67/reprice67.py" "$BASE" > "$e/raw/reprice-$arm.json"
   "$PYTHON" -B "$p/observer-candidates-61/generation61.py" "$BASE" > "$e/raw/generation-$arm.json"
   "$PYTHON" -B "$p/observer-transport-60/work60.py" "$BASE" > "$e/raw/work60-$arm.json"
   "$PYTHON" -B "$p/observer-enumeration/enumeration.py" "$BASE" > "$e/raw/enum-$arm.json")
done
(cd "$out/Q"
 export PYTHONPATH=source PYTHONHASHSEED=0
 bash "$e/local.sh"
 "$PYTHON" -B "$p/observer-economy-dependencies/shadow.py" "$BASE" > "$e/shadow.json"
 "$PYTHON" -B "$p/observer-supply-allocation/recheck.py" "$BASE" > "$e/differential.json")
python3 -B "$e/study68.py" exports "$out" > "$e/exports.json"
python3 -B "$e/study68.py" campaigns "$out" > "$e/campaigns.json"
node "$p/observer-pymalloc/serve.cjs" "$out/site-K" 18980 & e_pid=$!
node "$p/observer-pymalloc/serve.cjs" "$out/site-Q" 18981 & f_pid=$!
node "$p/observer-pymalloc/serve.cjs" "$out/site-P" 18982 & g_pid=$!
trap 'kill "$e_pid" "$f_pid" "$g_pid"' EXIT
sleep 2
bash "$e/replay.sh" "$BASE" K http://127.0.0.1:18980/
bash "$e/replay.sh" "$BASE" P http://127.0.0.1:18982/
bash "$e/replay.sh" "$BASE" Q http://127.0.0.1:18981/
python3 -B "$e/study68.py" workers > "$e/parity.json"
bash "$e/diagnostic.sh" "$BASE/735.json"
python3 -B "$e/study68.py" profiles > "$e/profiles.json"
bash "$e/traces.sh" "$BASE"
python3 -B "$e/traces.py" > "$e/diagnostics.json"
bash "$e/memory.sh" "$BASE" "$out/opening.json"
python3 -B "$e/study68.py" memory > "$e/memory.json"
sleep 35
python3 -B "$e/driver68.py" "$out" "$BASE"
python3 -B "$e/isolate68.py" collect "$out" "$BASE"
python3 -B "$e/isolate68.py" | cmp - "$e/isolation.json"
python3 -B "$e/timing.py" | cmp - "$e/results.json"
~~~

Only start the timing driver after all other tests, builds and profiles on the host have ended. Session qualification, ordering, retry limits, selection and confirmation are fixed in protocol.md, timing.py and the shared host checks. A new run can select a different build. The archived study's retained.json and CI records apply only to its original technical revisions. To recheck the retained export, build that exact technical commit with GITHUB_SHA set to its full revision and pass the same output directory containing site-K, site-Q and site-final to retained68.py.
