#!/bin/bash
# From the already rendered game survey, rebuild all current GIS views in isolation.
set -euo pipefail
cd "$(dirname "$0")/../.."
source tools/map-502/env.sh
b=build/m502
mkdir -p "$b"
python3 -Bu tools/map-502/build.py | tee "$b/build.txt"
python3 -Bu tools/map-502/verify.py "$b/staging" | tee "$b/verify.txt"
if [[ -d "$b/public" ]]; then
    if [[ -e "$b/previous" ]]; then
        echo "Previous GIS switch interrupted. Inspect build/m502/previous before retrying." >&2
        exit 1
    fi
    mv "$b/public" "$b/previous"
fi
if mv "$b/staging" "$b/public"; then
    rm -rf "$b/previous"
elif [[ -d "$b/previous" ]]; then
    mv "$b/previous" "$b/public"
    exit 1
else
    exit 1
fi
