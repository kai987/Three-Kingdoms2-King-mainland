#!/bin/bash
# Run at the repository root with the locked Chromium and web dependencies installed.
set -eu -o pipefail
dir=docs/verification/map-21
w=$(mktemp -d)
echo "Outputs: $w"
cp "$dir/versions.json" "$w/"
for tag in base realms; do
  sha=$(python3 -B -c 'import json,sys;print(json.load(open(sys.argv[1]))[sys.argv[2]]["commit"])' "$w/versions.json" "$tag")
  dest="$w/$tag-src"
  mkdir -p "$dest"
  git archive "$sha" game source art tools/web-runtime | tar -x -C "$dest"
  if [ -d build/march-core ]; then
    mkdir -p "$dest/build"
    cp -R build/march-core "$dest/build/"
  fi
  cp -R tools/web-runtime/node_modules "$dest/tools/web-runtime/"
  GITHUB_SHA="$sha" nice -n 10 python3 -B "$dest/game/build_web.py" --output "$w/$tag"
done
node "$dir/coverage.cjs" > "$w/coverage.jsonl"
cmp "$dir/coverage.jsonl" "$w/coverage.jsonl"
env PYTHONPATH=source:tests nice -n 10 python3 -B docs/verification/disaster-111/inputs.py "$w"
for i in 1 2 3; do
  cases=(base:12:"$w/base" realms:12:"$w/realms")
  if [ "$i" = 2 ]; then cases=("${cases[1]}" "${cases[0]}"); fi
  nice -n 10 node tools/browser-tests/disaster-turn.mjs "$w" "${cases[@]}" > "$w/run-$i.jsonl"
done
nice -n 10 node "$dir/first-draw.cjs" "$w/realms" "$w/190-01-ma_teng-12.json" > "$w/first-draw.jsonl"
python3 -B "$dir/report.py" "$w"
