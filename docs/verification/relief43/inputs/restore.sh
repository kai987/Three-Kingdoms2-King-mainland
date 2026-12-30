#!/bin/sh
# Run from the root of the isolated evidence checkout, after building the native backend.
set -eu
D=docs/verification/relief43
B=build/relief43
mkdir -p "$B"
cp "$D/archive/options.json" "$B/options.json"
base=$(python3 -c "import json;print(json.load(open('$D/plan.json'))['base'])")
for n in base trial-input revised-input local-input seats-input pay-input fast-input first-input;do
  out=$B/$n
  mkdir "$out"
  git archive "$base" source/remake | tar -xf - -C "$out"
  if [ "$n" != base ];then
    gzip -dc "$D/inputs/$n.diff.gz" | git apply --directory="$out" -
  fi
  (cd "$out" && shasum -a 256 -c "$OLDPWD/$D/inputs/$n.sha256" >/dev/null)
  mkdir -p "$out/build"
  for f in game gis tools docs crates build/march-core;do ln -s "$PWD/$f" "$out/$f";done
  echo "$n verified"
done
