#!/bin/bash
set -euo pipefail
input=$1
e=docs/benchmarks/observer-transport-60
for round in 0 1 2; do
    case $round in
       0) order='E G' ;;
       1) order='G E' ;;
       2) order='E G' ;;
    esac
    for arm in $order;do
      case "$arm" in
        E) port=18900 ;;
        G) port=18901 ;;
      esac
      echo "Worker profile $arm $round"
      node docs/benchmarks/observer-integrated-planning/diagnostic.mjs "http://127.0.0.1:$port/" "$input" "$e/raw/profile-$round-$arm.json"
    done
done
