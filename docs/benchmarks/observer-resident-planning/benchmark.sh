#!/bin/sh
set -eu
base=$1
control=$2
candidate=$3
here=docs/benchmarks/observer-resident-planning
out="$here/raw"
gate=docs/benchmarks/observer-native-faction-recovery/gate.sh
host() {
  python3 -B - "$1" >> "$out/host.jsonl" <<'PY'
import json,os,sys,time
print(json.dumps(dict(step=sys.argv[1],utc_ns=time.time_ns(),load=os.getloadavg(),cpus=os.cpu_count())))
PY
}
python3 -B "$here/verify.py" --parity > /dev/null
test ! -e "$out/windows.jsonl"
host before-windows
echo "Measuring consecutive commands"
node tools/browser-tests/compare-supply-windows.mjs "$control" "$candidate" "$base/inputs/000.json" "$base/inputs/180.json" "$base/inputs/720.json" "$base/735.json" > "$out/windows.jsonl"
host after-windows
for turn in 736 721 181 1; do
  file="$base/inputs/$(printf '%03d' "$((turn-1))").json"
  if [ "$turn" = 736 ]; then file="$base/735.json"; fi
  mkdir "$out/$turn"
  echo "Measuring turn $turn"
  host "before-$turn"
  sh "$gate" screen "$file" "$out/$turn" "$control" "$candidate"
  host "after-$turn"
  if [ "$turn" = 736 ] && python3 -B -c 'import sys,json;sys.exit(not json.load(open(sys.argv[1]))["passed"])' "$out/$turn/screen.json"; then
    echo 'Confirming July'
    sh "$gate" confirm "$file" "$out/$turn" "$control" "$candidate"
    host after-confirm
  fi
done
echo "Timing complete"
sed "s|out=docs/benchmarks/observer-allocations/raw|out=$out|" docs/benchmarks/observer-allocations/recovery.sh | sh -s -- "$base" "$control" "$candidate"
python3 -B "$here/verify.py" > "$here/results.json"
