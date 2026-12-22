set -ex
export PYTHONPATH=source:game:tests
d=docs/verification/map-35
shasum -a 256 -c "$d/geometry.sha256"
python3 -B game/build_land_chart.py --check
node game/build_map_bridges.cjs --geographic --check
node game/render_regional_map.cjs --check
node game/render_seasons.cjs --check
for f in tests/test_remake_map*.cjs tests/test_remake_road_paths.cjs; do node "$f";done
python3 -B -m unittest test_remake_web_build test_remake_map_presentation
