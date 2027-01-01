#!/bin/bash
set -euo pipefail
export PYTHONPATH=source:tests:tools/ci
script=$(cd "$(dirname "$0")" && pwd)/measure-gc.py
for backend in python rust; do
  for threshold in 0 36000 36000 0; do
    MARCH_CORE_BACKEND="$backend" python3 -B "$script" "$threshold" operations
  done
done
