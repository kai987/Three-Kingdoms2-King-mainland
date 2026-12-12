#!/bin/sh
set -eu
base=$1
e=docs/benchmarks/observer-compiler
shift
for arm in "$@"; do
 case "$arm" in
  A) port=18701 ;;
  B) port=18702 ;;
  L) port=18703 ;;
  P) port=18704 ;;
  *) exit 2 ;;
 esac
 for turn in 736 721 181 1; do
   file="$base/inputs/$(printf '%03d' "$((turn-1))").json"
   if [ "$turn" = 736 ]; then file="$base/735.json"; fi
   echo "$arm $turn"
   node docs/benchmarks/observer-pyodide-runtime/receipts.mjs http://127.0.0.1:"$port"/ "$file" malloc "$e/raw/$turn-$arm.json"
 done
done
