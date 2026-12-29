#!/bin/bash
# Run from the root. Pass the address of a disposable local Python server.
set -eu
export PYTHONPATH=source:tests:tools/economy-balance
export PYTHONDONTWRITEBYTECODE=1
out="${2:-build/council-25}"
mkdir -p "$out"
for test in tests/test_remake_*.cjs; do
 node "$test"
 echo "OK $test"
done > "$out/node.log"
python3 -B -m unittest -q \
 test_remake_web_build.WebReleaseArtifact.test_html_asset_versions_match_the_exact_release_files \
 test_remake_web_build.WebBuildBoundaries.test_server_allowlist_does_not_publish_private_config_or_history \
 test_remake_web_build.WebBuildBoundaries.test_district_water_must_follow_the_routing_grid \
 test_remake_web_build.WebBuildBoundaries.test_regional_map_is_current_and_its_inputs_are_not_published \
 test_remake_web_build.WebBuildBoundaries.test_painted_city_textures_are_published_versioned_and_checked \
 test_remake_web_build.WebBuildBoundaries.test_terrain_image_cache_key_tracks_the_published_bitmap
node tools/council-25/maps.cjs "${1:-http://127.0.0.1:18826/}" "$out/map"
node tools/council-25/verify.cjs "${1:-http://127.0.0.1:18826/}" "$out"
node tools/council-25/gallery.cjs "$out"
