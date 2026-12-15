#!/bin/bash
set -euo pipefail
input=$1
e=docs/benchmarks/observer-stability-66
for round in 0 1 2; do
    case $round in
       0) order='K N' ;;
       1) order='N K' ;;
       2) order='K N' ;;
    esac
    for arm in $order;do
      case "$arm" in
        K) port=18960 ;;
        N) port=18961 ;;
      esac
      echo "Worker profile $arm $round"
      node docs/benchmarks/observer-integrated-planning/diagnostic.mjs "http://127.0.0.1:$port/" "$input" "$e/raw/profile-$round-$arm.json"
    done
done
