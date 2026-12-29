'use strict';
const fs=require('node:fs'),assert=require('node:assert/strict');
const {base,scope,ids}=require('../tools/art46/scope.cjs');
const {create}=require('../game/portraits.js');
const art=require('../docs/verification/art46/installed.json');
const approved=require('../docs/verification/art45/installed.json');
const names=new Set(),paths=new Set();
let crowns=0;
for(const i of scope){
 const {key,path,group}=base[i],source='/'+path,row=(art[source]||approved[source]);
 assert.equal(row.id,i);
 if(/royal/i.test(group)){
  crowns++;
  assert.equal(row.front.length,12,path);
  assert.equal(row.rear.length,12,path);
  const drop=row.front[0][2];
  assert(drop>0,path);
  for(const [x,y,h] of [...row.front,...row.rear]){
   assert.equal(h,drop,path);
   const scale=row.native/1024;
   assert(x*scale>row.left&&x*scale<row.left+row.side,path);
   assert(y*scale>row.top&&(y+h)*scale<row.top+row.side,path);
  }
 }
 const data=fs.readFileSync('game/'+path);
 assert.equal(data.readUInt16LE(26)&16383,1080,path);
 assert.equal(data.readUInt16LE(28)&16383,1080,path);
 assert(!paths.has(path),path);
 paths.add(path);
 names.add(key);
 if(CourtRulers[key])assert.equal(CourtRulers[key],1080,key);
 if(OfficerPaintings[key])assert.equal(OfficerPaintings[key],1080,key);
 const frame=PortraitFraming[key+(path.includes('/imperial/')?'@royal':'')];
 if(['painting','mainRoyal','royal'].includes(group)&&frame)assert.deepEqual(frame.slice(0,3),[500,500,1000]);
 for(const [k,v] of Object.entries(CourtCostumes[key]||{}))if(k!=='from')assert.equal(v,1080);
}
assert.deepEqual([names.size,paths.size,ids.length],[161,195,183]);
assert.equal(crowns,19);
for(const courtDress of [false,true]){
 const api=create({courtDress});
 for(const key of names){
  for(const size of ['roster','detail','library','battle']){
   const asset=api.asset(key,size);
   assert(asset,key);
   assert(paths.has(asset.path.slice(1)),asset.path);
   assert.equal(asset.width,1080,key);
   assert.equal(asset.height,1080,key);
   if(asset.crop)assert.deepEqual(asset.crop,[0,0,1],key);
  }
 }
 assert.equal(api.asset('world-zhouhu-guard').width,274);
}
console.log('161 rulers, 195 native 1080 squares and 19 crowns with 456 equal-drop strands verified');
