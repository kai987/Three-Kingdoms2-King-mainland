#!/bin/bash
# Run at repository root against the same output served under the Pages prefix.
set -euo pipefail
export PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=source:tests OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
out=${1:-build/court-558}
mkdir -p "$out"
for f in tests/test_remake_*.cjs; do
 echo "$f"
 nice -n 15 node "$f"
done
nice -n 15 python3 -m unittest test_remake_portrait_static test_remake_civil_portrait_static test_remake_web_build.EventSceneStaticBoundaries
nice -n 15 python3 game/build_campaigns.py --check
nice -n 15 python3 tools/officer-placement/audit_campaign_stats.py --check
nice -n 15 python3 -I -S -B game/build_web.py --output "$out/web"
export TK2_STATIC_TEST_PORT=${TK2_STATIC_TEST_PORT:-18937}
node tests/browser_static_server.mjs "$out/web" >"$out/server.log" 2>&1 &
pid=$!
trap 'kill "$pid" 2>/dev/null || true; wait "$pid" || true' EXIT
url="http://127.0.0.1:$TK2_STATIC_TEST_PORT/Three-Kingdoms2-King-mainland/"
for i in {1..25}; do
 kill -0 "$pid"
 if curl -sf "$url" -o /dev/null; then break; fi
 sleep 1
done
nice -n 15 node tools/court-558/check.cjs "$url" "$out"
