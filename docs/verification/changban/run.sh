#!/bin/sh
# From repository root, with the same Python and game data for both trees.
set -eu
baseline=8ef71e32e2b644341f4dcc397a8e905ccab09a20
out=${1:?specify an empty output directory}
mkdir -p "$out"
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
git archive "$baseline" source/remake | tar -x -C "$tmp"
ln -s "$PWD/game" "$tmp/game"
for tag in A1 B1 B2 A2 A3 B3; do
    case $tag in
        A*) src="$tmp/source";;
        B*) src="$PWD/source";;
    esac
    echo "$tag"
    MARCH_CORE_BACKEND=python PYTHONPATH="$src" python3 -B docs/verification/changban/bench.py >"$out/$tag.jsonl"
done
python3 -B docs/verification/changban/report.py "$out"
