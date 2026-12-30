#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/../../.."
v=docs/verification/map-426
b=build/m426
s=tools/map-426
base=1aa1803607848770c1f56532267319aaf25315b3
mkdir -p "$b/public" game/assets/map-426
shasum -a 256 -c "$v/SHA256SUMS"
export PYTHONPATH="$PWD/source:$PWD/tools/map-421:$PWD/tools/map-423:$PWD/build/m415/packages:$PWD/build/m413/packages:$PWD/build/m412/packages:$PWD/build/m411/packages:$PWD/build/m410/packages"
baseline(){
    shasum -a 256 -c docs/verification/map-425/outputs.sha256 || return 1
    test -e build/m420/public/atlas.json && test -e build/m421/register.json || return 1
    python3 -B -c 'import numpy,rasterio,scipy,shapely,fiona,cv2,skimage,networkx'
}
if ! baseline >/dev/null; then
    stage=$(mktemp -d "$b/source.XXXXXX")
    git archive "$base" | tar -xf - -C "$stage"
    (cd "$stage" && docs/verification/map-425/replay.sh)
    for i in {410..425}; do
        mkdir -p build/m"$i"
        cp -R "$stage/build/m$i/." build/m"$i/"
    done
    baseline
fi
shasum -a 256 -c "$v/inputs.sha256"
export NODE_PATH="$PWD/$b/node_modules:$PWD/build/m325/node_modules"
if ! node -e "if(require('sharp').versions.sharp!=='0.35.6')process.exit(1)" 2>/dev/null; then
    npm install --prefix "$b" --no-save sharp@0.35.6
fi
python3 -B "$s/dem.py"
diff -u "$v/dem.sha256" "$b/dem.sha256"
python3 -B "$s/atlas.py"
python3 -B "$s/frontier.py" >"$b/extra.log"
python3 -B "$s/compile.py"
python3 -B "$s/fields.py" >"$b/fields.txt"
python3 -B "$s/peaks.py" >"$b/peaks.txt"
for n in 0 1 2 3; do
    node "$s/terrain.cjs" "$n" >"$b/art$n.log" &
    jobs426[$n]=$!
done
for pid in "${jobs426[@]}"; do wait "$pid"; done
node "$s/terrain.cjs"
shasum -a 256 -c "$v/outputs.sha256"
python3 -B "$s/verify.py" >"$b/verify.txt"
node "$s/runtime.cjs" >"$b/runtime.txt"
for name in extra.log fields.txt peaks.txt runtime.txt verify.txt unpaired.json; do diff -u "$v/$name" "$b/$name"; done
if [[ ! -x tools/browser-tests/node_modules/.bin/playwright ]]; then npm ci --prefix tools/browser-tests; fi
tools/browser-tests/node_modules/.bin/playwright install chromium
python3 -B game/build_web.py --output "$b/site"
export GIS_PORT=18992 PORT=18993 LAN=
PORT=$GIS_PORT node tools/map-416/serve.cjs >"$b/gis-host.log" &
gis=$!
TK2_STATIC_TEST_PORT=$PORT node tests/browser_static_server.mjs "$b/site" >"$b/game-host.log" &
web=$!
trap 'kill "$gis" "$web" 2>/dev/null || true' EXIT
for i in {1..50}; do
    kill -0 "$gis" "$web"
    if curl -fsI "http://127.0.0.1:$GIS_PORT/world.json" >/dev/null && curl -fsI "http://127.0.0.1:$PORT/Three-Kingdoms2-King-mainland/" >/dev/null; then break; fi
    sleep .1
done
kill -0 "$gis" "$web"
node "$s/live.cjs"
node "$s/switch.cjs"
PORT=$GIS_PORT node tools/map-425/test.cjs
bash docs/verification/map-412/regression.sh
node tests/test_remake_map_military.cjs
PYTHONPATH=source:game:tests python3 -B -m unittest test_remake_map_military test_remake_march_preview
