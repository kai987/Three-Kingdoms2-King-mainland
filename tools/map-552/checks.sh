#!/bin/sh
set -eu
export PYTHONPATH="source:tests${PYTHONPATH:+:$PYTHONPATH}" PYTHONDONTWRITEBYTECODE=1
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
for test in loading_cover map_navigation map_detail map_topics map_disasters map_extent map_realms map_history map_harbours map_grain map_people; do
    echo "$test"
    node "tests/test_remake_${test}.cjs"
done
python3 -B -m unittest test_remake_map_presentation
