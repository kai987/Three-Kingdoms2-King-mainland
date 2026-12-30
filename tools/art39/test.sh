#!/usr/bin/env bash
# Run from the project root after installing the selected files.
set -eu
source tools/map-502/env.sh
for suite in mian portraits civil_portraits portrait_eras officer_paintings imperial_portraits events dialogue loading_cover civil_staff court_dress battle_scene; do
  echo "Suite $suite"
  node "tests/test_remake_${suite}.cjs"
done
node tools/art32/sizes.cjs
python3 -B game/build_web.py --output build/art39/site
node tools/art39/gallery.cjs
node tools/art39/check.cjs "$@"
