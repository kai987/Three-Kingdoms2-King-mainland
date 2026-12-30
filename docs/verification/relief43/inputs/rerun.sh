#!/bin/sh
# Replay frozen inputs in a clean archive checkout with the native engine installed.
set -eu
B=build/relief43
D=docs/verification/relief43
export PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0 MARCH_CORE_BACKEND=rust
node tools/kin38/rules.cjs | cmp - "$D/archive/options.json"
sh "$D/inputs/restore.sh"
observer() {
  code=$1
  arm=$2
  opts=$3
  shift 3
  PYTHONPATH="$B/$code/source:tests" RELIEF_OPTIONS="$opts" python3 tools/relief43/run.py "$arm" "${WORKERS:-4}" "$@"
}
observer base control '{}'
observer trial-input supply '{"opening_reserves":1}' 209-06 212-06
observer trial-input trial '{"opening_reserves":1,"district_relief":true}' 207-09 209-06 212-06
observer revised-input revised '{"opening_reserves":1,"district_relief":true}'
observer local-input local '{"opening_reserves":2}' 191-10 279-11
observer local-input rescue '{"district_relief":true}' 209-06 212-06
observer seats-input seats '{}' 279-11
observer pay-input pay '{"opening_reserves":2}' 209-06 210-11
PYTHONPATH=$B/revised-input/source:tests python3 tools/relief43/openings.py 1
mkdir -p "$B/pay-openings" "$B/fast"
cp "$B/options.json" "$B/pay-openings/"
cp "$B/options.json" "$B/fast/"
ln -s ../control "$B/fast/control"
for seed in 18402 20810; do
  PYTHONPATH=$B/local-input/source:tests python3 tools/relief43/openings.py 2 "$seed"
  PYTHONPATH=$B/pay-input/source:tests python3 "$D/inputs/pay-census.py" 2 "$seed" "$B/pay-openings"
done
for code in base fast-input;do
  PYTHONPATH=$B/$code/source:tests python3 "$D/inputs/freight.py" "$B" >"$B/freight-$code.jsonl"
done
for t in 99 153;do
  CANDIDATE_SOURCE="$B/first-input/source" python3 "$D/inputs/bench.py" "$B/base/source" "$B" "$t"
  CANDIDATE_SOURCE="$B/fast-input/source" python3 "$D/inputs/bench.py" "$B/base/source" "$B/fast" "$t"
done
python3 "$D/inputs/paired.py" "$B/base/source" "$B/fast-input/source" "$B" "$B"
python3 tools/relief43/report.py "$B" >"$B/results.json"
