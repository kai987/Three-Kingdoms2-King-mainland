# Run in an isolated checkout, starting with original game files and the archived PNGs.
set -euo pipefail
export PYTHONPATH=source
t=tools/turn25
d=docs/verification/turn25
b=build/turn25
mkdir -p "$b/ref" "$b/tiles" "$b/input"
git -C "$(git rev-parse --show-toplevel)" archive b2a0c4828bb0042c55efaabee8c182c87ff9d119 game/assets/court game/assets/officers game/assets/frontier game/officer-paintings.js game/portraits.css source/remake/local_portrait_data.py | tar -xf - -C "$b/input"
cmp "$b/raw/SHA256-raw" "$d/SHA256-raw"
(cd "$b/raw" && shasum -a 256 -c SHA256-raw)
python3 -B "$t/scan.py" before
python3 -B "$t/plan.py"
for key in sheets pitch retry1 retry2 retry3 retry4 retry5; do
  node "$t/refs.cjs" "$key" >"$b/$key.log"
  if [ "$key" = sheets ]; then diff "$d/references.log" "$b/$key.log"
  else diff "$d/$key-refs.log" "$b/$key.log"; fi
done
node "$t/ceremony.cjs"
python3 -B "$t/pack.py" sheets pitch retry1 retry2 retry3 retry4 retry5 > "$b/cuts.log"
python3 -B "$t/choose_portraits.py"
python3 -B "$t/check.py" --similarity
cp "$b/same.json" "$b/near.json" "$d/"
python3 -B "$t/install.py" --apply
python3 -B "$t/balance.py" --apply
python3 -B "$t/scan.py" after
python3 -B "$t/audit.py" >"$b/results.json"
diff "$d/results.json" "$b/results.json"
node "$t/gallery.cjs"
node "$t/review.cjs"
