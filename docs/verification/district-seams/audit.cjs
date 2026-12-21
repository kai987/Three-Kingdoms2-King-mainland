// Run at the repository root. An optional directory contains the two baseline modules.
'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path');
const root=path.resolve('game'),source=path.resolve(process.argv[2]||root);
for(const name of ['map-relief','map-corridors','map-registration','map-geography','map-canal-data',
 'world-chart','land-chart','project-map','map-geo-bridges','map-extent','map-administration']){
 require(path.join(name==='world-chart'?source:root,name+'.js'));
}
const realms=require(path.join(source,'map-realms.js')).create(GameMapRelief);
const pack=JSON.parse(require('node:child_process').execFileSync('python3',['-B','-c',`
import json,sys
sys.path.insert(0,'source')
from remake.world_campaign import additions
with open('game/data/campaigns/208-10.json') as f:
    print(json.dumps(additions(json.load(f))))
`]));
GameMapRegistration.registerWorld(pack);
const terrain=require('node:zlib').inflateSync(fs.readFileSync('game/map-source/road-relief.zlib'));

// A shared rim traverses a hole in the opposite direction to an island.
// Use the signed area of the control polygon, including quadratic controls.
function winding(ring){
 let x=0,y=0,a=0;
 for(const [,axis,n,u,v] of ring.matchAll(/([HV])(-?[\d.]+)|(-?[\d.]+) (-?[\d.]+)/g)){
  const nextX=axis==='H'?+n:axis==='V'?x:+u;
  const nextY=axis==='V'?+n:axis==='H'?y:+v;
  a+=x*nextY-y*nextX;
  x=nextX;y=nextY;
 }
 return a;
}
function measure(active,{zones,grid,areas,paths},full){
 const width=grid.width,land=new Float64Array(active.length);
 let wet=0,sea=0,holes=0,islands=0,spurs=0;
 for(let y=0;y<grid.height;y++){
  const cell=full?111.195**2*4/(26*30)*Math.cos((50-(2*y+1)/30)*Math.PI/180):grid.cellKm2;
  for(let x=0;x<width;x++){
   const p=y*width+x,k=zones[p];
   if(!k)continue;
   if(full&&!terrain[p])sea++;
   if(grid.costs[p]===3)wet++;
   else land[k-1]+=cell;
   const l=zones[p-1],r=zones[p+1],t=zones[p-width],b=zones[p+width];
   if(x&&x!==width-1&&((l&&l!==k&&l===r&&(l===t||l===b))||(t&&t!==k&&t===b&&(t===l||t===r))))spurs++;
  }
 }
 for(const [i,c] of active.entries()){
  const [x,y]=GameMapRegistration.position(c);
  assert.equal(zones[Math.floor(y/2)*width+Math.floor(x/2)],i+1,c.id);
  assert.equal(areas.get(c.id),Math.round(land[i]),c.id);
  assert(land[i]>0);
  const rings=paths[i].split('M').slice(1);
  assert(rings.length>0&&rings.every(s=>s.endsWith('Z')));
  if(rings.length<2)continue;
  const signs=rings.map(winding);
  const outer=signs.reduce((a,b)=>Math.abs(a)>Math.abs(b)?a:b);
  const reverse=signs.filter(s=>s*outer<0).length;
  holes+=reverse;islands+=rings.length-1-reverse;
  if(process.env.DETAIL)console.error(c.id,reverse,rings.length-1-reverse);
 }
 if(source===root){
  assert.deepEqual([sea,holes,spurs],[0,0,0]);
  if(!full)assert.equal(islands,0);
 }
 return [active.length,wet,sea,holes,islands,spurs];
}
console.log('scenario,mode,seats,water,sea,reverseRings,additionalOutlines,spurs');
for(const folder of ['campaigns','supplements']){
 const dir=path.join(root,'data',folder);
 for(const name of fs.readdirSync(dir).filter(f=>/^\d.*\.json$/.test(f)).sort()){
  const data=require(path.join(dir,name)),ids=new Set(data.active_cities);
  const core=data.cities.filter(c=>ids.has(c.id));
  for(const full of [false,true]){
   GameMapExtent.select(full);
   const active=full?[...core,...pack.cities]:core;
   const context={active,world:GameMapExtent.world(data.world),position:GameMapRegistration.position};
   const mesh=realms.districts(context);
   assert.equal(mesh,realms.districts(context));
   console.log([data.id,full?'full':'core',...measure(active,mesh,full)].join(','));
  }
 }
}
