// Reproduce the preview and compare every city with the live population model.
'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs');
const game=__dirname+'/../../../game/';
require(game+'map-relief.js');
require(game+'map-corridors.js');
require(game+'map-registration.js');
const R=require(game+'map-realms.js'),people=require(game+'map-people.js');
const realms=R.create(GameMapRelief);
const results={};
let seen=0;
for(const file of fs.readdirSync(game+'data/campaigns').filter(f=>/^\d.*\.json$/.test(f)).sort()){
 const data=require(game+'data/campaigns/'+file),ids=new Set(data.active_cities);
 const active=data.cities.filter(c=>ids.has(c.id));
 const ctx={active,world:data.world,position:GameMapRegistration.position,realms};
 const mesh=realms.districts(ctx),colours=R.districtColours(mesh);
 const {byId}=people.prepare({...ctx,game:{cities:{}},catalog:{}});
 assert.equal(realms.districts(ctx),mesh);
 assert.equal(mesh.paths.length,ids.size);
 assert.equal(mesh.areas.size,ids.size);
 for(const {a,b} of mesh.edges)assert.notEqual(colours[a],colours[b],file+' shared border');
 for(const [i,c] of active.entries()){
  assert.match(mesh.paths[i],/^M.+Z$/);
  const [x,y]=ctx.position(c),{width,step}=mesh.grid;
  assert.equal(mesh.zones[Math.floor(y/step)*width+Math.floor(x/step)],i+1,c.id);
  const area=mesh.areas.get(c.id);
  assert.ok(Number.isSafeInteger(area)&&area>0);
  assert.equal(byId.get(c.id).area,area);
  seen++;
 }
 const values=[...mesh.areas.values()];
 const stats={cities:active.length,min:Math.min(...values),max:Math.max(...values),total:values.reduce((a,b)=>a+b,0)};
 results[file]={...stats,sharedBorders:mesh.edges.length};
}
assert.equal(Object.keys(results).length,29);
assert.equal(seen,4053);

// Check the displayed land approaches. A pier may straddle the final cell.
const routes=require(game+'config/route-geometry.json').routes;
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

const piers=[[1183,537],[419,871],[1141,697],[429,1009],[1127,923],[1151,569],[389,907]];
const approach={samples:0,pierSamples:0,furthest:0};
for(const [id,row] of Object.entries(routes)){
 for(const p of row.parts){
  if(p.mode!=='land')continue;
  for(const [x,y] of points(GameMapRegistration.path(p.d,row.to))){
   if(!(x>=958&&y>=442||x>=342&&x<500&&y>=818))continue;
   approach.samples++;
   if(cells[Math.floor(y/2)*width+Math.floor(x/2)])continue;
   const distance=Math.min(...piers.map(([u,v])=>Math.hypot(x-u,y-v)));
   assert.ok(distance<=1.5,id+' land segment at '+x+','+y);
   approach.furthest=Math.max(approach.furthest,distance);
   approach.pierSamples++;
  }
 }
}
assert.ok(approach.samples>0);
console.log(JSON.stringify({seen,results,approach},null,2));
