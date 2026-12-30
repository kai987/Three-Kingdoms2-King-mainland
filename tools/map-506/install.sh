#!/bin/bash
# Install one preview season only. Never change the active season in a save.
set -euo pipefail
cd "$(dirname "$0")/../.."
z=build/m506
grep -q '^autumn 144 panels and overview' "$z/encode.log"
cp "$z/sprites/"*.webp "$z/autumn/tiles/"*.webp game/assets/map-426/
cp "$z/map-gis-data.js" game/
