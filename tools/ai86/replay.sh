#!/usr/bin/env bash
# Run in a disposable checkout with the pinned browser dependencies installed.
set -eu
ROOT=$PWD
B=build/ai86
T=tools/ai86
BASE=8fc58257e924026dc4022058fef12532dd3f4176
: "${ENGINE_EVIDENCE:=$B/replay}"
export ENGINE_EVIDENCE PYTHONHASHSEED=0 PYTHONDONTWRITEBYTECODE=1 MARCH_CORE_BACKEND=rust
V=$ENGINE_EVIDENCE
if [ -e "$B/base" ] || [ -e "$B/pair" ] || [ -e "$V" ]; then
 echo "Use a clean checkout. Existing samples and builds must remain intact." >&2
 exit 1
fi
mkdir -p "$B/pair" "$V"
source tools/map-502/env.sh
export PYTHONPATH="$PWD/source:$PWD:$PWD/tests:$PWD/tools/shore:$PWD/tools/river-oil:$PWD/tools/map-558:$PYTHONPATH"
export NODE_PATH="$PWD/tools/browser-tests/node_modules:$NODE_PATH"
git worktree add --detach "$B/base" "$BASE"
(
 cd "$B/base"
 export PYTHONPATH="$PWD/source:$PWD:$PWD/tests:$PYTHONPATH"
 npm ci --prefix tools/web-runtime --ignore-scripts
 python3 game/build_march_core.py --check
 python3 -I -S -B game/build_web.py --output build/control
 mv build/control "$ROOT/$B/pair/control"
)
bash "$T/quality.sh"
python3 -I -S -B game/build_web.py --output "$B/pair/new"
# Reuse the frozen loaders and timers, changing only the build root.
sed 's,build/engine81/base,build/ai86/base,g' tools/engine81/turns.py >"$B/turns.py"
sed 's,build/engine81/pair,build/ai86/pair,g' tools/engine81/artifacts.py >"$B/artifacts.py"
python3 "$B/artifacts.py" > "$V/artifacts.json"
python3 "$T/verify_bundle.py" > "$V/sources.json"
PYTHONPATH="$PWD/$B/base/source:$PYTHONPATH" python3 "$T/probe.py" "$V/base-profile.json"
python3 "$T/probe.py" "$V/new-profile.json"
python3 "$B/turns.py" "$V/native.jsonl" 3
bash "$T/browser.sh" verify
node tests/browser_engine_smoke.mjs "$B/pair/new" > "$V/smoke.txt"
python3 "$T/check.py"
git worktree remove "$B/base"
