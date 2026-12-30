#!/bin/sh
# Run from the repository root, with both commits available locally.
set -eu
mkdir -p build
work=$(mktemp -d build/compare-turns.XXXXXXXX)
trap 'rm -rf "$work"' EXIT
for version in 545 546; do
    case "$version" in
        545) ref=70ce3c735211077b9a4667e758f58577b77ea1aa ;;
        546) ref=00cf16640e0a187a266b17171dc8f02b94ef8b95 ;;
    esac
    tree="$work/$version"
    mkdir "$tree"
    git archive "$ref" source/remake tests/test_remake_transport_safety.py > "$work/engine.tar"
    tar xf "$work/engine.tar" -C "$tree"
    ln -s "$PWD/game" "$tree/game"
    PYTHONPATH="$tree/source:$tree/tests:tests:source" MARCH_CORE_BACKEND=python \
        python3 -B docs/verification/map-546-release/compare_turns.py "$version"
done
