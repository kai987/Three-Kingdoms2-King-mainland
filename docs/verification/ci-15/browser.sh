#!/bin/bash
set -eu
node tools/browser-tests/node_modules/@playwright/test/cli.js test --config tools/browser-tests/playwright.config.mjs --grep 'city size labels and the report|castle contact opens a siege' --reporter=list --output build/ci15/browser-results
