#!/bin/bash
set -euo pipefail
input=$1
e=docs/benchmarks/observer-candidates-61
for round in 0 1 2; do
    case $round in
       0) order='E H' ;;
       1) order='H E' ;;
       2) order='E H' ;;
    esac
    for arm in $order;do
      case "$arm" in
        E) port=18910 ;;
        H) port=18911 ;;
      esac
      echo "Worker profile $arm $round"
      node docs/benchmarks/observer-integrated-planning/diagnostic.mjs "http://127.0.0.1:$port/" "$input" "$e/raw/profile-$round-$arm.json"
    done
done
