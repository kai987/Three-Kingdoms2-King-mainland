#!/bin/bash
set -euo pipefail
input=$1
e=docs/benchmarks/observer-offers-65
for round in 0 1 2; do
    case $round in
       0) order='K M' ;;
       1) order='M K' ;;
       2) order='K M' ;;
    esac
    for arm in $order;do
      case "$arm" in
        K) port=18950 ;;
        M) port=18951 ;;
      esac
      echo "Worker profile $arm $round"
      node docs/benchmarks/observer-integrated-planning/diagnostic.mjs "http://127.0.0.1:$port/" "$input" "$e/raw/profile-$round-$arm.json"
    done
done
