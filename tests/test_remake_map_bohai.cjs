'use strict';
const assert=require('node:assert/strict');
for(const name of ['map-corridors','map-registration','map-geography','map-canal-data','map-canal-art','world-chart',
 'land-chart','map-river-curves','project-map','map-geo-bridges','map-extent','map-road-field',
 'map-road-fit','map-bridge-banks','map-bridge-fit','map-fort-sites','map-harbour-data','map-harbours','map-chronology'])require('../game/'+name+'.js');
for(const name of ['map-gis-data','map-survey','map-india','map-silk-road','map-zhouhu','map-xiyu','map-coasts','map-shores','map-ice-surfaces','map-survey-view','map-road-survey','regional-art','map-gis'])require('../game/'+name+'.js');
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
const oldGate=[1180.3125,336.1875],gate=[1180.232941136,337.722940966];
assert.deepEqual(d.paths[branch][1].at(-1),oldGate);
assert.deepEqual(edited.paths[branch][1].at(-1),gate);
const earlier=GameSurveyView.bohai(d,true);
assert.deepEqual(earlier.paths[bay][1][0],oldGate);
assert.deepEqual(earlier.paths[branch],d.paths[branch]);
assert.deepEqual(earlier.voyages,edited.voyages);
for(const k of Object.keys(earlier.paths))
 if(k!==branch&&k!==bay)assert.deepEqual(earlier.paths[k],edited.paths[k]);
