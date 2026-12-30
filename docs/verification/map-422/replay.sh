#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/../../.."
v=docs/verification/map-422
b=build/m422
s=tools/map-422
mkdir -p "$b/public"
shasum -a 256 -c "$v/SHA256SUMS"
export PYTHONPATH="$PWD/build/m415/packages:$PWD/build/m413/packages:$PWD/build/m412/packages:$PWD/build/m411/packages:$PWD/build/m410/packages"
baseline(){
    shasum -a 256 -c docs/verification/map-421/outputs.sha256 || return 1
    for i in {410..420}; do shasum -a 256 -c docs/verification/map-"$i"/outputs.sha256 || return 1; done
    python3 -B -c 'import shapely,numpy,fiona,scipy'
}
if ! baseline >/dev/null; then
    stage=$(mktemp -d "$b/source.XXXXXX")
    git archive 5cbc526d0c4c5f1540a96436ca0ba1a3db5ffe17 | tar -xf - -C "$stage"
    # Older replays recursively call git archive from an extracted tree.
    # Resolve those exact revisions from the real repository root.
    repo=$PWD
    export repo
    git(){
        if [[ "$1" == archive ]]; then command git -C "$repo" "$@"
        else command git "$@"
        fi
    }
    export -f git
    (cd "$stage" && docs/verification/map-421/replay.sh)
    unset -f git
    for i in {410..421}; do
        mkdir -p build/m"$i"
        cp -R "$stage/build/m$i/." build/m"$i/"
    done
    baseline
fi
download(){
    if [[ ! -s "$1" ]]; then
        curl -fL --retry 3 "$2" -o "$1.part"
        mv "$1.part" "$1"
    fi
}
for name in land rivers_lake_centerlines lakes; do
    download "build/m421/$name.zip" "https://naturalearth.s3.amazonaws.com/10m_physical/ne_10m_$name.zip"
done
download "$b/asia.zip" https://data.hydrosheds.org/file/HydroRIVERS/HydroRIVERS_v10_as_shp.zip
download "$b/width.zip" https://zenodo.org/records/1297434/files/GRWL_summaryStats_V01.01.zip
shasum -a 256 -c "$v/inputs.sha256"
python3 -B "$s/build.py"
python3 -B "$s/verify.py" >"$b/verify.txt"
diff -u "$v/verify.txt" "$b/verify.txt"
shasum -a 256 -c "$v/outputs.sha256"
if [[ ! -x tools/browser-tests/node_modules/.bin/playwright ]]; then npm ci --prefix tools/browser-tests; fi
tools/browser-tests/node_modules/.bin/playwright install chromium
export PORT=18984 REQUIRE_420=1 REQUIRE_419=1 LAN= REQUIRE_417=1 REQUIRE_418=1
node tools/map-416/serve.cjs >"$b/test-server.log" &
pid=$!
trap 'kill "$pid" 2>/dev/null || true' EXIT
for i in {1..50}; do
    kill -0 "$pid"
    if curl -fs "http://127.0.0.1:$PORT/" >/dev/null; then break; fi
    sleep .1
done
kill -0 "$pid"
node "$s/test.cjs" >"$b/browser.txt"
diff -u "$v/browser.txt" "$b/browser.txt"
node tools/map-421/test.cjs >"$b/national.txt"
diff -u docs/verification/map-421/browser.txt "$b/national.txt"
node tools/map-416/test.cjs >"$b/original.txt"
diff -u docs/verification/map-420/browser.txt "$b/original.txt"
git diff --exit-code 5cbc526d0c4c5f1540a96436ca0ba1a3db5ffe17 -- game
cat "$b/browser.txt" "$b/national.txt" "$b/original.txt"
