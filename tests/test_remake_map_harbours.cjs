// Public projection, cache invalidation, directed voyages and shared access.
'use strict';
const assert=require('node:assert/strict');
for(const name of ['map-corridors','map-registration','map-geography','map-canal-data','map-canal-art','world-chart',
 'land-chart','map-river-curves','project-map','map-geo-bridges','map-extent','map-road-field',
 'map-road-fit','map-bridge-banks','map-bridge-fit','map-fort-sites','map-harbour-data','map-harbours','map-chronology'])require('../game/'+name+'.js');
const select=(id,wide)=>{
 GameMapExtent.select(wide);
 GameMapChronology.select({id});
 return GameMapRegistration;
};
const map=select('mainland208-10',true);
const landing=map.harbourRoad('badong@568,507');
const node=map.wharf({anchor:'badong',position:[568,507],status:'active'});
assert.deepEqual(node.berth,landing.position);
assert.deepEqual(node.position,landing.position);
assert.equal(node.status,'active');
const outward=map.path('M491 578L568 507M568 507L555 476');
assert(outward.includes('L'+landing.position.join(' ')+'M'+landing.position.join(' ')+'L'));
assert(outward.endsWith('L'+landing.start.join(' ')));
const atQinghe='M873 245L873 245';
const quay=map.harbourRoad('qinghe@873,245');
assert.equal(map.path(atQinghe,'pingyuan'),quay.d);
assert.equal(map.path(atQinghe,'qinghe'),'M'+quay.points.map(p=>p.join(' ')).reverse().join('L'));
assert(map.path('M825 273L873 245'+atQinghe).endsWith('L'+quay.start.join(' ')));
const a=map.harbourRoad('nanhai@796,824');
assert.strictEqual(a,map.harbourRoad('nanhai@797,825'));
const routes=require('../game/data/campaigns/208-10.json');
const scene=GameHarbours.scene(map,d=>d);
for(const r of [...routes.river_routes,...routes.sea_routes,...routes.exploration_routes]){
 for(const i of [0,r.draw.length-1]){
  assert.notEqual(scene.approach(r,i),null,r.id);
  assert.equal(scene.approach(r,i),'',r.id);
 }
}
const icons=scene.icons();
assert.equal([...icons.matchAll(/data-landing=/g)].length,scene.entries.size);
assert.match(icons,/href="#quay-sea"/);
assert.match(icons,/href="#quay-river"/);
assert.equal(GameHarbours.scene(map,d=>d).entries.size,0);
const key=Object.keys(GameHarbourData.roads).find(s=>s.startsWith('jiangxia@'));
const early=select('mainland184-02',true).harbourRoad(key);
const late=select('mainland279-11',true).harbourRoad(key);
assert.notDeepEqual(early.start,late.start);
assert.deepEqual(early.position,late.position);
const other=select('mainland208-10',false).harbourRoad('badong@568,507');
assert.notDeepEqual(other.position,landing.position);
assert.deepEqual(GameMapExtent.fromBase(other.position),landing.position);
let calls=0;
const wrapped=GameHarbours.register({position(c){calls++;return map.position(c)},path:d=>d},true);
assert.strictEqual(wrapped.harbourRoad(a.key),wrapped.harbourRoad('nanhai@797,825'));
assert.equal(calls,1);
const points=GameHarbourData.lanes['491,578:568,507'];
let projections=0;
const extent=GameMapExtent;
globalThis.GameMapExtent={...extent,equalArea(...args){projections++;return extent.equalArea(...args)}};
const local=GameHarbours.register({},false);
const forward=local.path('M491 578L568 507');
assert.equal(projections,points.length);
assert.equal(local.path('M568 507L491 578'),'M'+forward.slice(1).split('L').reverse().join('L'));
assert.equal(projections,points.length);
globalThis.GameMapExtent=extent;
console.log('Harbour overlays, dates, projections, relay and cache reuse verified');

// Check every surveyed opening, including conditional canals
// and discoveries, with and without the registered city centres.
for(const name of ['map-gis-data','map-survey','map-india','map-silk-road','map-zhouhu','map-xiyu','map-survey-view','regional-art','map-gis'])require('../game/'+name+'.js');
GameMapExtent.select(true);
const contract=require('../gis/map-contract.json');
assert.equal(contract.portWidth,2.8);
assert.equal(contract.shoreTolerance,.125);
const anchors=new Map(require('node:fs').readFileSync(require('node:path').join(
 __dirname,'..',contract.evidence,'ports.tsv'),'utf8').trim().split('\n').slice(1).map(row=>{
 const fields=row.split('\t');
 assert(+fields[8]<=contract.shoreTolerance&&+fields[9]<=contract.portWidth/2);
 assert.equal(+fields[10],contract.portWidth);
 return [fields[0],fields.slice(6,8).map(Number)];
}));
assert.equal(anchors.size,145);
// Hejian and Anping need distinct banks even after the Lu canal opens.
const hebei=require('node:fs').readFileSync(require('node:path').join(
 __dirname,'..',contract.survey.hebei,'ports.tsv'),'utf8').trim().split('\n').slice(1);
