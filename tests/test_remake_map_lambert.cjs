'use strict';
const assert=require('node:assert/strict');
for(const name of ['map-corridors','map-registration','map-geography','map-canal-data','map-canal-art','world-chart',
 'land-chart','map-river-curves','project-map','map-geo-bridges','map-extent','map-road-field',
 'map-road-fit','map-bridge-banks','map-bridge-fit','map-fort-sites','map-harbour-data','map-harbours','map-chronology'])require('../game/'+name+'.js');
for(const name of ['map-gis-data','map-survey','map-india','map-silk-road','map-zhouhu','map-xiyu','map-coasts','map-shores','map-ice-surfaces','map-survey-view','map-road-survey','regional-art','map-gis'])require('../game/'+name+'.js');
// With the on-demand renderer available, topology comes from the same
// dated records on both sides of a projection switch.
globalThis.GameLambert={};
const extent=GameMapExtent;
const project=xy=>extent.equalArea(...extent.inverse(xy)).map(n=>+n.toFixed(3));
let total=0,paths=0,landings=0,dates=0;
const parse=html=>Array.from(html.matchAll(/ d="(M[-\d .MLZ]+)"/g),m=>m[1]);
for(const [date,edition] of Object.entries(GameGISData.dates)){
 const activeIds=new Set(Object.keys(edition.sites));
 const services=GameGISData.voyages.filter(r=>r.group!=='canal').map(r=>({...r,mode:r.group==='river'?'river':'sea'}));
 const arg={activeIds,riverLines:services.filter(r=>r.mode==='river'),seaRoutes:services.filter(r=>r.mode==='sea'),discoveredIds:new Set()};
 function scene(wide){
  extent.select(wide);
  const reg=GameGIS.register(GameMapRegistration,date,false);
  assert.equal(reg.gis.lambert,!wide);
  const layer=reg.gis.scene(arg);
  assert.equal(reg.gis.scene(arg),layer);
  return {reg,layer};
 }
 const wide=scene(true),local=scene(false);
 for(const id of activeIds){
  assert.deepEqual(local.reg.position({id}),project(wide.reg.position({id})));
  total++;
 }
 const geometry=layer=>parse(layer.lines+layer.spans);
 const old=geometry(wide.layer),converted=geometry(local.layer);
 assert(old.length>1&&old.length===converted.length);
 for(let i=0;i<old.length;i++){
  const expected=old[i].replace(/([-\d.]+) ([-\d.]+)/g,(_,x,y)=>project([+x,+y]).join(' '));
  assert(converted[i]===expected,date+' stroke '+i);
 }
 assert.deepEqual(local.layer.labelObstacles.map(r=>r.position),wide.layer.labelObstacles.map(r=>project(r.position)));
 paths+=converted.length;landings+=local.layer.labelObstacles.length;dates++;
}
assert.equal(dates,30);
assert(landings>0);
const {pigment}=require('../game/map-landscape.js');
assert.equal(pigment('wei'),'#2467ac');
assert.equal(pigment('gongsun'),'#190005');
console.log({dates,total,paths,landings});
// A winter ice polygon uses the same projection as its wet path.
require('../game/map-ice.js');
const [[section,[key,d]]]=Object.entries(GameIceSurfaces);
const group={},lane={dataset:{waterSection:section}};
GameMapIce.draw({dataset:{projection:'laea'},querySelector:s=>s==='#map-ice-field'?group:null,querySelectorAll:()=>[lane]}, {ice:{[key]:{state:1}}});
assert(group.innerHTML.includes('d="'+d.replace(/([-\d.]+) ([-\d.]+)/g,(_,x,y)=>project([+x,+y]).join(' '))+'"'));
