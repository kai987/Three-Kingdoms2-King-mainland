#!/bin/bash
set -euo pipefail
input=$1
e=docs/benchmarks/observer-enumeration
for round in 0 1 2; do
    case $round in
       0) order='A D E' ;;
       1) order='D E A' ;;
       2) order='E A D' ;;
    esac
    for arm in $order;do
      case "$arm" in
        A) port=18880 ;;
        D) port=18881 ;;
        E) port=18882 ;;

      esac
      echo "Worker profile $arm $round"
      node docs/benchmarks/observer-integrated-planning/diagnostic.mjs "http://127.0.0.1:$port/" "$input" "$e/raw/profile-$round-$arm.json"
    done
done
