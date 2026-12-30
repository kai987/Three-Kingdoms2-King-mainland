set -ex
export PYTHONPATH=source:game:tests
shasum -a 256 -c docs/verification/map-361/inputs.sha256
for f in tests/test_remake_map*.cjs tests/test_remake_road_paths.cjs; do node "$f"; done
python3 -B -m unittest test_remake_web_build test_remake_map_presentation
