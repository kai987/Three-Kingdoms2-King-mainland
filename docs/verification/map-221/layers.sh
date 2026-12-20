#!/bin/sh
set -eu
export PYTHONPATH=source:game:tests NODE_PATH="$PWD/tools/browser-tests/node_modules"
export PYTHONDONTWRITEBYTECODE=1
for t in route_geometry map_people map_realms map_topics map_render_cache map_terrain; do
    echo "test_remake_$t"
    node "tests/test_remake_$t.cjs"
done
python3 -B -m unittest -v \
    test_remake_web_build.WebBuildBoundaries.test_regional_map_is_current_and_its_inputs_are_not_published \
    test_remake_web_build.WebBuildBoundaries.test_painted_city_textures_are_published_versioned_and_checked \
    test_remake_web_build.WebBuildBoundaries.test_season_layers_publish_static_assets_and_refuse_stale_art \
    test_remake_web_build.WebBuildBoundaries.test_terrain_image_cache_key_tracks_the_published_bitmap
