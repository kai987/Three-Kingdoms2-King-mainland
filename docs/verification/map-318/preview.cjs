// Isolate the final paint change on the prior browser's output. Reuse identical boards.
'use strict';
const fs=require('node:fs'),assert=require('node:assert/strict'),hash=s=>require('node:crypto').createHash('sha256').update(JSON.stringify(s)).digest('hex');
global.window=globalThis;
for(const f of ['map-registration','map-geography','land-chart','world-chart','map-river-curves','project-map','map-extent','map-road-field','map-road-fit','map-bridge-banks','map-bridge-fit'])
 require('../../../game/'+f+'.js');
const base='build/m318/',sets=new Map(),out=process.argv[2]||'triple';
assert(['pilot','second','ridge','preview','triple'].includes(out));
if(out!=='triple')require('../../../build/m318/'+out+'-fit.cjs');
fs.mkdirSync(base+out,{recursive:true});
for(const path of fs.readdirSync(base+'before').filter(x=>x.endsWith('.json')).sort()){
 const v=JSON.parse(fs.readFileSync(base+'before/'+path)),{roads,arrows,trails,projection,bridges}=v;
 const key=hash([roads,arrows,trails,projection,bridges]);
 if(!sets.has(key)){
  const field=GameRoadFit.survey(projection),water=GameBridgeFit.banks(projection),marked=GameBridgeFit.registered(bridges);
  const seen=new Set(),forks=new Set();
  for(const d of roads)for(const p of d.slice(1).split(/[ML]/)){
   if(seen.has(p))forks.add(p);seen.add(p);
  }
  const at=performance.now();
  const result=GameRoadFit.share(trails.map((d,i)=>({d,directed:arrows.includes(roads[i])})),field,water,forks);
  const {trails:current,stops}=Array.isArray(result)?{trails:result}:result;
  const elapsed=performance.now()-at;
  const line=ps=>ps.map(pts=>'M'+pts.map(p=>p.map(n=>+n.toFixed(3)).join(' ')).join('L')).join('');
  assert.equal(line(GameBridgeFit.survey(trails,water,marked)),v.close,'base bridges '+path);
  const close=line(GameBridgeFit.survey(current,water,marked,stops));
  console.log(path,current.filter((d,i)=>d!==trails[i]).length,'changed',v.close.split('M').length-close.split('M').length,'fewer spans',Math.round(elapsed)+'ms');
  sets.set(key,{trails:current,close});
 }
 fs.writeFileSync(base+out+'/'+path,JSON.stringify({...v,...sets.get(key)}));
}
