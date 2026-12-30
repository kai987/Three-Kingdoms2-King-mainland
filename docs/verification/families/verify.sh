#!/bin/sh
# Run at repository root. The browser tests assume the local game is running.
set -eu
export PYTHONPATH=source:tests PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
mkdir -p build/family
d=docs/verification/families
shasum -a 256 -c "$d/art.sha256" >/dev/null
python3 -B -m unittest test_remake_households test_remake_historical_campaigns test_remake_historical_succession test_remake_succession_depositions test_remake_strategy test_remake_civil_staff test_remake_civil_staff_campaign test_remake_domestic test_remake_faction_domestic test_remake_ci_scope test_remake_ci_scoped_runner test_remake_civil_portrait_static test_remake_world_campaign.FrontierIdentities
for name in strategy civil_staff portraits events dialogue diplomacy_ui command_books order_confirm; do
    node "tests/test_remake_$name.cjs"
done
python3 -B "$d/month.py" >build/family/month.txt
diff -u "$d/month.txt" build/family/month.txt
python3 -B "$d/openings.py" >build/family/openings.tsv
diff -u "$d/openings.tsv" build/family/openings.tsv
node "$d/play.cjs"
node "$d/gallery.cjs"
