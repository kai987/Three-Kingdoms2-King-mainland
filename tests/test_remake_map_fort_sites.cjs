// Check precomputed shoreline choices against the actual dated anchors, not
// against another copy of the site's coordinates in the UI.
'use strict';
const assert=require('node:assert/strict');
global.window=globalThis;
for(const name of ['map-registration','map-geography','map-canal-data','map-canal-art',
 'world-chart','land-chart','map-river-curves','project-map','map-geo-bridges','map-extent',
 'map-road-field','map-road-fit','map-bridge-banks','map-bridge-fit','map-fort-sites',
 'map-chronology','map-landscape'])require('../game/'+name+'.js');
const T=GameMapChronology,E=GameMapExtent,A=GameMapLandscape;
const files=[...require('../game/data/campaigns/index.json').catalogs,'supplements/279-11.json'];
const all=Object.keys(GameMapGeography.cities).map(id=>({id}));
const used=new Set();
let reads=0;
global.GameFortSites=new Proxy(GameFortSites,{get(s,k){
 reads++;
 assert(Object.hasOwn(s,k),'missing site '+k);
 used.add(k);
 return s[k];
}});
assert.equal(all.length,214);
assert.equal(files.length,30);
assert.match(T.seats(20810).lean[0],/臨濟/);
assert.match(T.seats(27911).lean[0],/高苑/);
assert.match(T.seats(20810).badong[0],/魚復/);
assert.match(T.seats(22209).badong[0],/永安/);
assert.match(T.seats(25912).jianping[0],/巫縣/);
assert.match(T.seats(26001).jianping[0],/巫城/);
function hitContains(x,y,poly){
 if(!poly)return true;
 const pts=poly.split(' ').map(p=>p.split(',').map(Number));
 return pts.length>=3&&pts.every(([a,b],i)=>{
  const [c,d]=pts[(i+1)%pts.length];
  return (c-a)*(y-b)-(d-b)*(x-a)>=0;
 });
}
for(const file of files){
 const scene=require('../game/data/'+file),eqc={};
 for(const wide of [true,false]){
  E.select(wide);
  reads=0;
  T.select(scene);
  const chart=GameMapRegistration;
  assert.equal(reads,all.length);
  const active=wide?all:all.filter(c=>scene.city_profiles[c.id]);
  const ids=new Set(active.map(c=>c.id));
  let calls=0;
  const draw=list=>chart.markers(list,c=>{calls++;return chart.position(c)},scene.city_profiles);
  const frame=draw(active);
  assert.equal(calls,0,'registered positions avoid a redundant density pass');
  T.select({...scene,year:scene.start_year+1,owners:{}});
  assert.equal(chart,GameMapRegistration);
  const subset=draw(active.slice(1));
  assert.equal(calls,0);
  for(const c of active){
   const p=frame.point(c),id=c.id,k=chart.iconScale(id);
   if(c!==active[0])assert.equal(p,subset.point(c));
   assert(hitContains(...p,frame.hitPolygon(id,ids)),id+' centre lost to neighbour');
   assert.equal(k,.52);
   assert(Math.abs(k*A.flagScale(k,true)-.395)<1e-6);
   assert(Math.abs(k*A.flagScale(k,false)-.805)<1e-6);
   if(wide){
    eqc[id]=p;
    const fit=GameFortSites[id+':'+chart.position(c).join(',')];
    assert.deepEqual(p,fit.slice(0,2));
    assert(fit[2]>0&&fit[2]<=.52,'legacy survey scale still present');
   }else{
    const q=E.fromBase(p);
    assert(Math.hypot(q[0]-eqc[id][0],q[1]-eqc[id][1])<.005,id+' changes bank');
   }
  }
  assert.equal(calls,0,'registered points should not need a fallback');
  assert.equal(reads,all.length+(wide?all.length:0),'site rescanned');
  if(wide&&chart.epoch===20810){
   assert(eqc.lean[1]>383&&eqc.badong[1]<566&&eqc.jiangxia[1]>584);
   assert(eqc.jianping[1]<566&&eqc.jianping[0]>eqc.badong[0]);
   assert(eqc.iki[1]<488&&eqc.tsushima[1]<476);
  }
 }
}
assert.equal(used.size,Object.keys(GameFortSites).length);
console.log('Map 3.16 · '+used.size+' dated fort sites, '+all.length+' nodes, '+files.length+' openings × 2 projections, one lookup per node per chart');
