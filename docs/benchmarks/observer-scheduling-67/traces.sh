#!/bin/bash
set -euo pipefail
e=docs/benchmarks/observer-scheduling-67
s=$1
for i in 1 2; do
  arms=(K P)
  if [[ $i == 2 ]]; then arms=(P K);fi
  for mode in restore nosave continuous;do
    for arm in "${arms[@]}";do
      case "$arm" in K) port=18970;; P) port=18971;; esac
      url="http://127.0.0.1:$port/"
      rev=$(python3 -B -c 'import json,sys;print(json.load(open(sys.argv[1]))["builds"][sys.argv[2]])' "$e/revisions.json" "$arm")
      curl -fsS "${url}runtime/build.json" | python3 -B -c 'import json,sys;assert json.load(sys.stdin)["commit"]==sys.argv[1]' "$rev"
      echo "$mode $i $arm"
      date
      node docs/benchmarks/observer-stability-66/trace.mjs "$url" "$s/735.json" "$mode" "$e/raw/trace-$arm-$mode-$i.json" paired
    done
  done
done
