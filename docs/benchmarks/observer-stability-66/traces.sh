#!/bin/bash
set -euo pipefail
e=docs/benchmarks/observer-stability-66
s=${2:-build/bench/base/prior/prior/old}
one(){
 local i=$1 mode=$2 arm=$3 port
 local dest="$e/raw/trace-$arm-$mode-$i.json"
 case $arm in K)port=18960;;N)port=18961;;L)port=18962;;M)port=18963;;*)exit 1;;esac
 test ! -f "$dest"
 [[ "$(curl -fsS http://127.0.0.1:$port/runtime/build.json |python3 -c 'import json,sys;print(json.load(sys.stdin)["commit"])')" == "$(python3 -B -c 'import json,sys;r=json.load(open(sys.argv[1]));print((r["builds"]|r["diagnostics"])[sys.argv[2]])' "$e/revisions.json" "$arm")" ]]
 echo "$mode $i $arm";date;uptime
 node "$e/trace.mjs" "http://127.0.0.1:$port/" "$s/735.json" "$mode" "$dest" "$series"
}
series=$1
for i in 1 2; do
  case $series-$i in
    history-1) arms=(K M L);;
    history-2) arms=(L M K);;
    paired-1) arms=(K N);;
    paired-2) arms=(N K);;
    *) exit 1;;
  esac
  for mode in restore nosave continuous;do
    for arm in "${arms[@]}";do
      j=$i
      if [[ "$series-$arm" == paired-K ]]; then j=$((i+2));fi
      one "$j" "$mode" "$arm"
    done
  done
done
