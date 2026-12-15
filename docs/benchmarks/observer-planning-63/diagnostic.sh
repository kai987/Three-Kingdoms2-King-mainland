#!/bin/bash
set -euo pipefail
input=$1
e=docs/benchmarks/observer-planning-63
for round in 0 1 2; do
    case $round in
       0) order='H K' ;;
       1) order='K H' ;;
       2) order='H K' ;;
    esac
    for arm in $order;do
      case "$arm" in
        H) port=18930 ;;
        K) port=18931 ;;
      esac
      echo "Worker profile $arm $round"
      node docs/benchmarks/observer-integrated-planning/diagnostic.mjs "http://127.0.0.1:$port/" "$input" "$e/raw/profile-$round-$arm.json"
    done
done
