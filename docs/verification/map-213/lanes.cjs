// Sample both original and displayed curves at subcell intervals.
'use strict';
const assert=require('node:assert/strict');
const root='../../../game/';
require(root+'map-relief.js');
require(root+'map-corridors.js');
require(root+'map-registration.js');
const routes=require(root+'config/route-geometry.json').routes;
const spec=require(root+'config/southern-29.json');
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

  const i=Math.floor(y/2)*width+Math.floor(x/2);
  if(cells[i])hits.add([Math.floor(x/2)*2,Math.floor(y/2)*2].join(','));
 }
 return [...hits];
}
const seen=new Set();
let painted=0;
const audit={seaLegs:0,detoured:0,pearlWest:[],before:{},after:{}};
const inland=new Set(),water=require(root+'map-source/atlas-water.json');
for(const [start,n] of water.spans)for(let j=0;j<n;j++)inland.add(start+j);
audit.waterways={};
for(const [id,row] of Object.entries(routes))for(const part of row.parts)if(part.mode==='river'){
 const d=GameMapRegistration.path(part.d,row.to);

 let count=0;
 for(const [x,y] of points(d)){
  const index=Math.floor(y/2)*width+Math.floor(x/2);
  if(!inland.has(index)&&cells[index]) (audit.dry??={})[id]=[x,y];
  count++;
 }
 (audit.waterways[id]??=[]).push(count);
}

// An old port may appear in either direction. Only a quay may end
// in a sea cell. Check the entire coastal window, including access roads.
audit.jiangsuLand = 0;
for (const [id,row] of Object.entries(routes)) for (const part of row.parts) if(part.mode==='land'){
 const d=GameMapRegistration.path(part.d,row.to);
 const ends=[d.match(/^M([\d.]+ [\d.]+)/)[1],d.match(/([\d.]+ [\d.]+)$/)[1]];
 for(const [x,y] of points(d)){
  if(x<1048||x>=1198||y<314||y>=442)continue;
  audit.jiangsuLand++;
  if(cells[Math.floor(y/2)*width+Math.floor(x/2)])continue;
  assert(ends.includes('1154 431')&&Math.hypot(x-1154,y-431)<1.1,id);
 }
}
assert(audit.jiangsuLand>0);
const bank=routes['cangwu:nanhai:river'].parts.at(-1);
assert.equal(bank.mode,'land');
const bankPath=GameMapRegistration.path(bank.d,'nanhai');
for(const [x,y] of points(bankPath)){
 // The transfer point at the end of the navigable Xijiang is on water.
 if(Math.hypot(737-x,796-y)>2)assert.ok(cells[Math.floor(y/2)*width+Math.floor(x/2)]);
}
for(const [id,row] of Object.entries(routes))for(const part of row.parts)if(part.mode==='sea'){
 audit.seaLegs++;
 const first=GameMapRegistration.seaPath(part.d,seen);
 assert.notEqual(first,null,id);
 painted+=(first.match(/M/g)||[]).length;
 const reverse='M'+part.end.join(' ')+'L'+part.start.join(' ');
 assert.equal(GameMapRegistration.seaPath(reverse,seen),'',id);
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
assert.equal(audit.seaLegs,328);
assert.ok(seen.size>0&&seen.size<audit.seaLegs);
assert.equal(seen.size,painted);
audit.sharedSeaStrokes=painted;
assert.equal(Object.keys(audit.waterways).length,109);
const charter=require(root+'config/maritime-211.json');
const catalog=require(root+'data/campaigns/234-02.json');
const landscape=require(root+'map-landscape.js');
const links=catalog.travel_routes.filter(r=>r.maritime);
assert.equal(links.length,49);
assert.deepEqual(audit.after,{});
assert.deepEqual(audit.dry||{},{});
audit.newLinks=links.length;
audit.newSeaLegs=links.flatMap(r=>r.draw.filter(p=>p.mode==='sea')).length;
audit.islets={};
for(const {region,window:[l,t,r,b]} of spec.coasts.slice(0,3)){
 let count=0;
 for(let y=t;y<b;y+=2)for(let x=l;x<r;x+=2)if(cells[y/2*width+x/2])count++;
 audit.islets[region]=count;
}
assert.deepEqual(audit.islets,{penghu:17,liuqiu:3,batanes:19});
audit.standards={};
for(const [id,mark] of Object.entries({wei:'魏',shu:'漢',wu:'吳',goguryeo:'高',wuhuan:'烏',yuan_shu:'仲'})){
 const f={id,captain:'張',standard:charter.standards[id]},[,year,month]=f.standard;
 if(year)assert.equal(landscape.standard(f,{year,month:month-1}),'張');
 assert.equal(landscape.standard(f,{year,month}),mark);
 f.captain='陳';
 assert.equal(landscape.standard(f,{year:year+1,month}),mark);
 audit.standards[id]=mark;
}
audit.unadjustedCrossings=Object.values(audit.before).flat().length;
delete audit.before;
console.log(JSON.stringify(audit,null,2));
