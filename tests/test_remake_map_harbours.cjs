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
