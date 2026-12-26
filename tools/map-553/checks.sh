#!/bin/sh
set -eu
export PYTHONDONTWRITEBYTECODE=1 PYTHONPATH="source:tests${PYTHONPATH:+:$PYTHONPATH}"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
for suite in map_detail map_navigation map_render_cache map_disasters capacity_ui map_topics; do
  node "tests/test_remake_$suite.cjs"
done
python3 -m unittest test_remake_world_climate test_remake_regional_hazards \
  test_remake_coastal_passage test_remake_world_campaign \
  test_remake_winter_weather test_remake_winter_forecast test_remake_winter_agriculture \
  test_remake_web_build.WebBuildBoundaries.test_gis_cache_key_tracks_world_tiles_and_forts \
  test_remake_web_build.WebBuildBoundaries.test_season_layers_publish_static_assets_and_refuse_stale_art
