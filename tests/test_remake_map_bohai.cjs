'use strict';
const assert=require('node:assert/strict');
for(const name of ['map-corridors','map-registration','map-geography','map-canal-data','map-canal-art','world-chart',
 'land-chart','map-river-curves','project-map','map-geo-bridges','map-extent','map-road-field',
 'map-road-fit','map-bridge-banks','map-bridge-fit','map-fort-sites','map-harbour-data','map-harbours','map-chronology'])require('../game/'+name+'.js');
for(const name of ['map-gis-data','map-survey','map-india','map-silk-road','map-zhouhu','map-xiyu','map-coasts','map-shores','map-survey-view','map-road-survey','regional-art','map-gis'])require('../game/'+name+'.js');
GameMapExtent.select(true);
const d=GameGISData;
const branch='941,165:992,184',bay='sea425:992,184:west',hai='941,165:956,135';
const north=[hai,'879,168:956,135','956,135:933,141'];
const edited=GameSurveyView.bohai(d);
const sea=edited.voyages.filter(v=>v.group==='sea'&&[v.from,v.to].includes('bohai'));
const southern=sea.filter(v=>v.parts.some(([k])=>k===branch));
assert.equal(southern.length,8);
assert.deepEqual(sea.filter(v=>!southern.includes(v)).map(v=>v.to).sort(),['liaodong','liaoxi']);
assert(!d.paths[bay]);
assert(!d.voyages.some(v=>v.parts.some(([k])=>k===branch)));
const gate=[1180.3125,336.1875];
assert.deepEqual(d.paths[branch][1].at(-1),gate);
assert.deepEqual(edited.paths[bay][1][0],gate);
const ids=new Set([bay,'sea425:993,155:west','992,184:1048,233']);
const key=(p,q)=>[String(p),String(q)].sort().join(':');
function edges(p){return p.slice(1).map((q,i)=>key(p[i],q));}
// Any subset on its own and either direction must retain the entire union.
for(let mask=1;mask<8;mask++){
 const keys=new Set(north.filter((_,i)=>mask&(1<<i)));
 const ink=GameSurveyView.northernInk(keys);
 const all=[...keys].flatMap(k=>edges(d.paths[k][1]));
 const shown=[...keys].flatMap(k=>edges(ink(k,d.paths[k][1])));
 assert.equal(shown.length,new Set(all).size);
 assert.deepEqual(new Set(shown),new Set(all));
}
for(const reverse of [false,true]){
 const seen=new Set(),shown=[];
 for(const k of ids){
  const [mode,ps]=edited.paths[k];
  for(const [,part] of GameSurveyView.visibleReaches(seen,k,mode,ps,reverse))shown.push(...edges(part));
 }
 assert.equal(new Set(shown).size,shown.length);
}
let views=0,journeys=0;
const unavailable={};
for(const folder of ['campaigns','supplements']){
 for(const path of require('../game/data/'+folder+'/index.json').catalogs){
  const base=require('../game/data/'+path),date=String(base.start_year*100+base.start_month);
  for(const full of [false,true]){
   const activeIds=new Set(full?Object.keys(d.dates[date].sites):base.active_cities);
   const {gis}=GameGIS.register(GameMapRegistration,date,full);
   const options={activeIds,riverLines:base.river_routes,seaRoutes:base.sea_routes,discoveredIds:new Set()};
   const scene=gis.scene(options);
   assert.equal(scene,gis.scene(options));
   assert(scene.lines.includes('data-river-reach="'+branch+'"'),date);
   assert(scene.lines.includes('data-water-section="'+bay+'"'));
   assert(scene.lines.includes('data-river-reach="'+hai+'"'));
   assert(!scene.hasLanding('bohai@992,184'));
   assert(scene.icons.includes('translate(1144.6875 366.4375)'));
   assert(scene.lines.includes('1144.6875 366.4375'));
   for(const [x,y] of [[1105.3125,352.875],[1105.3125,357.375],[1162.375,442.5625],[1157.25,442.5625]]){
    assert.equal(scene.icons.split('data-ferry-bank="'+x+','+y+'"').length,2);
   }
   for(const v of sea){
    if(!activeIds.has(v.from)||!activeIds.has(v.to)){
     unavailable[v.id]=(unavailable[v.id]||0)+1;
     continue;
    }
    const path=(a,b)=>gis.journey(v.id,a,b)[1].d.slice(1).split('L');
    const forward=path(v.from,v.to);
    assert.deepEqual(forward,path(v.to,v.from).reverse());
    assert.equal(forward.includes(gate.join(' ')),southern.includes(v));
    assert.equal(forward.includes('1172.938 326.562'),!southern.includes(v));
    journeys+=2;
   }
   views++;
  }
 }
}
assert.equal(views,60);
assert.equal(journeys,1140);
assert.deepEqual(unavailable,{'xindu:bohai:sea':20,'bohai:jianan:sea':10});
const prev=GameGIS.register(GameMapRegistration,'20810',true,false,false,true).gis;
assert(!prev.journey('bohai:beihai:sea','bohai','beihai')[1].d.includes(gate.join(' ')));
console.log('Bohai: both outlets, no overdraw, shared approaches, port and legacy verified',views,journeys);
