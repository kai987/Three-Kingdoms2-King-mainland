# Stage 6.2 reproduction

Run from the root of a full clone at the evidence revision with Python 3.11 or newer, assertions enabled and a clean tree. No saves or network access are needed to regrade the collected data. The Git history supplies the protocol, control and candidate trees.

~~~sh
set -eu
e=docs/benchmarks/observer-feasibility-62
(cd "$e" && shasum -a 256 -c SHA256SUMS)
python3 -B "$e/test_timing.py"
python3 -B "$e/audit62.py"
python3 -B "$e/tables62.py"
python3 -B "$e/timing.py" | cmp - "$e/results.json"
python3 -B "$e/study62.py" workers | cmp - "$e/parity.json"
~~~

H is the released Stage 6.1 simulation from the development tree. J is the Stage 6.2 trial. Both revisions are in revisions.json. The adapters use H for the input checksum when older scripts request A. Git supplies the ancestry and code scope. The 720-turn and 180-turn archived campaign streams are in the observer-physical directory.

The separate feasibility62 script checks each early decision from the same game state. It captures the original budget inside the procurement loop and classifies full trip calls by use. A distinct trip groups both directed paths, escort ration units, denominator, strictness and scheduler pass. Only_unfunded means every batch request for that trip in the pass came from a zero ration budget. A price shared with an eligible user can still be required. The counts include batch hits and do not equate every request to an underlying price calculation.

Every unfunded shortcut is independently compared to the two original market meals and a full dated scalar round trip. The digest includes the directions, officer, elapsed days, protected rations, arrival and reason. Every ordinary candidate is compared against the non-batched calculation without early rejection. Empty_skipped includes an existing Stage 6.1 optimization, so use the difference between arms. Every crew decision is compared to a fresh eligible roster and minimum. A minimum scan and a sort have different costs. Free stock is independently recomputed with the standard account. Zeros for operations unique to J mean those operations do not exist in H. These probes never run in scored sessions.

The bounds62 script also checks both forecast weightings and seven departure offsets on each eligible directed leg of the four input graphs. Counts are per checkpoint, so a road present on multiple dates contributes several observations.

The generation61 script counts supply stages inside each freshly requested group and checks each complete command against the original save and RNG digests. Distinct sources use plan identity and city ID. The Stage 6.0 work60 script observes the real scheduler in separate, untimed replays. It counts function calls inside fresh city groups. Whole-turn scans use the turn_ prefix and include validation, planning, revalidation and actual orders. It holds object references to prevent address recycling while counting distinct inputs. It never reads an address to select an action. The counts measure Python work separately from browser latency. The reference58 script verifies every successful clear-weather price against the full seasonal estimate with both weightings at the actual departure offset. The supply-allocation recheck compares real batch outputs to the corresponding per-route calculations. The number of these cross-checks depends on how often a build uses a batch. The replay for G uses the shared game assets and compiled core because their sources are identical to H. The grading script requires ordered fresh group, full page and rejection equality even where the number of calculations changes.

## Fresh runs

Use a disposable checkout with the project's locked Node dependencies installed, the identical worker runtime, Rust 1.93.0, Chromium 156.0.8078.4 and an otherwise quiet ten-core M1 Pro. Set PYTHON to the absolute Python 3.14 executable. Set BASE to a private folder containing 735.json and inputs/000.json, inputs/180.json and inputs/720.json matching the pinned hashes in ../observer-negative-lane-optimization/identity.json. Use an absolute path for BASE. The replay scripts use exclusive creation for several files. Keep the published evidence intact in the original checkout. Do not commit input saves, local exports or machine-specific logs.

