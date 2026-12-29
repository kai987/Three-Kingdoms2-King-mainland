#!/usr/bin/env bash
set -eu
source tools/map-502/env.sh
export PYTHONPATH="source:tests:$PYTHONPATH"
case "$1" in
 mechanics)
    python3 -B -m unittest test_remake_civil_staff_campaign test_remake_households test_remake_generated_officers test_remake_clerk_pool test_remake_family_ages test_remake_family_ai test_remake_family_changes
    ;;
 art)
    python3 -B -m unittest test_remake_civil_staff test_remake_portrait_static test_remake_civil_portrait_static test_remake_retainer_portraits test_remake_portraits
    ;;
 campaign)
    python3 -B -m unittest test_remake_world_campaign
    ;;
 *) exit 2 ;;
esac
