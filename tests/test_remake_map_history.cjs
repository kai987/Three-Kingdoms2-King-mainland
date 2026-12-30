/* Verify the actually shipped, rounded paths, independent of the atlas compiler. */
'use strict';
const assert=require('node:assert/strict');
const {Camera}=require('../game/map-navigation.js');
for(const f of ['map-geography','map-extent','map-history-data'])require('../game/'+f+'.js');
require('../game/map-history.js');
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
 let inside=false;
 for(const section of d.split('M').slice(1)){
  const [start,...commands]=section.slice(0,-1).split(/(?=[QL])/);
  const points=[start.split(',').map(Number)];
  for(const cmd of commands){
   const [cx,cy,x1,y1]=cmd.slice(1).split(/[ ,]/).map(Number);
   if(cmd[0]==='L'){points.push([cx,cy]);continue;}
   assert.equal(cmd[0],'Q');
   const [x0,y0]=points.at(-1);
   for(let j=1;j<=12;j++){
    const t=j/12,a=1-t;
    points.push([a*a*x0+2*a*t*cx+t*t*x1,a*a*y0+2*a*t*cy+t*t*y1]);
   }
  }
  assert(points.length>=3&&points.flat().every(Number.isFinite));
  let [u,v]=points.at(-1);
  for(const [a,b] of points){
   if((b>y)!==(v>y)&&x<(u-a)*(y-b)/(v-b)+a)inside=!inside;
   u=a;v=b;
  }
 }
 return inside;
}
for(const row of sites){
 assert(row.name&&row.seat&&row.locality&&row.source&&row.ll.length===2);
 const [x,y]=project(...row.ll);
 assert(x>0&&x<width&&y>0&&y<height);
 assert(inverse([x,y]).every((v,i)=>Math.abs(v-row.ll[i])<1e-9));
 if(!row.d)assert(['oceo','halin','ksetra'].includes(row.id));
 else {assert(row.d.includes('Q'));assert(contains(row.d,x,y),row.id+' outside its displayed region');}
}
for(const theory of ['K','Q']){
 const places=sites.filter(p=>'KQ'.includes(p.region)?p.region===theory:true);
 assert.equal(places.length,216);
 const countries=places.filter(r=>r.d&&!'CA'.includes(r.region));
 assert.equal(countries.length,30);
 assert.equal(new Set(countries.map(GameMapHistory.placeColor)).size,30);
 for(const r of countries)assert.equal(GameMapHistory.placeColor(r,0),GameMapHistory.placeColor(r,1),r.id);

 const ids=new Map(places.map(p=>[p.id,p]));
 assert.equal(ids.size,places.length);
 assert.match(ids.get('jinlin').locality,/金陳/);
 assert.match(ids.get('langyaxiu').locality,/狼牙修/);
 const gulf=['jinlin','dunxun','panpan','langyaxiu'].map(key=>ids.get(key).ll[1]);
 assert.deepEqual(gulf,[...gulf].sort((a,b)=>b-a));
 assert.equal(ids.get('yamatai').seat,theory==='K'?'纏向':'吉野里');
 assert.equal(ids.get('kuna').region,theory);
 assert.equal(ids.get('toma').region,theory);
 assert.equal(ids.get('zhuya').seat,'徐聞');
 assert(contains(ids.get('zhuya').d,...project(109.7,19.2)),'Hainan remains with Zhuya');
 for(const key of ['funan','linyi','shan','pyu','jinlin','dunxun','panpan','langyaxiu','yediao','sidiao','shule','yueban']){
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
console.log('atlas: 160 campaign seats, 30 relocations, 23 supplementary sites, 10 western areas, 216 sites per theory, all mapped seats inside their polygons');
