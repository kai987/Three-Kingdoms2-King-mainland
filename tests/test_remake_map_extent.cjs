// Coordinate and gameplay invariants for the second projection.
'use strict';
const fs=require('node:fs'),assert=require('node:assert/strict');
const root=__dirname+'/../game/';
const html=fs.readFileSync(root+'index.html','utf8');
let last=-1;
for(const file of ['map-relief','map-corridors','map-registration','map-geography','map-canal-data','project-map','map-geo-bridges','map-extent','map-administration']){
 const index=html.indexOf('/'+file+'.js');
 assert(index>last,file+' load order');last=index;
 require(root+file+'.js');
}
const {create}=require(root+'map-realms.js'),realms=create(GameMapRelief);
const people=require(root+'map-people.js'),extent=GameMapExtent;
const base=GameMapRegistration,bridges=GameMapGeoBridges;
const bounds=[[72,50,0,0],[144,50,1872,0],[144,-10,1872,1800],[72,-10,0,1800],
 [105,0,858,1500],[110.4,-7.45,998.4,1723.5],[75.99,39.47,103.74,315.9],[76.8,45.5,124.8,135]];
let maxError=0;
for(const [lon,lat,x,y] of bounds){
 const p=extent.project(lon,lat);
 assert(Math.hypot(p[0]-x,p[1]-y)<1e-7);
 assert(Math.hypot(...extent.inverse(p).map((n,i)=>n-[lon,lat][i]))<1e-7);
}
for(let lon=72;lon<=144;lon+=2)for(let lat=-10;lat<=50;lat+=2){
 const [x,y]=extent.inverse(extent.fromBase(base.project(lon,lat)));
 maxError=Math.max(maxError,Math.abs(lon-x),Math.abs(lat-y));
}
// Fractional survey points also exercise three-decimal drawing precision.
for(const [lon,lat] of Object.values(require(root+'data/campaigns/208-10.json').city_coordinates)){
 const [x,y]=extent.inverse(extent.fromBase(base.project(lon,lat)));
 maxError=Math.max(maxError,Math.abs(lon-x),Math.abs(lat-y));
}
assert(maxError<.01);
extent.select(true);
const reg=GameMapRegistration;
assert.equal(reg.sourcePosition,base.sourcePosition);
const names=Object.keys(GameMapGeography.cities);
assert.equal(names.length,160);
for(const id of names){
 const site={id},p=reg.position(site);
 assert.deepEqual(p,extent.fromBase(base.position(site)));
 assert(p[0]>0&&p[0]<extent.width&&p[1]>0&&p[1]<extent.height);
}
// Check the paint actually applied to banners and lands, independently of
// the native mask palette. Use the existing mesh so all openings cost one pass.
const {pigment}=require(root+'map-landscape.js');
const pigments=new Map(Object.entries({wei:'#2467ac',shu:'#318345',wu:'#c44632',neutral:'#c3b9a0'}));
const lab=new Map();
function oklab(hex){
 if(lab.has(hex))return lab.get(hex);
 const [r,g,b]=hex.slice(1).match(/../g).map(value=>{
  const channel=parseInt(value,16)/255;
  return channel<=.04045?channel/12.92:((channel+.055)/1.055)**2.4;
 });
 const l=Math.cbrt(.4122214708*r+.5363325363*g+.0514459929*b);
 const m=Math.cbrt(.2119034982*r+.6806995451*g+.1073969566*b);
 const s=Math.cbrt(.0883024619*r+.2817188376*g+.6299787005*b);
 const point=[.2104542553*l+.793617785*m-.0040720468*s,
  1.9779984951*l-2.428592205*m+.4505937099*s,.0259040371*l+.7827717662*m-.808675766*s];
 lab.set(hex,point);
 return point;
}
function separation(a,b){
 const first=oklab(pigments.get(a)),other=oklab(pigments.get(b));
 return Math.hypot(...first.map((x,i)=>x-other[i]));
}
let pairs=0,borders=0;
const cases={};
let visits=0;
for(const name of fs.readdirSync(root+'data/campaigns').filter(f=>/^\d.*\.json$/.test(f)).sort()){
 const c=require(root+'data/campaigns/'+name),ids=new Set(c.active_cities);
 const active=c.cities.filter(s=>ids.has(s.id));
 const original={active,world:c.world,position:base.position};
 const wide={active,world:extent.world(c.world),position:reg.position,realms};
 const m=realms.districts(original),w=realms.districts(wide);
 assert.equal(w,realms.districts(wide));
 assert.equal(m,realms.districts(original));
 assert.equal(m.zones,w.zones,'projection change must not recompute the partition');
 assert.equal(m.areas,w.areas);
 const factions=c.factions.map(f=>f.id);
 for(const id of [...factions,'neutral']){
  const paint=pigment(id);
  assert.equal(paint,pigment(id,'#654321'),id+' should have an assigned display pigment');
  if(pigments.has(id))assert.equal(paint,pigments.get(id),id);
  pigments.set(id,paint);
 }
 const owners=active.map(r=>c.initial_owners[r.id]||'neutral');
 const adjacent=new Set(m.edges.map(({a,b})=>[owners[a],owners[b]].sort().join(',')));
 for(const [i,a] of factions.entries())for(const b of factions.slice(i+1)){
  const shared=adjacent.has([a,b].sort().join(','));
  assert(separation(a,b)>=(shared ? .19 : .14),name+' '+a+' vs '+b);
  pairs++;
  if(shared)borders++;
 }
 const {byId}=people.prepare({...wide,game:{cities:{}},catalog:{}});
 let total=0;
 for(const [i,site] of active.entries()){
  const area=m.areas.get(site.id);
  assert.equal(byId.get(site.id).area,area);
  assert(area>0&&/^M[\d. QMLZ]+Z$/.test(w.paths[i]),name+': '+site.id);
  total+=area;
  visits++;
 }
 cases[name]={n:active.length,area:total};
}
assert.equal(pairs,2855);assert.equal(borders,551);
assert.equal(pigments.size,59);
assert.notEqual(pigment('custom','#123456'),pigment('custom','#654321'));
console.log('Faction colors:',pairs,'pairs including',borders,'opening borders passed');
assert.equal(visits,4111);assert.equal(Object.keys(cases).length,29);
const routeTable=require(root+'config/route-geometry.json').routes;
let river=0,sea=0;
for(const [tag,row] of Object.entries(routeTable)){
 let last=reg.position({id:row.from});
 const result=[];
 for(const part of row.parts){
  const d=reg.path(part.d,row.to);
  result.push(d);
  if(part.mode==='sea'){assert.equal(reg.seaPath(part.d),d);sea++;}
  if(part.mode==='river')river++;
  for(const piece of d.split(/(?=M)/)){
   assert.match(piece,/^M[\d. L]+$/);
   const line=piece.slice(1).split('L').map(p=>p.split(' ').map(Number));
   assert.deepEqual(last,line[0],tag+' broken approach');
   assert(line.every(([x,y])=>x>0&&y>0&&x<extent.width&&y<extent.height));
   last=line.at(-1);
  }
 }
 assert.deepEqual(last,reg.position({id:row.to}),tag+' wrong destination');
 assert.equal(reg.path(row.parts.map(p=>p.d).join('')),result.join(''));
}
assert.equal(Object.keys(routeTable).length,569);assert.equal(river,193);assert.equal(sea,328);
assert.equal(Object.keys(GameMapGeoBridges.bridges).length,368);
for(const [key,bridge] of Object.entries(bridges.bridges)){
 const wide=GameMapGeoBridges.bridges[key];
 assert.deepEqual(wide.center,extent.fromBase(bridge.center));
 assert.equal(wide.d,extent.convert(bridge.d));
}
for(const [d,keys] of Object.entries(bridges.by_path))assert.deepEqual(GameMapGeoBridges.by_path[extent.convert(d)],keys);
for(const chart of [reg,base]){
 for(const [a,b,parts] of GameCanalLines){
  let prev=chart.position({id:a});
  for(const part of parts){
   const d=chart.path('M'+part.map(p=>p.join(' ')).join('L'));
   const xy=d.slice(1).split('L').map(p=>p.split(' ').map(Number));
   assert.deepEqual(xy[0],prev,'canal continuity '+a+' '+b);
   prev=xy.at(-1);
  }
  assert.deepEqual(prev,chart.position({id:b}));
 }
 const drawn=new Set(),shared=new Set();
 for(const route of Object.values(routeTable))for(const p of route.parts){
  if(p.mode!=='sea')continue;
  const line=chart.seaPath(p.d,drawn);
  for(const piece of line.split(/(?=M)/)){
   const coords=piece.slice(1).split('L');
   for(let i=1;i<coords.length;i++){
    const edge=[coords[i-1],coords[i]].sort().join(':');
    assert(!shared.has(edge),'dual sea stroke '+edge);
    shared.add(edge);
   }
  }
 }
 assert(shared.size>100);
}
extent.select(false);
assert.equal(base,GameMapRegistration);
assert.equal(bridges,GameMapGeoBridges);
const summary={cases,visits,cities:names.length,maxError,routes:Object.keys(routeTable).length,river,sea,bridges:Object.keys(bridges.bridges).length};
console.log(JSON.stringify(summary,null,2));
