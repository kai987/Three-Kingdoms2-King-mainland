set -eu
e=docs/benchmarks/observer-negative-lane-optimization
out=$1; base=$2; url=$3
mkdir -p "$out/raw"
for mode in count cost; do
 flag=False; n=3
 if [ "$mode" = count ]; then flag=True; n=1; fi
 { echo "DETAIL=$flag"; cat "$e/price_index.py" "$e/probe.py"; } >"$out/$mode.py"
 for turn in 736 1 181 721; do
  file="$base/inputs/$(printf '%03d' "$((turn-1))").json"; if [ "$turn" = 736 ]; then file="$base/735.json"; fi
  node docs/benchmarks/observer-native-faction-recovery/measure.mjs "$url" "$file" "$out/raw/$mode-$turn.json" "$out/$mode.py" "$n"
 done
done
