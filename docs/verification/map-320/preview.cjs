// Isolate the final paint change on the prior browser's output. Reuse identical boards.
'use strict';
const fs=require('node:fs'),assert=require('node:assert/strict'),hash=s=>require('node:crypto').createHash('sha256').update(JSON.stringify(s)).digest('hex');
global.window=globalThis;
for(const f of ['map-registration','map-geography','land-chart','world-chart','map-river-curves','project-map','map-extent','map-road-field','map-road-fit','map-bridge-banks','map-bridge-fit'])
 require((process.argv[2]==='accepted'?'../../../game/':'../../../build/m320/base/')+f+'.js');
const base='build/m320/',sets=new Map(),out=process.argv[2]||'preview';
assert(['pilot','second','accepted'].includes(out));
if(out!=='accepted')require('../../../build/m320/'+out+'-fit.cjs');
const inputs=base+'input/',reports={};
fs.mkdirSync(base+out,{recursive:true});
for(const path of fs.readdirSync(base+'before').filter(x=>x.endsWith('.json')).sort()){
 if(process.env.ONLY&&!path.includes(process.env.ONLY))continue;
 const v=JSON.parse(fs.readFileSync(inputs+path)),{roads,arrows,trails,projection,bridges}=v;
 const newer=out==='accepted';
 const board=JSON.parse(fs.readFileSync(base+'before/'+path));
 const positions=new Map(board.cities);
 const sites=Object.keys(board.markers).map(k=>[positions.get(k),board.markers[k].p]);
 const key=hash([roads,arrows,trails,projection,bridges,...(newer?[sites,board.water]:[])]);
 if(!sets.has(key)){
  const field=GameRoadFit.survey(projection),water=GameBridgeFit.banks(projection),marked=GameBridgeFit.registered(bridges);
  const seen=new Set(),forks=new Set();
  for(const d of roads)for(const p of d.slice(1).split(/[ML]/)){
   if(seen.has(p))forks.add(p);seen.add(p);
  }
  const at=performance.now();
  const audit=[];
  const result=GameRoadFit.share(trails.map((d,i)=>({d,directed:arrows.includes(roads[i])})),field,water,forks,null,newer?{inspect:row=>audit.push(row)}:row=>audit.push(row));
  const {trails:planned,stops}=result;
  const shared=new Set();
  // Xijun is the only registered branch whose starting tip has degree one.
  for(let i=0;i<roads.length;i++)if(roads[i].startsWith(projection==='eqc'?'M773.167 357.071L':'M425.147 187.04L'))shared.add(i);
  const context={sites,original:forks,cities:sites.map(c=>c[0]),water:board.water,shared,inspect:row=>audit.push(row),
   directed:new Set(roads.map((r,i)=>arrows.includes(r)?i:-1))};
  const clipped=newer?GameRoadFit.landings(planned,water,context):planned;
  const linked=newer?GameRoadFit.gates(clipped,water,field,context):planned;
  const current=newer?GameRoadFit.cityRoads(linked,water,field,context):planned;
  const elapsed=performance.now()-at;
  const line=ps=>ps.map(pts=>'M'+pts.map(p=>p.map(n=>+n.toFixed(3)).join(' ')).join('L')).join('');

  const close=line(GameBridgeFit.survey(current,water,marked,stops));
  const linkedClose=newer?line(GameBridgeFit.survey(linked,water,marked,stops)):close;
  console.log(path,audit.length,'ramps',current.filter((d,i)=>d!==trails[i]).length,'changed',v.close.split('M').length-close.split('M').length,'fewer spans',Math.round(elapsed)+'ms');
  sets.set(key,{trails:current,close,audit,planned,clipped,linked,linkedClose});
 }
 const {audit,planned,clipped,linked,linkedClose,...changes}=sets.get(key);
 if(out==='accepted'){
  fs.mkdirSync(base+'linked',{recursive:true});
  fs.writeFileSync(base+'linked/'+path,JSON.stringify({...v,...changes,trails:linked,close:linkedClose}));
  fs.mkdirSync(base+'clipped',{recursive:true});
  fs.writeFileSync(base+'clipped/'+path,JSON.stringify({...v,...changes,trails:clipped}));
  fs.mkdirSync(base+'planned',{recursive:true});
  fs.writeFileSync(base+'planned/'+path,JSON.stringify({...v,...changes,trails:planned}));
 }
 reports[path.slice(0,-5)]=audit;
 fs.writeFileSync(base+out+'/'+path,JSON.stringify({...v,...changes}));
}
fs.writeFileSync(base+out+'-ramps.json',JSON.stringify(reports));
