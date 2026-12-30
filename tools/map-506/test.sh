#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/../.."
source tools/map-502/env.sh
cmp build/m506/map-gis-data.js game/map-gis-data.js
for f in build/m506/{autumn/tiles,sprites}/*.webp; do cmp "$f" "game/assets/map-426/${f##*/}"; done
python3 -B tools/map-506/tiers.py
node tools/map-506/roads.cjs
node tools/map-426/runtime.cjs
python3 -B tools/map-504/check.py
for suite in detail navigation render_cache chronology harbours military trails realms boundaries; do
    node "tests/test_remake_map_$suite.cjs"
done
node tests/test_remake_world_chart.cjs
node tests/test_remake_loading_cover.cjs
python3 -B -m unittest tests.test_remake_web_build.WebBuildBoundaries.test_gis_cache_key_tracks_world_tiles_and_forts tests.test_remake_web_build.EventSceneStaticBoundaries.test_historical_covers_have_distinct_previews_and_4k_art_at_both_entry_points
node - <<'JS'
const {gisCastles}=require('./game/map-landscape.js');
const sharp=require('sharp'),assert=require('node:assert/strict');
(async()=>{
 for(const name of ['outpost','normal','large','giant']){
  const group=gisCastles.split('<g id="fort-'+name+'">')[1].split('</g>')[0];
  const [,x,y,w,h]=group.match(/ x="([^"]+)" y="([^"]+)" width="([^"]+)" height="([^"]+)"/).map(Number);
  const file=await sharp('game/assets/map-426/'+name+'.webp').metadata();
  assert.equal(w,h);
  assert.equal(x,-w/2);assert.equal(y,-h/2);
  assert.equal(file.width/w,16);assert.equal(file.height/h,16);
  console.log(name,w,h,file.width,file.height,'centred at 16 px/unit');
 }
})().catch(err=>{console.error(err);process.exitCode=1});
JS
