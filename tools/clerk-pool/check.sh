#!/bin/sh
set -eu
export PYTHONHASHSEED=0 PYTHONDONTWRITEBYTECODE=1
export PYTHONPATH="source:tests${PYTHONPATH:+:$PYTHONPATH}"
python3 -m unittest -v test_remake_civil_staff test_remake_civil_staff_campaign \
 test_remake_households test_remake_family_ai test_remake_diplomacy test_remake_payroll_defense \
 test_remake_command_books test_remake_command_books_services test_remake_ai_council \
 test_remake_event_transitions test_remake_allied_travel test_remake_campaign \
 test_remake_historical_campaigns.HistoricalCampaignTests.test_runan_counterattacks_and_refuge_commit_once \
 test_remake_clerk_pool test_remake_ci_shards
