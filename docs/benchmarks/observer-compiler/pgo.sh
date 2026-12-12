#!/bin/bash
set -eu
d=build/pyodide-43
e=docs/benchmarks/observer-compiler
p=build/pyodide-42
prof=build/cython-pilot/emsdk/upstream/bin/llvm-profdata
node "$e/train.mjs" http://127.0.0.1:18705/ "$d"
"$prof" merge "$d/843001.profraw" "$d/843002.profraw" -o "$d/train.profdata"
"$prof" show "$d/train.profdata" > "$d/summary.txt"
"$prof" show --counts --function=_PyEval_EvalFrameDefault "$d/train.profdata" > "$d/eval.txt"
bash "$e/compile.sh" P > "$d/P.log" 2>&1
bash "$e/link.sh" P > "$d/link-P.log" 2>&1
python3 -B "$e/export.py" "$p" P