assert.deepEqual(edited.paths[bay][1][0],gate);
const ids=new Set([bay,'sea425:993,155:west','992,184:1048,233']);
const key=(p,q)=>[String(p),String(q)].sort().join(':');
function edges(p){return p.slice(1).map((q,i)=>key(p[i],q));}
// Any subset on its own and either direction must retain the entire union.
for(let mask=1;mask<8;mask++){
 const keys=new Set(north.filter((_,i)=>mask&(1<<i)));
 const ink=GameSurveyView.riverInk(d.paths,keys);
 const all=[...keys].flatMap(k=>edges(d.paths[k][1]));
 const shown=[...keys].flatMap(k=>ink(k,[['river',d.paths[k][1]]]).flatMap(([,ps])=>edges(ps)));
 assert.equal(shown.length,new Set(all).size);
 assert.deepEqual(new Set(shown),new Set(all));
}
// Include mouth-split exploration paths, reversed approaches and changes
// to visibility on the same chart. No phantom bridges across removed runs.
const chart=Object.keys(edited.paths);
for(const keys of [new Set(chart),new Set(chart.filter((_,i)=>i%2)),new Set(chart.filter(k=>edited.paths[k][0]==='explore'))]){
 const ink=GameSurveyView.riverInk(edited.paths,keys);
 for(const reverse of [false,true]){
  const all=new Set(),once=new Set();
  function collect(target,pieces){
   for(const [mode,ps] of pieces){
    if(mode!=='river')continue;
    for(let i=1;i<ps.length;i++){
     if(String(ps[i-1])===String(ps[i]))continue;
     const segment=key(ps[i-1],ps[i]);
     if(target===once)assert(!target.has(segment),segment);
     target.add(segment);
    }
   }
  }
  for(const k of keys){
   const [mode,ps]=edited.paths[k];
   const raw=GameSurveyView.reaches(GameMapSurvey,k,mode,ps,reverse);
   const shown=ink(k,raw,reverse);
   collect(all,raw);
   collect(once,shown);
   assert.deepEqual(shown.filter(([m])=>m!=='river'),raw.filter(([m])=>m!=='river'));
   if(GameIceSurfaces[k]&&raw.some(([m])=>m==='river'))assert(shown.some(([m])=>m==='river'),k);
  }
  assert.deepEqual(once,all);
 }
}
const union=new Set(edges(edited.paths[bay][1]));
for(const k of ids)if(k!==bay){
 for(const id of GameCoasts.refs[k])
  for(const edge of edges(GameCoasts.lanes[Math.abs(id)-1]))union.add(edge);
}
for(const reverse of [false,true])for(const order of [ids,[...ids].reverse()]){
 const seen=new Set(),shown=[];
 for(const k of order){
  const [mode,ps]=edited.paths[k];
  for(const [,part] of GameSurveyView.visibleReaches(seen,k,mode,ps,reverse))shown.push(...edges(part));
 }
 assert.equal(new Set(shown).size,shown.length);
 assert.deepEqual(new Set(shown),union);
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
// A completed canal is also an inland overlay for the realm mask.
const canalChart=GameGIS.register(GameMapRegistration,'27911',true).gis;
const canals=d.voyages.filter(v=>v.group==='canal');
const open=canalChart.scene({activeIds:new Set(canals.flatMap(v=>[v.from,v.to])),
 riverLines:canals.map(v=>({...v,mode:'river'})),seaRoutes:[],discoveredIds:new Set()});
for(const v of canals)for(const [k] of v.parts)assert(open.riverSections.has(k),k);
const prev=GameGIS.register(GameMapRegistration,'20810',true,false,false,true).gis;
assert(!prev.journey('bohai:beihai:sea','bohai','beihai')[1].d.includes(gate.join(' ')));
for(const legacy of [false,true,false]){
 const select=()=>GameMapChronology.select({id:'mainland208-10'},true,false,false,false,legacy);
 select();
 const chart=GameMapRegistration;
 const route=chart.gis.journey('bohai:beihai:sea','bohai','beihai')[1].d;
 assert.equal(route.includes(oldGate.join(' ')),legacy);
 assert.equal(route.includes(gate.join(' ')),!legacy);
 select();
 assert.equal(GameMapRegistration,chart);
}
console.log('Bohai: both outlets, no overdraw, shared approaches, port and legacy verified',views,journeys);

// The new seven sections retain their gates, both voyage directions, and
// the common offshore tail even if the exploration layer was painted first.
{
 const latest=GameSurveyView.outlets(edited);
 const changes=Object.keys(edited.paths).filter(k=>latest.paths[k]!==edited.paths[k]);
 assert.equal(changes.length,7);
 const voyages=latest.voyages.filter(v=>v.parts.some(([k])=>changes.includes(k)));
 assert.equal(voyages.length,34);
 const ids=Object.keys(latest.paths).filter(k=>['sea','explore'].includes(latest.paths[k][0]));
 const expected=new Set();
 function paint(k,seen,rev){
  const [mode,ps]=latest.paths[k];
  return GameSurveyView.visibleReaches(seen,k,mode,ps,rev)
   .filter(([m])=>m!=='river').flatMap(([,path])=>edges(path));
 }
 for(const k of ids)for(const edge of paint(k,new Set(),false))expected.add(edge);
 for(const rev of [false,true]){
  const seen=new Set(),shown=(rev?ids.slice().reverse():ids).flatMap(k=>paint(k,seen,rev));
  assert.equal(shown.length,expected.size);
  assert.deepEqual(new Set(shown),expected);
 }
 let checked=0;
 for(const date of Object.keys(d.dates))for(const full of [false,true]){
  const current=GameGIS.register(GameMapRegistration,date,full).gis;
  const legacy=GameGIS.register(GameMapRegistration,date,full,false,false,false,false,true).gis;
  for(const v of voyages){
   if(![v.from,v.to].every(k=>d.dates[date].sites[k]))continue;
   const journey=(api,a,b)=>api.journey(v.id,a,b)[1].d.slice(1).split('L');
   const points=journey(current,v.from,v.to);
   assert.deepEqual(points,journey(current,v.to,v.from).reverse());
   assert.notDeepEqual(points,journey(legacy,v.from,v.to));
   checked++;
  }
 }
 console.log('Revised mouths, independent replay lines and shared sea ink:',checked,'paired map services');
}
