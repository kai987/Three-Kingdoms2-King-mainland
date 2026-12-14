#!/bin/bash
set -euo pipefail
input=$1
e=docs/benchmarks/observer-turn-59
for round in 0 1 2; do
    case $round in
       0) order='E F' ;;
       1) order='F E' ;;
       2) order='E F' ;;
    esac
    for arm in $order;do
      case "$arm" in
        E) port=18890 ;;
        F) port=18891 ;;
      esac
      echo "Worker profile $arm $round"
      node docs/benchmarks/observer-integrated-planning/diagnostic.mjs "http://127.0.0.1:$port/" "$input" "$e/raw/profile-$round-$arm.json"
    done
done
