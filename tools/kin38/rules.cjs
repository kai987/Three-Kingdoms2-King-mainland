'use strict';
const source=require('node:fs').readFileSync('game/app.js','utf8');
const rules=source.slice(source.indexOf('function newCampaignRules('),source.indexOf('function expandedPreview('));
console.log(require('node:vm').runInNewContext(rules+';JSON.stringify([newCampaignRules(false),newCampaignRules(true)])'));
