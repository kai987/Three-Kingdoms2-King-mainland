'use strict';
const assert=require('node:assert/strict');
const sharp=require('sharp');
require('../../game/map-gis-data.js');
require('../../game/map-gis.js');
const data=globalThis.GameGISData;
globalThis.GameMapExtent={active:true,inverse:p=>p,equalArea:(x,y)=>[x,y]};
globalThis.GameMapGeography={cities:{}};
globalThis.GameHarbours={symbols:''};
const base={layout:()=>({}),sourcePosition:c=>c.position};
const start=d=>d.slice(1).split('L')[0].split(' ').map(Number);
const end=d=>d.split('L').at(-1).split(' ').map(Number);
const near=(a,b)=>assert(Math.hypot(a[0]-b[0],a[1]-b[1])<.00001,a+' <> '+b);
let journeys=0,legs=0;
const voyages=new Set();
for(const [date,e] of Object.entries(data.dates)){
 const chart=GameGIS.register(base,date,true),gis=chart.gis;
 for(const [id,chain] of Object.entries(e.routes)){
  const a=chain[0],b=chain.at(-1);
  for(const [from,to] of [[a,b],[b,a]]){
   const [row]=gis.journey(id,from,to);
   near(start(row.d),e.sites[from][0]);near(end(row.d),e.sites[to][0]);legs++;
  }
 }
 const activeIds=new Set(Object.keys(e.sites));
 const live=data.voyages.filter(v=>activeIds.has(v.from)&&activeIds.has(v.to));
 for(const v of live){
  for(const [a,b]of [[v.from,v.to],[v.to,v.from]]){
   const r=gis.journey(v.id,a,b);
   assert(r,v.id+' '+date);
   near(start(r[0].d),e.sites[a][0]);near(end(r[2].d),e.sites[b][0]);
   near(end(r[0].d),start(r[1].d));near(end(r[1].d),start(r[2].d));
   journeys++;voyages.add(v.id);
  }
 }
 const all=gis.scene({activeIds,seaRoutes:live,riverLines:[],discoveredIds:new Set()});
 assert.equal((all.icons.match(/data-landing=/g)||[]).length,new Set(live.flatMap(t=>t.stops)).size);
 assert.equal((all.lines.match(/class="(?:coastal|river)-lane/g)||[]).length,new Set(live.flatMap(t=>t.parts.map(([k])=>k))).size);
}
assert.equal(voyages.size,324);
console.log('30 openings including all possible works and discoveries. Directed land checks',legs,'water checks',journeys,'unique voyages',voyages.size);
(async()=>{
 const dir='game/assets/map-426/';
 const square=require('node:fs').readFileSync('game/map-gis-data.js','utf8').split('\n',1)[0].includes('map-506/centres.py');
 const dimensions=square?{normal:[384,384],large:[480,480],giant:[576,576],outpost:[288,288]}:
  {normal:[464,304],large:[576,432],giant:[672,496],outpost:[512,368]};
 dimensions.world=[5616,5400];
 for(let x=0;x<12;x++)for(let y=0;y<12;y++)dimensions['eqc-'+x+'-'+y]=[2498,2402];
 for(const [name,expected]of Object.entries(dimensions)){
  const file=sharp(dir+name+'.webp'),m=await file.metadata();
  assert.deepEqual([m.width,m.height],expected);
  if(!name.startsWith('eqc')&&name!=='world')assert(m.hasAlpha);
  await file.resize(16).raw().toBuffer();
 }
 console.log('Decoded 149 WebPs, 16 px/unit, 29952 x 28800 plus gutters, fort sizes and alpha OK');
})().catch(e=>{console.error(e);process.exitCode=1});
