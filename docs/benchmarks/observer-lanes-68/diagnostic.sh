#!/bin/bash
set -euo pipefail
input=$1
e=docs/benchmarks/observer-lanes-68
for round in 0 1 2; do
    case $round in
       0) order='K Q' ;;
       1) order='Q K' ;;
       2) order='K Q' ;;
    esac
    for arm in $order;do
      case "$arm" in
        K) port=18980 ;;
        Q) port=18981 ;;
      esac
      echo "Worker profile $arm $round"
      node docs/benchmarks/observer-integrated-planning/diagnostic.mjs "http://127.0.0.1:$port/" "$input" "$e/raw/profile-$round-$arm.json"
    done
done