~~~sh
set -eu
export PYTHON
root=$PWD
p=$root/docs/benchmarks
e=$p/observer-feasibility-62
out=$(mktemp -d)
mv "$e/raw" "$out/published"
mkdir "$e/raw"
for arm in H J; do
  rev=$(python3 -B -c 'import json,sys;print(json.load(open(sys.argv[1]))["builds"][sys.argv[2]])' "$e/revisions.json" "$arm")
  bash "$p/observer-supply-isolation/prepare.sh" "$out" "$arm" "$rev"
  (cd "$out/$arm"
   export PYTHONPATH=source PYTHONHASHSEED=0
   sh "$p/observer-allocations/campaigns.sh" "$BASE/inputs/000.json" "$out/years-$arm"
   "$PYTHON" -B "$e/feasibility62.py" "$BASE" > "$e/raw/feasibility-$arm.json"
   "$PYTHON" -B "$p/observer-candidates-61/generation61.py" "$BASE" > "$e/raw/generation-$arm.json"
   "$PYTHON" -B "$p/observer-transport-60/work60.py" "$BASE" > "$e/raw/work60-$arm.json"
   "$PYTHON" -B "$p/observer-enumeration/enumeration.py" "$BASE" > "$e/raw/enum-$arm.json"
   "$PYTHON" -B "$p/observer-enumeration/reference58.py" "$BASE" > "$e/raw/reference-$arm.json"
   "$PYTHON" -B "$p/observer-economy-dependencies/profile_plans.py" "$BASE" 5 > "$e/raw/plans-$arm.json"
   "$PYTHON" -B "$p/observer-integrated-planning/overlap.py" "$BASE/735.json" > "$e/raw/overlap-$arm.json")
done
(cd "$out/J"
 export PYTHONPATH=source PYTHONHASHSEED=0
 bash "$p/observer-candidates-61/local.sh"
 "$PYTHON" -B "$e/bounds62.py" "$BASE" > "$e/bounds.json"
 "$PYTHON" -B "$p/observer-economy-dependencies/shadow.py" "$BASE" > "$e/shadow.json"
 "$PYTHON" -B "$p/observer-supply-allocation/recheck.py" "$BASE" > "$e/differential.json")
python3 -B "$e/study62.py" exports "$out" > "$e/exports.json"
python3 -B "$e/study62.py" campaigns "$out" > "$e/campaigns.json"
node "$p/observer-pymalloc/serve.cjs" "$out/site-H" 18920 & e_pid=$!
node "$p/observer-pymalloc/serve.cjs" "$out/site-J" 18921 & f_pid=$!
trap 'kill "$e_pid" "$f_pid"' EXIT
sleep 2
bash "$e/replay.sh" "$BASE" H http://127.0.0.1:18920/
bash "$e/replay.sh" "$BASE" J http://127.0.0.1:18921/
python3 -B "$e/study62.py" workers > "$e/parity.json"
bash "$e/diagnostic.sh" "$BASE/735.json"
python3 -B "$e/study62.py" profiles > "$e/profiles.json"
bash "$e/memory.sh" "$BASE" "$out/opening.json"
python3 -B "$e/study62.py" memory > "$e/memory.json"
sleep 35
python3 -B "$e/driver62.py" "$out" "$BASE"
python3 -B "$e/timing.py" | cmp - "$e/results.json"
~~~

Only start the timing driver after all other tests, builds and profiles on the host have ended. Session qualification, ordering, retry limits, selection and confirmation are fixed in protocol.md, timing.py and the shared host checks. A new run can select a different build. The archived study's retained.json and CI records apply only to its original technical revisions. To recheck the retained export, build that exact technical commit with GITHUB_SHA set to its full revision and pass the same output directory containing site-H, site-J and site-final to retained62.py.

The original timing driver printed a literal J in the console hour field. The published driver fixes that display only. To reconstruct the collected version, change the single time format from `%H:%M:%S` to `%J:%M:%S`. The original SHA-256 is `6ee5b3cb960f0ed821805ddc438ec8f853164b8a569ada56a0c12d963c507d61`. Sampling uses the monotonic host counters, independent of this progress message. No timing sample changed.
