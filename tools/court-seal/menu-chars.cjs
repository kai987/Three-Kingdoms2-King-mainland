// Run from the repository root. Include raw historical quotations as well as
// UI-converted spellings, including context-specific OpenCC replacements.
const fs = require('node:fs');
const vm = require('node:vm');
const {execFileSync} = require('node:child_process');
const env = {
  window: {}, document: {documentElement:{}, querySelectorAll:()=>[], addEventListener(){}},
  Node:{TEXT_NODE:3, ELEMENT_NODE:1}, MutationObserver:class {observe(){} disconnect(){}},
  fetch:async url=>({ok:true, json:()=>JSON.parse(fs.readFileSync('game'+url))})
};
vm.runInNewContext(fs.readFileSync('game/i18n.js','utf8'),env);
const lang = env.window.GameI18n;
lang.ready.then(()=>{
  const chars = new Set(execFileSync(process.execPath, [__dirname+'/coverage.cjs'], {encoding:'utf8'}));
  const chunks = new Set();
  for (const glob of ['game/index.html','game/*.{css,js}','game/config/**/*.json','game/assets/*.json','game/data/*/*.json',
                       'game/locales/*-ja.json','source/remake/**/*.py']) {
    for (const path of fs.globSync(glob)) {
      for (const part of fs.readFileSync(path,'utf8').match(/[\p{Script=Han}\p{Script=Hiragana}\p{Script=Katakana}\u3000-\u303f\uff01-\uff60]+/gu)||[]) chunks.add(part);
    }
  }
  for (const part of chunks) for (const c of part+lang.traditional(part)) chars.add(c);
  for (let cp=32; cp<127; cp++) chars.add(String.fromCodePoint(cp));
  for (const c of '「」『』、。！？／：；（）＋－％～…—–·×÷±“”‘’、ー・々') chars.add(c);
  process.stdout.write([...chars].sort().join(''));
});
