// Sample both original and displayed curves at subcell intervals.
'use strict';
const assert=require('node:assert/strict');
const root='../../../game/';
require(root+'map-relief.js');
require(root+'map-corridors.js');
require(root+'map-registration.js');
const routes=require(root+'config/route-geometry.json').routes;
const spec=require(root+'config/southern-29.json');
const windows=[...spec.coasts.map(c=>c.window),spec.taiwan.window];
const {width,runs}=GameMapRelief;
const cells=[];
for(const v of Buffer.from(runs,'base64'))for(let k=0;k<=(v&63);k++)cells.push(v>>6);
function* points(d){
 let p;
 for(const m of d.matchAll(/([MLQ])([^MLQ]+)/g)){
  const values=m[2].trim().split(' ').map(Number);
  const end=values.slice(-2);
  if(m[1]!=='M'){
   const control=m[1]==='Q'?values.slice(0,2):p.map((v,i)=>(v+end[i])/2);
   const distance=(a,b)=>Math.hypot(a[0]-b[0],a[1]-b[1]);
   const n=Math.ceil((distance(p,control)+distance(control,end))*4);
   for(let i=1;i<=n;i++){
    const t=i/n;
    yield p.map((v,j)=>v*(1-t)**2+2*control[j]*t*(1-t)+end[j]*t*t);
   }
  }
  p=end;
 }
}
function crossed(d){
 const hits=new Set();
 for(const [x,y] of points(d)){
  if(!windows.some(([a,b,c,e])=>x>=a&&x<c&&y>=b&&y<e))continue;
  const i=Math.floor(y/2)*width+Math.floor(x/2);
  if(cells[i])hits.add([Math.floor(x/2)*2,Math.floor(y/2)*2].join(','));
 }
 return [...hits];
}
const audit={seaLegs:0,detoured:0,pearlWest:[],before:{},after:{}};
const inland=new Set(),water=require(root+'map-source/atlas-water.json');
for(const [start,n] of water.spans)for(let j=0;j<n;j++)inland.add(start+j);
audit.waterways={};
for(const [id,row] of Object.entries(routes))for(const part of row.parts)if(part.mode==='river'){
 const d=GameMapRegistration.path(part.d,row.to);
 if(d===part.d)continue;
 let count=0;
 for(const [x,y] of points(d)){
  const index=Math.floor(y/2)*width+Math.floor(x/2);
  assert.ok(inland.has(index)||!cells[index],id+' dry river at '+[x,y]);
  count++;
 }
 (audit.waterways[id]??=[]).push(count);
}
assert.equal(Object.values(audit.waterways).flat().length,62);
const bank=routes['cangwu:nanhai:river'].parts.at(-1);
assert.equal(bank.mode,'land');
const bankPath=GameMapRegistration.path(bank.d,'nanhai');
for(const [x,y] of points(bankPath)){
 // The transfer point at the end of the navigable Xijiang is on water.
 if(Math.hypot(737-x,796-y)>2)assert.ok(cells[Math.floor(y/2)*width+Math.floor(x/2)]);
}
for(const [id,row] of Object.entries(routes))for(const part of row.parts)if(part.mode==='sea'){
 audit.seaLegs++;
 const d=GameMapRegistration.path(part.d);
 if(d!==part.d)audit.detoured++;
 if(d.startsWith('M743 779')&&+d.split('L').at(-1).split(' ')[0]<745){
  const east=Math.max(...Array.from(points(d),p=>p[0]));
  assert.ok(east<755);
  audit.pearlWest.push(id);
 }
 for(const [key,path] of [['before',part.d],['after',d]]){
  const cells=crossed(path);
  if(cells.length)(audit[key][cells.join(' ')]??=[]).push(id);
 }
}
// Hold the port and city registration constant. Compare only the switch
// from smoothed authored strokes to the compiled terrain-aware atlas.
const dem=require('node:zlib').inflateSync(require('node:fs').readFileSync('game/map-source/regional-metres.zlib'));
function variation(d){
 let previous,delta=0;
 for(const [x,y] of points(d)){
  const z=dem.readUInt16LE((Math.round(y)*1352+Math.round(x))*2);
  if(previous!==undefined)delta+=Math.abs(z-previous);
  previous=z;
 }
 return delta;
}
const segments=new Map(),atlas=GameMapCorridors;
for(const row of Object.values(routes))for(const part of row.parts)if(part.mode==='land'){
 globalThis.GameMapCorridors=undefined;
 const prior=GameMapRegistration.path(part.d,row.to).split(/(?=M)/);
 globalThis.GameMapCorridors=atlas;
 const now=GameMapRegistration.path(part.d,row.to).split(/(?=M)/);
 assert.equal(prior.length,now.length);
 now.forEach((d,i)=>{
  const m=d.match(/^M([\d.]+ [\d.]+).*?[LQ ]([\d.]+ [\d.]+)$/);
  if(!m)return;
  const key=[m[1],m[2]].sort().join(':');
  if(atlas[key]&&!segments.has(key))segments.set(key,[variation(prior[i]),variation(d)]);
 });
}
assert.equal(segments.size,Object.keys(atlas).length);
audit.variation={before:0,after:0,lower:0,higher:0,equal:0};
for(const [a,b] of segments.values()){
 audit.variation.before+=a;audit.variation.after+=b;
 audit.variation[a>b?'lower':a<b?'higher':'equal']++;
}
audit.pairs=Object.fromEntries(segments);
console.log(JSON.stringify(audit,null,1));
assert.deepEqual(audit.after,{});
assert.equal(audit.pearlWest.length,6);
