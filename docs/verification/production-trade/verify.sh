#!/bin/sh
# At repository root. The browser step needs an isolated local test server.
set -eu
export PYTHONPATH=source:tests PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
d=docs/verification/production-trade
out=build/econ
mkdir -p "$out"
shasum -a 256 -c "$d/SHA256SUMS" >/dev/null
python3 -B "$d/borders.py"
shasum -a 256 -c "$d/SHA256SUMS" >/dev/null
python3 -B -m unittest test_remake_production_trade test_remake_domestic test_remake_faction_domestic \
  test_remake_grain_relief test_remake_city_development test_remake_strategy test_remake_households \
  test_remake_command_books test_remake_command_books_services test_remake_ci_scoped_runner \
  test_remake_winter_agriculture test_remake_politics test_remake_ci_scope
for k in strategy command_books order_confirm development_supply_ui; do
    node "tests/test_remake_$k.cjs"
done
sh "$d/legacy.sh"
diff -u "$d/legacy.txt" "$out/original.txt"
for test in paths sample turns; do
    python3 -B "$d/$test.py" >"$out/$test.replay"
    diff -u "$d/$test.txt" "$out/$test.replay"
done
python3 -B "$d/openings.py" >"$out/openings.replay"
for file in "$d/openings.txt" "$out/openings.replay"; do
    cut -d' ' -f1-3,6- "$file" >"$out/$(basename "$file").stable"
done
diff -u "$out/openings.txt.stable" "$out/openings.replay.stable"
node "$d/play.cjs"
gzip -dc "$d/three.jsonl.gz" | python3 -B "$d/compare.py" 3 >"$out/summary.replay"
diff -u "$d/summary.txt" "$out/summary.replay"
