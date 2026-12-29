#!/bin/sh
# From the repository root. See docs/verification/marriage-affinity for the pinned inputs.
set -eu
export PYTHONHASHSEED=0 PYTHONDONTWRITEBYTECODE=1
export PYTHONPATH=source:tests:tools/economy-balance
d=build/marriage-affinity
mkdir -p "$d"
sh tools/officer-bonds/check.sh
python3 -m unittest -v test_remake_civic test_remake_clerk_pool test_remake_civil_staff_campaign \
    test_remake_civil_staff test_remake_equipment_campaign test_remake_equipment \
    test_remake_historical_campaigns test_remake_historical_succession test_remake_succession_depositions \
    test_remake_logistics test_remake_logistics_v2 >"$d/extended.log" 2>&1 || {
    tail -30 "$d/extended.log"
    exit 1
}
tail -4 "$d/extended.log"
python3 tools/officer-bonds/openings.py >"$d/openings.jsonl"
diff -u docs/verification/marriage-affinity/openings.jsonl "$d/openings.jsonl"
for group in strategy order_confirm equipment civil_staff; do
    node "tests/test_remake_$group.cjs"
done
python3 tools/officer-bonds/captive.py
python3 -B game/build_web.py --output "$d/site"
python3 -m http.server 18372 -b 127.0.0.1 -d "$d/site" >"$d/http.log" 2>&1 &
server=$!
trap 'kill "$server" 2>/dev/null || true' EXIT
sleep 1
kill -0 "$server"
node tools/officer-bonds/marriage.mjs http://127.0.0.1:18372/
