#!/bin/sh
set -eu
. tools/map-502/env.sh
python3 -B tools/map-524/prepare.py
node build/m524/import.cjs
python3 -B build/m524/measure.py
