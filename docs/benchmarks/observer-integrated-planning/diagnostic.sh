#!/bin/bash
set -euo pipefail
input=$1
e=docs/benchmarks/observer-integrated-planning
for round in 0 1 2; do
    case $round in
       0) order='A B D C' ;;
       1) order='B C A D' ;;
       2) order='C D B A' ;;
    esac
    for arm in $order;do
      case "$arm" in
        A) port=18870 ;;
        B) port=18871 ;;
        C) port=18872 ;;
        D) port=18873 ;;
      esac
      echo "Worker profile $arm $round"
      node "$e/diagnostic.mjs" "http://127.0.0.1:$port/" "$input" "$e/raw/profile-$round-$arm.json"
    done
done
