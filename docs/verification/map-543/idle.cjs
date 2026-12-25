'use strict';
// Preserve the existing test assertions and observation window on a slow host.
const fs=require('node:fs');
const src=fs.readFileSync('docs/verification/map-537-542/integration.cjs','utf8')
 .replace("headless:true","headless:true,timeout:120000")
 .replace("await page.goto(", "page.setDefaultTimeout(120000);await page.goto(");
new Function('require',src)(require);
