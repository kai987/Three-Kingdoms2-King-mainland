/* Verify SVG winding independently of the edge tracer by scanning all cells. */
'use strict';
const fs=require('node:fs'),assert=require('node:assert/strict');
const {createHash}=require('node:crypto');
require('../../../game/map-relief.js');
const realm=require('../../../game/map-realms.js');
const grid=realm.unpack(globalThis.GameMapRelief);
const {width,height,step,costs}=grid;
const sha=bytes=>createHash('sha256').update(bytes).digest('hex');
function scan(paths){
 const rows=Array.from({length:height},()=>[]);
 paths.forEach((d,i)=>{
  let x=0,y=0,x0,y0;
  for(const [,command,n,m] of d.matchAll(/([MHVZ])(\d+)?(?: (\d+))?/g)){
   const value=Number(n)/step;
   if(command==='M'){x=x0=value;y=y0=Number(m)/step;}
   else if(command==='H')x=value;
   else if(command==='V'){
    for(let j=Math.min(y,value);j<Math.max(y,value);j++)rows[j].push([x,i+1,value>y?-1:1]);
    y=value;
   }else{assert.equal(x,x0);assert.equal(y,y0);}
  }
 });
 const raster=new Uint16Array(width*height);
 rows.forEach((changes,y)=>{
  let start=0,count=0,id=0;
  for(const [end,area,sign] of changes.sort((a,b)=>a[0]-b[0])){
   if(end>start){
    assert(count===0||count===1,'Overlapping paths');
    if(count)raster.fill(id,y*width+start,y*width+end);
   }
   start=end;count+=sign;id+=area*sign;
  }
  assert.equal(count,0);assert.equal(id,0);
 });
 return raster;
}
const {catalogs}=require('../../../game/data/campaigns/index.json');
assert.equal(catalogs.length,29);
let checks=0;
for(const file of catalogs){
 const raw=fs.readFileSync('game/data/'+file);
 const c=JSON.parse(raw),active=new Set(c.active_cities);
 const sites=c.cities.filter(city=>active.has(city.id)).map(city=>[city.id,...city.position]);
 assert.equal(sites.length,active.size);
 const zones=realm.partition(grid,sites);
 const mesh=realm.trace(grid,zones,sites.length),raster=scan(mesh.paths);
 assert.deepEqual(raster,zones);
 let sea=0,covered=0;
 for(let p=0;p<costs.length;p++){
  if(!costs[p]){sea++;assert.equal(raster[p],0);}
  if(raster[p])covered++;
 }
 const islands=new Set(['luzon','zhuya','yizhou']);
 const coastal=[];
 sites.forEach(([id,x,y],index)=>{
  const p=realm.seed(grid,x,y);
  assert.equal(raster[p],index+1);
  if(p!==Math.floor(y/step)*width+Math.floor(x/step))coastal.push(id);
  if(islands.has(id))assert(!mesh.edges.some(e=>e.a===index||e.b===index),'Unexpected land bridge');
 });
 const owners=sites.map(([id])=>c.initial_owners[id]);
 assert(owners.every(Boolean));
 const {frontier,internal}=realm.borders(mesh.edges,owners);
 const counts={scenario:c.id,source:sha(raw),sites:sites.length,sea,covered,coastal,
  regions:sha(Buffer.from(JSON.stringify(mesh.paths))),frontier:frontier.split('M').length-1,
  boundary:internal.split('M').length-1};
 console.log(JSON.stringify(counts));
 checks++;
}
assert.equal(checks,29);
