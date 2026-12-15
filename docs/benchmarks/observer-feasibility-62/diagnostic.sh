#!/bin/bash
set -euo pipefail
input=$1
e=docs/benchmarks/observer-feasibility-62
for round in 0 1 2; do
    case $round in
       0) order='H J' ;;
       1) order='J H' ;;
       2) order='H J' ;;
    esac
    for arm in $order;do
      case "$arm" in
        H) port=18920 ;;
        J) port=18921 ;;
      esac
      echo "Worker profile $arm $round"
      node docs/benchmarks/observer-integrated-planning/diagnostic.mjs "http://127.0.0.1:$port/" "$input" "$e/raw/profile-$round-$arm.json"
    done
done
