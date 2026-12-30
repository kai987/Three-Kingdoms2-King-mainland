#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/../.."
source tools/map-502/env.sh
z=build/m512
t=tools/map-512
python3 -B "$t/affected.py"
cut -f3 "$z/selection.tsv" | sort | uniq -c
python3 -B "$t/compile.py"
"$z/core" 78 79 77 91 92 93 94 2>"$z/pilot.log"
node "$t/pilot.cjs"
"$z/core" $(awk '$3=="core" && $1!=78 && $1!=79 && $1!=77 && ($1<91||$1>94){print $1}' "$z/selection.tsv") 2>"$z/core.log"
"$z/rim" $(awk '$3=="rim"{print $1}' "$z/selection.tsv") 2>"$z/rim.log"
