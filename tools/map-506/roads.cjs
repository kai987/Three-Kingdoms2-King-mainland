'use strict';
const fs=require('node:fs'),assert=require('node:assert/strict');
const dir='build/m506/';
const tiers=JSON.parse(fs.readFileSync(dir+'tiers.json'));
require('../../'+dir+'map-gis-data.js');
const data=GameGISData;
require('../../build/m50w/map-gis-data.js');
const prev=GameGISData;
globalThis.GameGISData=data;
require('../../game/map-gis.js');
globalThis.GameMapExtent={active:true,inverse:p=>p,equalArea:(x,y)=>[x,y]};
globalThis.GameMapGeography={cities:{}};
globalThis.GameHarbours={symbols:''};
const base={layout:()=>({}),sourcePosition:c=>c.position};
const rows=['date\tid\ttier\tx\ty\told_dx\told_dy\tnew_dx\tnew_dy\tapproaches\tattached'];
let shifted=0,ends=0,missing=0;
for(const [date,e] of Object.entries(data.dates)){
 const {gis}=GameGIS.register(base,date,true);
 const activeIds=new Set(Object.keys(e.sites));
 const routes=data.voyages.filter(v=>activeIds.has(v.from)&&activeIds.has(v.to));
 const centres=new Map(),incidence=new Map();
 const count=id=>incidence.set(id,(incidence.get(id)||0)+1);
 for(const i of e.roads){
  const [a,b,parts,pier]=data.roads[i];
  assert.deepEqual(parts[0][1][0],e.sites[a][0]);count(a);
  if(pier.length)assert.deepEqual(parts.at(-1)[1].at(-1),pier[0]);
  else{assert.deepEqual(parts.at(-1)[1].at(-1),e.sites[b][0]);count(b)}
 }
 for(const [id,[p]] of Object.entries(e.sites)){
  const [dx,dy]=gis.inland(id,tiers[date][id])||[0,0];
  centres.set(id,[p[0]+dx,p[1]+dy]);
 }
 const args={activeIds,centres,seaRoutes:routes,riverLines:[],discoveredIds:new Set()};
 const scene=gis.scene(args);
 assert.equal(gis.scene({...args,centres:new Map(centres)}),scene);
 assert.notEqual(gis.scene({...args,centres:new Map()}),scene);
 assert.equal(gis.scene(args).lines,scene.lines);
 const paths=scene.lines.match(/id="gis-roads"[^>]* d="([^"]*)"/)[1].split('M').slice(1);
 const endpoints=new Set(),segments=new Set(paths);
 for(const path of paths){
  const p=path.split('L');endpoints.add(p[0]);endpoints.add(p.at(-1));
 }
 for(const [id,[p]]of Object.entries(e.sites)){
  const tier=tiers[date][id];
  const [dx,dy]=gis.inland(id,tier)||[0,0];
  const [ox,oy]=prev.dates[date].sites[id][3]?.[tier]||[0,0];
  if(ox||oy)shifted++;
  const source=p.join(' '),target=centres.get(id).join(' ');
  const attached=incidence.has(id)&&endpoints.has(source)&&endpoints.has(target)&&
    (source===target||segments.has(source+'L'+target));
  if(!attached)missing++;
  ends+=incidence.get(id)||0;
  rows.push([date,id,tier,...p,ox,oy,dx,dy,incidence.get(id)||0,+attached].join('\t'));
 }
}
fs.writeFileSync(dir+'roads.tsv',rows.join('\n')+'\n');
console.log(rows.length-1,'dated registrations, previous inland offsets',shifted,'city terminals',ends,'unattached',missing);
assert.equal(rows.length,5891);assert.equal(missing,0);
