#!/bin/sh
set -eu
# Run separately from the turn benchmarks and other rendering tests.
host=tests/browser_static_server.mjs
TK2_STATIC_TEST_PORT=8978 node "$host" build/m516/base/site >build/m516/host-base.log 2>&1 &
base=$!
TK2_STATIC_TEST_PORT=8979 node "$host" build/m426/site >build/m516/host-new.log 2>&1 &
candidate=$!
trap 'kill "$base" "$candidate" 2>/dev/null || true' EXIT
sleep 2
kill -0 "$base" "$candidate"
PORT=8978 node tools/map-516/chapters.cjs base
PORT=8979 node tools/map-516/chapters.cjs new