assert.equal(hebei.length,24);
for(const row of hebei){
 const [id,,,x,y,distance]=row.split('\t');
 assert(+distance<=contract.shoreTolerance);
 if(id==='hejian@855,166')anchors.set(id,[1134.0625,359.25]);
 assert.deepEqual([+x,+y],anchors.get(id));
}
const [,portId,pieces,jetty]=GameGISData.roads[374];
assert.deepEqual(pieces.at(-1)[1].at(-1),anchors.get(portId));
assert.deepEqual(jetty,[anchors.get(portId),GameGISData.ports[portId][1]]);
assert(Math.hypot(...anchors.get(portId).map((v,i)=>v-anchors.get('anping@115.55,37.98')[i]))>contract.portWidth);
const island=JSON.parse(require('node:fs').readFileSync(require('node:path').join(
 __dirname,'..',contract.survey.extension),'utf8'));
const [lon,lat]=island.features.find(f=>f.properties.name==='州胡港').geometry.coordinates;
const pier=[Math.round((lon-72)*26*16)/16,Math.round((50-lat)*30*16)/16];
const {port,access}=GameZhouhu;
assert.deepEqual(pier,access[2][0][1].at(-1));
assert(Math.hypot(...pier.map((p,i)=>p-access[3][1][i]))<=contract.shoreTolerance);
anchors.set(port,pier);
assert.equal(anchors.size,contract.ports);
assert.equal(GameHarbours.portScale,.028);
for(const [,w,h] of icons.matchAll(/data-landing="[^"]+".*?scale\(([-.\d]+) ([.\d]+)\)/g)){
 assert.equal(Math.abs(+w),.028);
 assert.equal(+h,.028);
}
const surveyed=new Set();
let surveyedOpenings=0,appearances=0;
for(const [date,edition] of Object.entries(GameGISData.dates)){
 const chart=GameGIS.register(GameMapRegistration,date,true);
 const activeIds=new Set(Object.keys(edition.sites));
 const routes=GameGISData.voyages.filter(v=>activeIds.has(v.from)&&activeIds.has(v.to));
 const opts={activeIds,riverLines:[],seaRoutes:routes,discoveredIds:new Set()};
 const frame=chart.gis.scene(opts);
 assert.equal(frame,chart.gis.scene(opts));
 if(!surveyedOpenings){
  // Exercise a camp at an existing harbour without adding a fictitious route.
  const camp=routes.flatMap(v=>v.stops)[0].split('@')[0];
  const local=chart.gis.scene({...opts,camp});
  assert.match(local.icons,/href="#port-xiongnu-(river|sea)"/);
  assert.equal(local,chart.gis.scene({...opts,camp}));
  assert.equal(chart.gis.scene(opts).icons,frame.icons);
  assert(!frame.icons.includes('#port-xiongnu-'));
 }
 const seen=new Set();
 for(const [,id,x,y,w,h] of frame.icons.matchAll(/<use data-landing="([^"]+)"[^>]*translate\(([-.\d]+) ([-.\d]+)\) scale\(([-.\d]+) ([.\d]+)\)/g)){
  assert(!seen.has(id)&&frame.hasLanding(id));
  assert.deepEqual([+x,+y],anchors.get(id),id);
  assert.deepEqual([Math.abs(+w),+h],[.028,.028]);
  seen.add(id);surveyed.add(id);appearances++;
 }
 assert.deepEqual(seen,new Set(routes.flatMap(v=>v.stops)));
 const centres=new Map(Object.entries(edition.sites).map(([k,t])=>[k,t[0]]));
 assert.equal(chart.gis.scene({...opts,centres}).icons,frame.icons);
 assert(!chart.gis.scene({...opts,seaRoutes:[]}).icons.includes('data-landing='));
 surveyedOpenings++;
}
assert.equal(surveyedOpenings,30);
assert.deepEqual(surveyed,new Set(anchors.keys()));
console.log(surveyedOpenings,'epochs',surveyed.size,'registered ports',appearances,'appearances at 2.8 units');
