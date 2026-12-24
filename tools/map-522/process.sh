#!/bin/sh
set -eu
. tools/map-502/env.sh
b=build/m522
node "$b/import.cjs"
python3 -B "$b/measure.py"
python3 -B "$b/expression.py" tiles
