#!/bin/sh
set -eu
d=docs/verification/map-537-542
root=build/m542/web
for f in game/battle-land.js game/battle-companies.js game/battle-encounter.js game/battle-castle.js game/battle-flotilla.js game/battle-scene.js game/battle-preview.js game/battle-preview.html game/battle-preview.css game/assets/warfield/*.webp; do
 cmp "$f" "$root/${f#game/}"
done
TK2_STATIC_TEST_PORT=18928 node tests/browser_static_server.mjs "$root" &
pid=$!
trap 'kill "$pid" 2>/dev/null || true' EXIT
url=http://127.0.0.1:18928/Three-Kingdoms2-King-mainland/
curl -fs --retry-connrefused --retry 4 "$url" -o /dev/null
node "$d/preview.cjs" "$url"
node "$d/integration.cjs" "$url"
