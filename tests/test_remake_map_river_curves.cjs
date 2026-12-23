'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
for(const file of ['map-registration','map-geography','map-river-curves','map-geo-bridges']){
 require('../game/'+file+'.js');
}
const html = fs.readFileSync(__dirname+'/../game/index.html','utf8');
assert.ok(html.indexOf('/map-river-curves.js')>0&&html.indexOf('/map-river-curves.js')<html.indexOf('/project-map.js'));
const original=GameMapGeography.paths, curves=GameRiverCurves;
const ports={'873 245':[1149,394.1],'932 218':[1158.3,388.2],'964 199':[1180.92,381.9],'995 187':[1203.9,375.6]};
const snapshot=JSON.stringify(original);
let scans=0;
globalThis.GameRiverCurves=new Proxy(curves,{ownKeys(obj){scans++;return Reflect.ownKeys(obj)}});
require('../game/project-map.js');
require('../game/map-extent.js');
const tag='879 168:956 135',bohai='941 165:956 135',zhangwu='956 135:933 141';
for(const id of [tag,bohai,zhangwu])assert.ok(curves[id]?.length>3,id);
for(const wide of [false,true,false]){
 GameMapExtent.select(wide);
 for(const [id,line] of Object.entries(curves)){
  const [a,b]=id.split(':');
  const old=original[id];
  for(const [key,i] of [[a,0],[b,-1]]){
   const point=line.at(i);
   if(ports[key]){
    const eq=GameMapExtent.fromBase(point);
    assert(Math.hypot(eq[0]-ports[key][0],eq[1]-ports[key][1])<.002,id+' registered 208 wharf');
   }else assert.deepEqual(point,old.at(i),id+' unchanged berth');
  }
  for(const reverse of [false,true]){
   const input='M'+(reverse?[b,a]:[a,b]).join('L');
   const points=reverse?[...line].reverse():line;
   const expected='M'+points.map(pt=>pt.join(' ')).join('L');
   const path=GameMapRegistration.path(input);
   assert.equal(path,wide?GameMapExtent.convert(expected):expected,id+' registered path');
   assert.equal(GameMapRegistration.path(input),path);
  }
 }
}
assert.equal(scans,1,'the static chart is registered only once');
assert.equal(JSON.stringify(original),snapshot,'registered curves leave the campaign survey untouched');
console.log('River art:',Object.keys(curves).length,'lanes, two projections, fixed and dated endpoints, reverse travel, one registration');
