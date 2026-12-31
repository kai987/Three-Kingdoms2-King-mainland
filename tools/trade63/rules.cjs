'use strict';
// Verify the real setup payload in both map modes without creating a campaign.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const rules = fs.readFileSync('game/app.js', 'utf8');
const block = rules.slice(rules.indexOf('function newCampaignRules('), rules.indexOf('function expandedPreview('));
const expected = JSON.parse(fs.readFileSync('docs/verification/kin54/options.json','utf8'));
for (const [href, enabled] of [
 ['http://127.0.0.1/',false], ['http://localhost/?full=1',false],
 ['https://game.invalid/#trade63',false], ['http://localhost/#trade63',true],
 ['http://127.0.0.1/#trade63',true], ['http://[::1]/#trade63',true],
]) {
 const location = new URL(href);
 const actual = vm.runInNewContext(block+';JSON.stringify([newCampaignRules(false),newCampaignRules(true)])',{location,URLSearchParams});
 assert.deepStrictEqual(JSON.parse(actual), expected.map(o=>enabled?{...o,civilian_market:1}:o));
}
console.log('Passed default and local trial payloads across both map modes.');
