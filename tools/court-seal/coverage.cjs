// Read the actual campaign, world and clerk pools. Use the game's converters for both locales.
const {execFileSync}=require('node:child_process'),fs=require('node:fs'),vm=require('node:vm');
const names=JSON.parse(execFileSync('python3',['-c',`
import json,sys,pathlib
sys.path.insert(0,'source')
from remake import world_campaign as wc,local_staff,civil_staff as staff
names=set()
for folder in ('campaigns','supplements'):
    for file in pathlib.Path('game/data',folder).glob('*.json'):
        d=json.load(open(file))
        names.update(p['name'] for p in d.get('people',[]))
        names.update(p['captain'] for p in d.get('factions',[]) if p.get('captain'))
names.update(site[0]+suffix for site in wc.SITES.values() for suffix in '主守尉')
names.update(n for group in local_staff.NAMES.values() for n in group)
names.update(staff._FIRST+staff._LAST+staff._SURNAMES)
print(json.dumps(sorted(names)))
`]));
const env={window:{},document:{documentElement:{},querySelectorAll:()=>[],addEventListener(){}},Node:{TEXT_NODE:3,ELEMENT_NODE:1},
 MutationObserver:class {observe(){} disconnect(){}},fetch:async url=>({ok:true,json:()=>JSON.parse(fs.readFileSync('game'+url))})};
vm.runInNewContext(fs.readFileSync('game/i18n.js','utf8'),env);
const lang=env.window.GameI18n;
lang.ready.then(()=>{
 const all=new Set(names);
 for(const n of names)for(const locale of ['zh-Hant','ja'])all.add(lang.t(n,locale));
 process.stdout.write([...new Set([...all].join('').replace(/\s/g,''))].sort().join(''));
});
