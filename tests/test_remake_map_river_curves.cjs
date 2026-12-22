'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
for(const file of ['map-registration','map-geography','map-river-curves','map-geo-bridges']){
 require('../game/'+file+'.js');
}
const html = fs.readFileSync(__dirname+'/../game/index.html','utf8');
assert.ok(html.indexOf('/map-river-curves.js')>0&&html.indexOf('/map-river-curves.js')<html.indexOf('/project-map.js'));
const original=GameMapGeography.paths, curves=GameRiverCurves;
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
  assert.deepEqual(line[0],old[0],id+' upstream berth');
  assert.deepEqual(line.at(-1),old.at(-1),id+' downstream berth');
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
console.log('River art:',Object.keys(curves).length,'lanes, two projections, fixed endpoints, reverse travel, one registration');
