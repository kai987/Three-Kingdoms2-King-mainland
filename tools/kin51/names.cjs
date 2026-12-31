// Read the production converter. Verify inherited surnames as well as the name book.
'use strict';
const fs=require('node:fs'),vm=require('node:vm'),{execFileSync}=require('node:child_process');
const {alphabet,surnames}=JSON.parse(execFileSync('python3',['-c',`
from pathlib import Path
import json
from remake import name_book as book, historical_women, world_campaign
names = {row[1] for row in historical_women.ROWS}
for index in ('campaigns', 'supplements'):
    for path in json.loads(Path('game/data', index, 'index.json').read_text())['catalogs']:
        names.update(p['name'] for p in json.loads(Path('game/data', path).read_text())['people'])
names.update(site[0]+suffix for site in world_campaign.SITES.values() for suffix in '主守尉')
lineage=json.loads(Path('game/lineage-data.js').read_text().split('globalThis.GameLineageData=')[1].strip().rstrip(';'))
names.update(p[1] for p in lineage['people'])
print(json.dumps(dict(alphabet=''.join(sorted(book.alphabet())),
                      surnames=sorted(set(map(book.surname, names))))))
`]));
const env={window:{},document:{documentElement:{},querySelectorAll:()=>[],addEventListener(){}},
 Node:{TEXT_NODE:3,ELEMENT_NODE:1},MutationObserver:class{observe(){}disconnect(){}},
 fetch:async url=>({ok:true,json:()=>JSON.parse(fs.readFileSync('game'+url))})};
vm.runInNewContext(fs.readFileSync('game/i18n.js','utf8'),env);
const lang=env.window.GameI18n;
lang.ready.then(()=>{
 const output={alphabet,surnames};
 for(const locale of ['zh-Hant','ja']){
  const names=[...alphabet,...surnames].map(s=>lang.generatedName(s,locale));
  output[locale]=[...new Set(names.join(''))].sort().join('');
 }
 console.log(JSON.stringify(output));
});
