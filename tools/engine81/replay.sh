#!/usr/bin/env bash
# Run in a disposable, clean checkout after installing the pinned web and Rust dependencies.
set -eu
ROOT=$PWD
B=build/engine81
T=tools/engine81
BASE=0f312ddfffdd2b7dd557573083428ffaf73efddc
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
 python3 game/build_march_core.py --check
 python3 -I -S -B game/build_web.py --output build/control
 mv build/control "$ROOT/$B/pair/control"
)
python3 game/build_march_core.py --check
python3 -I -S -B game/build_web.py --output "$B/pair/new"
python3 "$T/artifacts.py" > "$V/artifacts.json"
python3 "$T/turns.py" "$V/native.jsonl" 3
bash "$T/browser.sh"
bash "$T/quality.sh" new "$V/quality.json"
python3 "$T/check.py"
git worktree remove "$B/base"
