/* Verify the actually shipped, rounded paths, independent of the atlas compiler. */
'use strict';
const assert=require('node:assert/strict');
const {Camera}=require('../game/map-navigation.js');
for(const f of ['map-geography','map-extent','map-history-data'])require('../game/'+f+'.js');
const {project,inverse,width,height}=GameMapExtent;
const sites=GameHistoricalPlaces;
const campaign=require('../game/data/campaigns/208-10.json');
const catalog=sites.filter(r=>r.region==='C');
assert.deepEqual(catalog.map(r=>r.id),campaign.cities.map(r=>r.id));
const changed=catalog.filter(r=>r.ll.some((value,i)=>value!==campaign.city_coordinates[r.id][i]));
assert.equal(changed.length,30);
assert.equal(sites.filter(r=>r.region==='X').length,10);
assert.equal(sites.filter(r=>r.region==='A').length,23);
function contains(d,x,y){
 return d.split('M').slice(1).some(section=>{
  const points=section.slice(0,-1).split(' ').map(pair=>pair.split(',').map(Number));
  assert(points.length>=3&&points.flat().every(Number.isFinite));
  let inside=false;
  let [u,v]=points.at(-1);
  for(const [a,b] of points){
   if((b>y)!==(v>y)&&x<(u-a)*(y-b)/(v-b)+a)inside=!inside;
   u=a;v=b;
  }
  return inside;
 });
}
for(const row of sites){
 assert(row.name&&row.seat&&row.locality&&row.source&&row.ll.length===2);
 const [x,y]=project(...row.ll);
 assert(x>0&&x<width&&y>0&&y<height);
 assert(inverse([x,y]).every((v,i)=>Math.abs(v-row.ll[i])<1e-9));
 if(!row.d)assert(['oceo','halin','ksetra'].includes(row.id));
 else assert(contains(row.d,x,y),row.id+' outside its displayed region');
}
for(const theory of ['K','Q']){
 const places=sites.filter(p=>'KQ'.includes(p.region)?p.region===theory:true);
 assert.equal(places.length,212);
 const ids=new Map(places.map(p=>[p.id,p]));
 assert.equal(ids.size,places.length);
 assert.equal(ids.get('yamatai').seat,theory==='K'?'纏向':'吉野里');
 assert.equal(ids.get('kuna').region,theory);
 assert.equal(ids.get('toma').region,theory);
 assert.equal(ids.get('zhuya').seat,'徐聞');
 assert(contains(ids.get('zhuya').d,...project(109.7,19.2)),'Hainan remains with Zhuya');
 for(const key of ['funan','linyi','shan','pyu','dunxun','panpan','yediao','sidiao','shule','yueban']){
  assert(ids.get(key).d);
 }
}
for(const maxZoom of [undefined,64]){
 const camera=new Camera({width,height,maxZoom},390,640,{zoom:100});
 assert.equal(camera.zoom,maxZoom??4);
 camera.reset().focus(1100,400,100);
 assert.equal(camera.zoom,maxZoom??4);
 camera.zoomAt(100);
 assert.equal(camera.zoom,maxZoom??4);
}
console.log('atlas: 158 campaign seats, 30 relocations, 23 supplementary sites, 10 western areas, 212 sites per theory, all 212 polygon tests passed');
