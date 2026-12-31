const fs=require("fs"),s=fs.readFileSync('game/app.js','utf8'),fn=Function(s.slice(s.indexOf("function newCampaignRules("),s.indexOf("function expandedPreview("))+";return newCampaignRules")();
fs.writeFileSync("build/realm47/options.json",JSON.stringify([fn(false),fn(true)]));
