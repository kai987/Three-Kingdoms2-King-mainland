#!/bin/bash
set -euo pipefail
b=build/m563
web=build/m559/atlas/web
nice -n 15 python3 -I -S -B game/build_web.py --output "$web" >"$b/bundle.log" 2>&1
for file in map-{india,survey-view,realms}.js app.js events.js dialogue.js officer-paintings.js \
 assets/officers/world-{ujjain,paithan,vijayapuri}-{chief,guard}.webp assets/event-scenes/historical-arc-pallava.webp;do
 cmp "game/$file" "$web/$file"
done
nice -n 15 tools/browser-tests/node_modules/.bin/playwright test --config tools/map-559/playwright.config.mjs \
 -g 'World campaign toggles districts|Map 2.1 realm boundaries' --workers=1 >"$b/paired.log" 2>&1
