'use strict';
const assert=require('node:assert/strict');
const fs=require('node:fs');
const original=JSON.parse(fs.readFileSync('build/m511/before/map-gis-data.js','utf8').split('GameGISData=')[1].trim().slice(0,-1));
for(const name of ['map-registration','map-geography','project-map','map-geo-bridges','map-extent','map-gis-data','map-gis'])
 require('../../game/'+name+'.js');
GameMapExtent.select(true);
globalThis.GameHarbours={symbols:''};
const {roads,...rest}=GameGISData;
const {roads:before,...old}=original;
assert.deepEqual(old,rest);
assert.equal(roads.length,before.length);
let changed=0,wet=0,dry=0;
for(const [i,[a,b,parts,pier]] of roads.entries()){
 const [u,v,base,dock]=before[i];
 assert.deepEqual([a,b,pier,parts.length],[u,v,dock,base.length]);
 if(JSON.stringify(parts)!==JSON.stringify(base))changed++;
 for(const [j,[w,p]] of parts.entries()){
  const [flag,q]=base[j];
  assert.deepEqual([w,p[0],p.at(-1)],[flag,q[0],q.at(-1)]);
  if(w){wet++;assert.deepEqual(p,q)}
  else dry++;
 }
}
console.log('roads',roads.length,'changed',changed,'dry',dry,'unchanged water spans',wet);
assert.deepEqual(roads[220].slice(0,2),['chenliu','runan']);
assert.equal(roads[220][2].filter(([w])=>w).length,2);
const leg=i=>roads[i][2][2][1];
const trunk=roads[89][2][0][1],k=trunk.findIndex(([x,y])=>x===983.84&&y===463.47);
assert(k>0);
assert.deepEqual(leg(54).slice(-k-1),trunk.slice(0,k+1).reverse());
assert.deepEqual(leg(55).slice(k-trunk.length),trunk.slice(k));
const edges=new Set();
function add(list){
 for(let i=1;i<list.length;i++){
  if(list[i]===list[i-1])continue;
  edges.add([list[i-1],list[i]].sort().join('L'));
 }
}
let forward=0,drawn=0,shared=0,canals=0,dates=0;
for(const [date,e] of Object.entries(rest.dates)){
 dates++;
 const {gis}=GameGIS.register(GameMapRegistration,date,true);
 const activeIds=new Set(Object.keys(e.sites));
 const seaRoutes=rest.voyages.filter(v=>activeIds.has(v.from)&&activeIds.has(v.to));
 const opts={activeIds,seaRoutes,riverLines:[],discoveredIds:new Set()};
 const layer=gis.scene(opts);
 assert.equal(gis.scene(opts),layer);
 const without=gis.scene({...opts,seaRoutes:[]});
 assert.notEqual(without,layer);
 assert.equal(gis.scene({...opts,seaRoutes:[]}),without);
 assert(!without.icons.includes('data-port-kind='));
 for(const id of Object.keys(rest.works)){
  const line=gis.channel(id);
  assert(line&&line.startsWith('M'));
  canals++;
 }
 const used=new Set(seaRoutes.flatMap(v=>v.stops));
 edges.clear();
 let total=0;
 const collect=p=>{add(p.map(pt=>pt.join(' ')));total+=p.length-1};
 for(const i of e.roads){
  const [a,b,parts,pier]=roads[i];
  if(!pier.length){
   const text=(a,b)=>gis.journey('',a,b)[0].d.slice(1).split('L');
   assert.deepEqual(text(a,b),text(b,a).reverse());
   forward++;
  }
  if(!activeIds.has(a)||!(pier.length?used.has(b):activeIds.has(b)))continue;
  for(const [w,p] of parts)if(!w)collect(p);
 }
 for(const [,,links] of rest.ferries)links.forEach(collect);
 const d=layer.lines.match(/id="gis-roads"[^>]* d="([^"]*)"/)[1];
 let ink=0;
 for(const section of d.split('M').slice(1)){
  const pts=section.split('L');
  for(let j=1;j<pts.length;j++){
   assert(edges.delete([pts[j-1],pts[j]].sort().join('L')),date+' repeated or extra segment');
   ink++;
  }
 }
 assert.equal(edges.size,0,date+' lost road');
 drawn+=ink;shared+=total-ink;
 const icons=layer.icons.match(/<use [^>]*data-port-kind="river"[^>]*>/g)||[];
 assert(icons.length);
 assert(icons.every(v=>v.includes(' 0.028)')));
}
console.log('dates',dates,'bidirectional intercity trips',forward,'channel paths',canals);
console.log('drawn segments',drawn,'redundant strokes omitted',shared,'missing 0, duplicate 0');
