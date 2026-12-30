#!/usr/bin/env bash
# From the project root with the masters extracted for the gallery and replay.
set -euo pipefail
source tools/map-502/env.sh
node tools/art39/proof.cjs
node tools/art55/edition.cjs
node tools/art55/report.cjs
for suite in survey_art mian portraits civil_portraits portrait_eras officer_paintings imperial_portraits events dialogue loading_cover civil_staff court_dress battle_scene ruler_oils; do
  echo "Suite $suite"
  node "tests/test_remake_${suite}.cjs"
done
node tools/art32/sizes.cjs
python3 -B game/build_history_arc.py --check
node tools/art55/gallery.cjs
python3 -B game/build_web.py --output build/art31/local/officers55/game
node tools/art55/check.cjs "$@"
