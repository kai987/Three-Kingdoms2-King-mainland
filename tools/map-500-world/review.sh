#!/bin/bash
# Visual regression against the immutable Map 5.0 release candidate.
set -euo pipefail
cd "$(dirname "$0")/../.."
v=docs/verification/map-500-world
b=build/m50w
s=build/m501
t=tools/map-500-world
ref=5bc45d63803ab396059c02f745612b0ce8459634
export PYTHONPATH="$PWD/build/m415/packages:$PWD/build/m413/packages:$PWD/build/m412/packages:$PWD/build/m411/packages:$PWD/build/m410/packages${PYTHONPATH:+:$PYTHONPATH}"
export NODE_PATH="$PWD/build/m426/node_modules:$PWD/build/m325/node_modules${NODE_PATH:+:$NODE_PATH}"
mkdir -p "$s"
git archive "$ref" game/assets/map-426 game/map-gis-data.js game/map-gis.js | tar -xf - -C "$s"
(cd "$s" && shasum -a 256 -c "../../$v/outputs.sha256") >"$s/base.log"
cmp "$s/game/map-gis-data.js" game/map-gis-data.js
cmp "$b/map-gis-data.js" game/map-gis-data.js
# Only additional starting views may differ in the client.
sed -E -e "/^  \['(steppe|plain|han|passes)',/d" -e "/^  \['ganges',/s/,$//" -e "s/for the Map 5.0 landscapes/for the three registered Map 5.0 landscapes/" game/map-gis.js | cmp - "$s/game/map-gis.js"
shasum -a 256 -c "$v/fields.sha256"
python3 -B "$t/motifs.py" before | tee "$s/before.log"
python3 -B "$t/motifs.py" after | tee "$s/after.log"
if [[ "${1:-}" == --stages ]]; then
    for step in relief shore grove bounded; do
        patch -s -o "$s/$step.cpp" "$t/paint.cpp" <"docs/verification/map-501/$step.patch"
        mkdir -p "$s/$step/raw" "$s/$step/tiles"
        # Keep stage output separate from the validated final build.
        sed "s|build/m50w/|build/m501/$step/|g" "$s/$step.cpp" > "$s/$step/paint.cpp"
        sed "s|build/m50w/|build/m501/$step/|g" "$t/encode.cjs" > "$s/$step/encode.cjs"
        for f in "$b"/*.raw "$b"/*.rgb; do
            ln -sf "$PWD/$f" "$s/$step/${f##*/}"
        done
        clang++ -std=c++17 -ffp-contract=off -O3 "$s/$step/paint.cpp" -o "$s/$step/paint"
        "$s/$step/paint"
        node "$s/$step/encode.cjs" encode
        python3 -B "$t/motifs.py" "$step" | tee "$s/$step.log"
    done
fi
