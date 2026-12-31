// Fixed rosters, all name-building alphabets, both actual client converters.
// Static UI strings form a coverage bound. This is not a count of screen appearances.
'use strict';
const fs=require('node:fs'),vm=require('node:vm'),{execFileSync}=require('node:child_process');
const {fixed,generated,ui}=JSON.parse(execFileSync('python3',['-c',`
import ast,json,pathlib
from remake import world_campaign as wc, local_staff, civil_staff as staff, households, historical_women
from pathlib import Path
names=set()
text=set()
def add(s): text.update(s)
for index in ('campaigns','supplements'):
 for path in json.loads(Path('game/data',index,'index.json').read_text())['catalogs']:
  data=json.loads(Path('game/data',path).read_text())
  names.update(i['name'] for i in data['people'])
  names.update(i['captain'] for i in data['factions'] if i.get('captain'))
  add(data['title'])
  for c in data.get('cities',[]): add(c['name'])
names.update(site[0]+suffix for site in wc.SITES.values() for suffix in '主守尉')
lineage=json.loads(Path('game/lineage-data.js').read_text().split('globalThis.GameLineageData=')[1].strip().rstrip(';'))
names.update(p[1] for p in lineage['people'])
generated=set(staff._FIRST+staff._LAST+staff._SURNAMES)
for items in (local_staff.NAMES,local_staff.LEGACY_NAMES,households.GIVEN):
 for group in items.values(): generated.update(group)
for file in Path('source/remake').glob('*.py'):
 for node in ast.walk(ast.parse(file.read_text())):
  if isinstance(node,ast.Constant) and isinstance(node.value,str):add(node.value)
for ext in ('*.js','*.html','*.css','locales/ui-ja.json','locales/messages-ja.json'):
 for path in Path('game').glob(ext):add(path.read_text())
print(json.dumps(dict(fixed=sorted(names),generated=sorted(generated),ui=''.join(sorted(text)))))
`],{maxBuffer:4*1024*1024}));
const env={window:{},document:{documentElement:{},querySelectorAll:()=>[],addEventListener(){}},Node:{TEXT_NODE:3,ELEMENT_NODE:1},
 MutationObserver:class{observe(){}disconnect(){}},fetch:async url=>({ok:true,json:()=>JSON.parse(fs.readFileSync('game'+url))})};
vm.runInNewContext(fs.readFileSync('game/i18n.js','utf8'),env);
const lang=env.window.GameI18n;
const chars=s=>[...new Set([...s].filter(c=>!(/\s|\p{Cc}|\p{Cf}|\p{Mn}/u.test(c))))].sort().join('');
lang.ready.then(()=>{
 const corpus={};
 for(const locale of ['zh-Hant','ja']){
  const roster=chars(fixed.map(n=>lang.t(n,locale)).join(''));
  const pool=chars(generated.map(n=>lang.generatedName(n,locale)).join(''));
  corpus[locale]={roster,pool,names:chars(roster+pool)};
 }
 const menu=execFileSync(process.execPath,['tools/court-seal/menu-chars.cjs'],{encoding:'utf8'});
 corpus.source=chars(ui+menu+fixed.join('')+generated.join('')+corpus['zh-Hant'].names+corpus.ja.names);
 console.log(JSON.stringify(corpus));
});
