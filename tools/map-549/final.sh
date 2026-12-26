#!/bin/sh
set -eu
export PYTHONPATH=source:tests PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
python3 -B -m unittest -v test_remake_battle_command test_remake_company_orders test_remake_historical_governors \
    test_remake_general_tactic_campaign test_remake_save_transfer test_remake_ten_day_calendar test_remake_logistics
for group in battle_command treasury siege_ui battle_controls battle_fit save_transfer; do
    node "tests/test_remake_$group.cjs"
done
python3 -B -m unittest -v test_remake_training test_remake_faction_domestic test_remake_treasures \
    test_remake_transport_infrastructure.InfrastructureTests.test_command_retry_books_and_march_exclusion \
    test_remake_transport_infrastructure.InfrastructureTests.test_real_custody_per_batch_ledger_and_returns
