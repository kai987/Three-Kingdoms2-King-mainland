#!/bin/sh
set -eu
export PYTHONPATH="source:tests:.${PYTHONPATH:+:$PYTHONPATH}"
for name in officer_paintings portraits portrait_eras imperial_portraits ruler_oils court_dress lineage map_delivery; do
    node "tests/test_remake_$name.cjs"
done
python3 -B -m unittest test_remake_web_build test_remake_portraits
