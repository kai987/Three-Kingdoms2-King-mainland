'use strict';
const assert=require('node:assert/strict');
const R=require('../game/map-realms.js');
const width=150,height=96,step=2,ox=-50,oy=-120;
const costs=new Uint8Array(width*height).fill(1);
const zones=new Uint16Array(width*height);
const mesh={grid:{width,height,step,ox,oy,costs},zones,areas:new Map([['A',40000],['B',40000]])};
const sites=[['A',ox+17,oy+15],['B',ox+267,oy+151]];
function fill(){
 for(let row=0;row<height;row++){
  zones.fill(1,row*width,row*width+width/2);
  zones.fill(2,row*width+width/2,(row+1)*width);
 }
}
function locate(owners=['one','one']){
 const result=R.titleSites(mesh,sites,owners,['君主','勢力']);
 for(const {i,x,y} of result){
  const p=Math.floor((y-oy)/step)*width+Math.floor((x-ox)/step);
  assert.equal(owners[zones[p]-1],owners[i]);
  assert.notEqual(costs[p],3);
 }
 return result.map(t=>[+(t.x-ox).toFixed(8),+(t.y-oy).toFixed(8)]);
}
fill();
// Exact mass centre, ignoring asymmetric seat positions and large empty corners.
assert.deepEqual(locate(),[[150,96]]);
mesh.areas.set('B',120000);
assert.deepEqual(locate(),[[187.5,96]]);
mesh.areas.set('B',40000);
assert.deepEqual(locate(['one','two']),[[75,96],[225,96]]);
assert.deepEqual(locate(),[[150,96]]);
// A lake beneath the centroid must not send the title to the edge of the realm.
for(let row=47;row<49;row++)costs.fill(3,row*width+74,row*width+76);
const [[x,y]]=locate();
assert(Math.hypot(x-150,y-96)<8);
costs.fill(1);
// A foreign enclave in the middle cannot host a title.
for(let row=42;row<54;row++)zones.fill(0,row*width+69,row*width+81);
const [[u,v]]=locate();
assert(Math.hypot(u-150,v-96)<38);
fill();
sites[0]=['A',ox+149,oy+95];
const [[a,b]]=locate();
assert(Math.hypot(a-150,b-96)>8&&Math.hypot(a-150,b-96)<35);
console.log('Centred labels: symmetric land, unequal areas, changed owner, lake, enclave and crowded centre passed');
// One district with a detached, uninhabited second region and an islet
// too small to fit two glyphs. Use dry area independently on either side.
zones.fill(1);
for(let y=0;y<height;y++){
 zones.fill(0,y*width+95,y*width+102);
 zones.fill(0,y*width+138,(y+1)*width);
}
zones.fill(1,144,147);
sites[0]=['A',ox+31,oy+51];
mesh.areas.set('A',210000);
const parts=R.titleSites(mesh,sites,['one','neutral'],['百乘','']);
assert.equal(parts.length,2);
assert(parts.every(t=>t.i===0));
assert(parts[0].size>parts[1].size&&parts[0].area>parts[1].area);
assert(Math.abs(parts[0].x-ox-95)<.01&&Math.abs(parts[1].x-ox-240)<.01);
assert(Math.abs((parts[0].area+parts[1].area)/210000-1)<.001);
console.log('Detached districts: separate centroids, dry areas and sizes, no tiny island spill passed');

// A very large, clear two-character realm can now reach the new cap.
// The same land with a longer label must still fit between the edges.
zones.fill(1);
mesh.areas.set('A',5000000);
const title=name=>R.titleSites(mesh,sites,['one','neutral'],[name,''])[0];
const empire=title('西晉');
assert.equal(empire.size,72);
assert.equal(empire.size,require('../gis/map-contract.json').survey.titleSize.max);
assert.equal(title('大漢').size,empire.size);
assert(title('代北鮮卑').size<empire.size);
mesh.areas.set('A',1151460);
assert.equal(title('孫吳').size,42);
console.log('Realm area, maximum title size, long names and unchanged lower range passed');
