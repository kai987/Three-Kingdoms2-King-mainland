#!/bin/bash
# From the repository root, with the same locked runtime and Chromium installed.
set -eu -o pipefail
results=docs/verification/map-20
case ${1:-final} in
  initial) candidate=29682642ec2eb733a7d7a89eca33b8677981a3c0;;
  final) candidate=42f3f99414944ca03b260055c9dd7ece6a4e16fe;;
  *) echo "Expected initial or final" >&2; exit 2;;
esac
w=$(mktemp -d)
echo "Outputs: $w"
for pair in base:29f5854cb8bde02ee65c634e8a9394a69314db9a topics:"$candidate"; do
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
  cases=(base:12:"$w/base" topics:12:"$w/topics")
  if [ "$i" = 2 ]; then cases=("${cases[1]}" "${cases[0]}"); fi
  nice -n 10 node tools/browser-tests/disaster-turn.mjs "$w" "${cases[@]}" > "$w/run-$i.jsonl"
done
node "$results/layout.cjs" "$w/topics" "$w/190-01-ma_teng-12.json" > "$w/layout.txt"
python3 -B "$results/report.py" "$w"
