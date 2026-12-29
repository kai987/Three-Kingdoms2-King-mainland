const fs = require('node:fs');
const dir='docs/production-trade/tax-burden/';
let html = fs.readFileSync(__dirname+'/sheet.html','utf8');
for(const k of ['openings','plan','revision']) {
  const raw=JSON.parse(fs.readFileSync(dir+k+'.json'));
  html=html.replace('/*'+k+'*/',()=>JSON.stringify(raw).replaceAll('<','\\u003c'));
}
html=html.replace('/*module*/',()=>fs.readFileSync(__dirname+'/model.js','utf8'));
fs.writeFileSync(dir+'index.html',html);
