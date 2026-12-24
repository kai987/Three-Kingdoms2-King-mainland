'use strict';
// Retain the 2.26 Worker protocol, warm-up, sha256 and paired run order.
const fs=require('node:fs');
const src=fs.readFileSync('docs/verification/map-226/web.cjs','utf8')
 .replace("path.resolve(process.argv[2],'build/web')","path.resolve('build/m516/base/site')")
 .replace("path.resolve('build/web')","path.resolve('build/m426/site')")
 .replace('build/governance/web.jsonl','docs/verification/map-516/web.jsonl')
 .replace('build/governance/','build/m516/')
 .replace("require('playwright').chromium.launch()","require('../../tools/browser-tests/node_modules/playwright').chromium.launch({channel:'chromium'})");
new Function('require','__dirname',src)(require,__dirname);
