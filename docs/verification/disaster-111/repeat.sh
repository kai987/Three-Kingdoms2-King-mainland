#!/bin/bash
# Run at the repository root with the locked Playwright Chromium and web runtime installed.
set -eu -o pipefail
w=$(mktemp -d)
echo "Outputs: $w"
for pair in main:75a71c3d6824f242947984ba375175c7d595620a original:f41b56609b112bcad6094b4f441ff4c44ff903c6 final:97dd54b452145adf71d214bcddee9ceb29c34740; do
  tag=${pair%%:*}
  sha=${pair#*:}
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
env PYTHONPATH=source:tests nice -n 10 python3 -B docs/verification/disaster-111/inputs.py "$w"
for i in 1 2 3; do
  case $i in
   1) cases=(main:0:"$w/main" before:12:"$w/original" optimized:12:"$w/final" off:0:"$w/original" newoff:0:"$w/final");;
   2) cases=(newoff:0:"$w/final" off:0:"$w/original" optimized:12:"$w/final" before:12:"$w/original" main:0:"$w/main");;
   3) cases=(optimized:12:"$w/final" main:0:"$w/main" newoff:0:"$w/final" before:12:"$w/original" off:0:"$w/original");;
  esac
  node tools/browser-tests/disaster-turn.mjs "$w" "${cases[@]}" > "$w/final-$i.jsonl"
done
for rev in original final; do
  env PYTHONPATH="$w/$rev-src/source" nice -n 10 python3 -B docs/verification/disaster-111/parity.py "$w" > "$w/$rev-states.jsonl"
done
cmp "$w/original-states.jsonl" "$w/final-states.jsonl"
python3 -B docs/verification/disaster-111/report.py "$w"
