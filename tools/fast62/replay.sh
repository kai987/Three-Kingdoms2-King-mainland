#!/usr/bin/env bash
# Run from the checkout root with the project's Playwright and Rust toolchains.
set -euo pipefail
export PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0 MARCH_CORE_BACKEND=rust
export PYTHONPATH="$PWD/source:$PWD/tests${PYTHONPATH:+:$PYTHONPATH}"
out=${1:?Choose a new output directory}
base=$(python3 -c "import json;print(json.load(open('docs/verification/fast62/plan.json'))['baseline'])")
mkdir "$out"
out=$(cd "$out" && pwd)
mkdir -p "$out"/{base,pair,touch,desktop}
git ls-tree "$base" art game/assets gis | diff - docs/verification/fast62/inputs.txt
git ls-tree HEAD art game/assets gis | diff - docs/verification/fast62/inputs.txt
git archive "$base" source game crates tools/web-runtime | tar -xf - -C "$out/base"
ln -s "$PWD/art" "$PWD/gis" "$out/base/"
(cd "$out/base" && python3 game/build_march_core.py --check &&
 GITHUB_SHA="$base" python3 game/build_web.py --output "$out/pair/control")
python3 game/build_march_core.py --check
GITHUB_SHA=$(git rev-parse HEAD) python3 game/build_web.py --output "$out/pair/new"
PYTHONPATH="$out/base/source:$PYTHONPATH" python3 tools/perf60/turns.py save 1 "$out/mid.json"
python3 tools/perf60/turns.py "$out/base/source" "$out/turns.json"
pids=()
cleanup(){ for pid in "${pids[@]}"; do kill "$pid" 2>/dev/null || true; done; }
trap cleanup EXIT
python3 -I -S -B game/serve.py --port 18962 >"$out/candidate.log" 2>&1 &
pids+=("$!")
python3 -I -S -B "$out/base/game/serve.py" --port 18964 >"$out/control.log" 2>&1 &
pids+=("$!")
python3 -m http.server 18963 --bind 127.0.0.1 --directory "$out/pair" >"$out/static.log" 2>&1 &
pids+=("$!")
for port in 18962 18964 18963; do
 curl -fsS --retry 20 --retry-delay 1 --retry-connrefused "http://127.0.0.1:$port/" -o /dev/null
done
for pid in "${pids[@]}"; do kill -0 "$pid"; done
node tools/gl61/map.cjs "$out/map.json"
node tools/fast62/restore.cjs "$out/restore.json"
node tools/gl61/scenes.cjs local "$out/scenes.json"
for mode in touch desktop; do
 if [[ $mode == touch ]]; then export TK2_PROFILE_TOUCH=1; else unset TK2_PROFILE_TOUCH; fi
 for arm in control new; do
  node tools/browser-tests/profile-observer.mjs --decisions "http://127.0.0.1:18963/$arm/" 6 "$out/mid.json" >"$out/$mode/$arm.jsonl"
 done
 python3 tools/perf60/web.py "$out/$mode"
done
python3 tools/fast62/verify.py "$out"
for mode in touch desktop; do
 node tools/fast62/annual.cjs "$mode" "$out/mid.json" "$out"
done
python3 tools/fast62/annual.py "$out"
