#!/bin/sh
set -eu
export PYTHONPATH="source:tests:.${PYTHONPATH:+:$PYTHONPATH}"
for test in officer_paintings court_dress portrait_eras portraits imperial_portraits ruler_oils lineage map_delivery civil_portraits mian; do
    node "tests/test_remake_$test.cjs"
done
python3 -B -m unittest test_remake_world_campaign.FrontierIdentities.test_local_pool_and_assets test_remake_web_build test_remake_portraits
