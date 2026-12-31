#!/bin/sh
# Run after the map-507 DEM has been reconstructed. No geodata is written back.
set -eu
cd "$(dirname "$0")/../.."
mkdir -p build/oil-ui
python3 - <<'PY'
from pathlib import Path
import rasterio
import numpy as np

directory = Path("docs/verification")
with rasterio.open(directory / "map-554/water.tif") as grid:
    water = grid.read(1)
    for patch in ("map-564/guangxin.tif", "punjab/punjab.tif", "estuary/delta.tif", "river64/rivers.tif"):
        with rasterio.open(directory / patch) as part:
            i, j = grid.index(*part.xy(0, 0))
            water[i:i+part.height, j:j+part.width] = part.read(1)
assert water.shape == (16800, 17472)
cells = water.reshape(4200, 4, 4368, 4)
# Mixed half-units are protected banks. Never place paint on them.
assert water.max() == 1
(cells.min(axis=(1,3)) + cells.max(axis=(1,3))).tofile("build/oil-ui/water.bin")
PY
node tools/oil-ui/lambert.cjs
c++ -std=c++17 -O3 tools/oil-ui/relief.cpp $(pkg-config --cflags --libs libwebp) -o build/oil-ui/relief
build/oil-ui/relief
