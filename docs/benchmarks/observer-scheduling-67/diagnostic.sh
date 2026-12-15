#!/bin/bash
set -euo pipefail
input=$1
e=docs/benchmarks/observer-scheduling-67
for round in 0 1 2; do
    case $round in
       0) order='K P' ;;
       1) order='P K' ;;
       2) order='K P' ;;
    esac
    for arm in $order;do
      case "$arm" in
        K) port=18970 ;;
        P) port=18971 ;;
      esac
      echo "Worker profile $arm $round"
      node docs/benchmarks/observer-integrated-planning/diagnostic.mjs "http://127.0.0.1:$port/" "$input" "$e/raw/profile-$round-$arm.json"
    done
done
