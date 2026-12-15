#!/bin/bash
set -euo pipefail
input=$1
e=docs/benchmarks/observer-phase-64
for round in 0 1 2; do
    case $round in
       0) order='K L' ;;
       1) order='L K' ;;
       2) order='K L' ;;
    esac
    for arm in $order;do
      case "$arm" in
        K) port=18940 ;;
        L) port=18941 ;;
      esac
      echo "Worker profile $arm $round"
      node docs/benchmarks/observer-integrated-planning/diagnostic.mjs "http://127.0.0.1:$port/" "$input" "$e/raw/profile-$round-$arm.json"
    done
done
