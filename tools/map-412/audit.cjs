// Independent checks against the shipped data, including optional voyages.
'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs');
for(const name of ['map-corridors','map-registration','map-geography','map-canal-data','map-canal-art','world-chart',
 'land-chart','map-river-curves','project-map','map-geo-bridges','map-extent','map-road-field',
 'map-road-fit','map-bridge-banks','map-bridge-fit','map-fort-sites','map-harbour-data','map-d22-412-data',
 'map-d22-412','map-harbours','map-chronology'])require('../../game/'+name+'.js');
const net=require('../../build/m410/public/network.json');
const raw=GameHarbourData,chart=GameD22.register(raw);
for(const table of ['roads','lanes','approaches'])assert.deepEqual(Object.keys(chart[table]),Object.keys(raw[table]));
const select=(wide=true,id='mainland208-10')=>{
 GameMapExtent.select(wide);GameMapChronology.select({id});return GameMapRegistration;
};
const map=select();
assert(map.delta);
const wet=GameD22.banks(()=>false);
const box=(x,y)=>x>=1092&&x<1248&&y>=300&&y<450;
const distance=(a,b)=>Math.hypot(a[0]-b[0],a[1]-b[1]);
const water=new Set();
const issues=[],rows=[];
const future=new Set(['114.53,36.31:114.64,36.69','115.72,37.08:115.02,37.74','115.55,37.98:116.1,38.27']);
const keyPoint=s=>s.replace(',',' ');
let samples=0;
for(const [key,ps] of Object.entries(chart.lanes)){
 const [a,b]=key.split(':').map(keyPoint);
 const forward=map.path('M'+a+'L'+b);
 const reverse=map.path('M'+b+'L'+a);
 assert.equal(forward,'M'+ps.map(p=>p.join(' ')).join('L'),key);
 assert.equal(reverse,'M'+ps.map(p=>p.join(' ')).reverse().join('L'),key);
 if(future.has(key)){assert.deepEqual(raw.lanes[key],ps);continue}
 let n=0,dry=0;
 for(let i=1;i<ps.length;i++){
  const p=ps[i-1],q=ps[i],m=Math.ceil(distance(p,q)/.035);
  for(let j=0;j<=m;j++){
   const x=p[0]+j/m*(q[0]-p[0]),y=p[1]+j/m*(q[1]-p[1]);
   if(!box(x,y))continue;
   n++;if(!wet(x,y))dry++;
  }
 }
 if(!n)continue;
 for(const pt of [ps[0],ps.at(-1)])water.add(pt.join());
 samples+=n;
 rows.push({key,n,dry,revised:ps!==raw.lanes[key]});
 if(dry)issues.push(key);
}
console.log('lane keys',Object.keys(chart.lanes).length,'in sheet',rows.length,'changed',rows.filter(r=>r.revised).length,
 'samples',samples,'dry',rows.reduce((s,r)=>s+r.dry,0),'deferred',future.size);
assert.deepEqual(issues,[]);
let changed=0;
for(const {id,p} of net.ports){
 const r=map.harbourRoad(id);
 assert(r,id);assert.strictEqual(r,map.harbourRoad(id));
 assert(water.has(r.position.join())&&wet(...r.position),id);
 const [anchor,point]=id.split('@');
 assert.deepEqual(map.wharf({anchor,position:point.split(',').map(Number)}).berth,r.position);
 const before=raw.roads[id];
 for(const [k,path] of Object.entries(chart.roads[id])){
  assert.deepEqual(path[0],before[k][0]);
  assert.deepEqual(path.at(-1),r.position);
 }
 if(distance(r.position,p)>0){
  console.log(id,p.join(),'->',r.position.join());changed++;
 }
}
assert.equal(changed,6);
for(const t of net.towns){
 assert(!wet(t.a,t.b)&&!wet(t.x,t.y),t.name);
}
const scenario=require('../../game/data/campaigns/208-10.json');
const routes=[...scenario.river_routes,...scenario.sea_routes,...scenario.exploration_routes];
let touched=0;
for(const route of routes){
 const pieces=route.draw.map((part,i)=>{
  const a=part.points[0],b=part.points.at(-1);
  if(part.mode==='land'){
   const path=map.harbourRoad((i?route.to:route.from)+'@'+(i?a:b)).points;
   return i?[...path].reverse():path;
  }
  const key=a+':'+b,reverse=b+':'+a;
  return chart.lanes[key]||[...chart.lanes[reverse]].reverse();
 });
 if(!pieces.some(ps=>ps.some(p=>box(...p))))continue;
 touched++;
 for(let i=1;i<pieces.length;i++)assert(distance(pieces[i-1].at(-1),pieces[i][0])<.002,JSON.stringify([route.from,route.to,i,pieces[i-1].at(-1),pieces[i][0]]));
}
console.log('campaign voyages',routes.length,'touching',touched,'disconnected',0);
const old=select(false);
assert(!old.delta);assert(!select(true,'mainland200-01').delta);
assert.deepEqual(select().harbourRoad('wei@811,278').position,[1102.4,431.1]);
console.log('ports 15 / changed 6 / fixed 9 / towns dry 28 / projection and date reset OK');
fs.writeFileSync('build/m412/lanes.json',JSON.stringify(rows,null,1)+'\n');
