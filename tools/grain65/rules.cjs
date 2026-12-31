'use strict';
// Verify the real setup payload in both map modes without creating a campaign.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const rules = fs.readFileSync('game/app.js', 'utf8');
const block = rules.slice(rules.indexOf('function newCampaignRules('), rules.indexOf('function expandedPreview('));
const expected = JSON.parse(fs.readFileSync('docs/verification/kin54/options.json','utf8'));
for (const [href, version] of [
 ['https://game.invalid/#grain65',2], ['http://127.0.0.1/#grain65',2],
 ['http://[::1]/#grain65',2], ['http://localhost/#grain65',2],
 ['http://127.0.0.1/',2], ['http://localhost/?full=1',2],
 ['https://game.invalid/#trade63',2], ['http://localhost/#trade63',1],
 ['http://127.0.0.1/#trade63',1], ['http://[::1]/#trade63',1],
]) {
 const location = new URL(href);
 const actual = vm.runInNewContext(block+';JSON.stringify([newCampaignRules(false),newCampaignRules(true)])',{location,URLSearchParams});
 assert.deepStrictEqual(JSON.parse(actual), expected.map(o=>({...o,civilian_market:version})));
}
console.log('Passed new grain rules and local v1 control payloads across both map modes.');
