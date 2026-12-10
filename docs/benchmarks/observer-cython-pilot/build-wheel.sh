#!/bin/sh
# Run from the repository root after activating the pinned SDK and Python venv.
set -eu
: "${PYODIDE_XBUILDENV_PATH:?Set the path to the installed 314.0.7 xbuildenv}"
root=$(pwd)
dest=${1:-"$root/build/cython-pilot/pkg"}
mkdir -p "$dest/remake"
cp "$root/docs/benchmarks/observer-cython-pilot/setup.py" "$root/docs/benchmarks/observer-cython-pilot/pyproject.toml" "$dest/"
for name in transport_candidates granary_planning regional_procurement; do
 cp "$root/source/remake/$name.py" "$dest/remake/"
done
cd "$dest"
pyodide build --no-isolation
