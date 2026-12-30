#!/bin/bash
set -euo pipefail
node tools/browser-tests/node_modules/@playwright/test/cli.js test \
 --config tools/browser-tests/playwright.config.mjs --workers=2 --reporter=list \
 -g 'map mouse/touch pan|city intelligence shows|dated Xiaopei|World campaign|city road beds|Map 2.1 realm|Map 2.4 track residents|Map 2.0 switches|map march preview shows|march preview discloses'
