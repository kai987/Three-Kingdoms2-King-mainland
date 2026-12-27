set -e
node tools/browser-tests/node_modules/@playwright/test/cli.js test --config tools/browser-tests/playwright.config.mjs --grep 'city size labels and the report|castle contact opens a siege|command-book confirmations and one paid city|faction command books can all be spent|first batch of real Worker openings' --reporter=list --output build/ci14/browser-results
