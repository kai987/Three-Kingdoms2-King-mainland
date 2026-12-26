const fs=require('node:fs'),vm=require('node:vm');
const source=fs.readFileSync('game/app.js','utf8');
const rules=source.match(/^function newCampaignRules\(fullWorld=false\)\{[\s\S]*?^\}/m);
console.log(JSON.stringify(vm.runInNewContext(rules[0]+'\nnewCampaignRules(true)',{})));
