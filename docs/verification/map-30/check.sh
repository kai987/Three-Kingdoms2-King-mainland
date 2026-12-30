set -ex
export PYTHONPATH=source:game:tests
mkdir -p build/m30
shasum -a 256 -c docs/verification/map-30/geometry.sha256
python3 -B game/build_land_chart.py --check
node game/build_map_bridges.cjs --geographic --check
node game/render_regional_map.cjs --check
node game/render_seasons.cjs --check
for f in tests/test_remake_map*.cjs tests/test_remake_road_paths.cjs; do node "$f";done
python3 -B -m unittest test_remake_web_build test_remake_map_presentation
node tools/browser-tests/node_modules/@playwright/test/cli.js test --config tools/browser-tests/playwright.config.mjs --workers=2 --reporter=list -g 'dated Xiaopei|World campaign|city road beds|Map 2.1 realm'
node docs/verification/map-30/seams.cjs
node docs/verification/map-30/capture.cjs
