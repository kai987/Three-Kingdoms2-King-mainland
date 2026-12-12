#!/bin/sh
set -eu
e=docs/benchmarks/observer-pymalloc
s=$1
a=http://127.0.0.1:18691/
b=http://127.0.0.1:18692/
c=http://127.0.0.1:18693/
for arm in A B C M; do
  case $arm in
    A) url=$a ;;
    B) url=$b ;;
    C) url=$c ;;
    M) url=http://127.0.0.1:18694/ ;;
  esac
  echo "Diagnostics $arm"
  if [ "$arm" = B ] || [ "$arm" = C ]; then
    node "$e/profile.mjs" "$url" "$s/inputs/720.json" counts "$e/raw/counts-$arm.json" "$2"
  fi
  node "$e/profile.mjs" "$url" "$s/inputs/720.json" phases "$e/raw/phases-$arm.json"
done
python3 -B "$e/bench.py" "$s" "$a" "$b" "$c"
