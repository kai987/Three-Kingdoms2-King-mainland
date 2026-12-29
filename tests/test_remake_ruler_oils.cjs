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
  const [p,q,s,r]=row.corners;
  const xs=row.corners.map(c=>c[0]);
  const span=(Math.max(...xs)-Math.min(...xs))/row.headWidth;
  assert(span>=1.54&&span<=1.86,path);
  for(const k of [0,1]){
   const mid=row.frontMid[k],centre=row.center[k];
   assert(Math.abs(2*mid+r[k]+s[k]-4*centre)<.001,path);
   assert(Math.abs(mid-(p[k]+q[k])/2-.72*(mid-centre)/6)<.001,path);
  }
  const scale=row.native/1024;
  assert(row.topOfHat/row.side>=.05&&row.topOfHat/row.side<=.1,path);
  for(const [u,v,lines] of [[p,q,row.front],[r,s,row.rear]]){
   const rear=lines===row.rear;
   let last=-Infinity;
   for(const [j,[x,y,h,angle]] of lines.entries()){
    const t=(j+.5)/12;
    for(const [k,value] of [x,y].entries()){
     const bow=rear?0:4*t*(1-t)*(row.frontMid[k]-(u[k]+v[k])/2);
     assert(Math.abs(value-u[k]-t*(v[k]-u[k])-bow)<=.501,path);
    }
    assert.equal(h,rear?drop*.75:drop,path);
    const tx=x+Math.sin(angle*Math.PI/180)*h,ty=y+Math.cos(angle*Math.PI/180)*h;
    assert(tx>last&&Math.abs(angle)<2,path);
    last=tx;
    if(rear){
     const side=(px,py)=>(v[0]-u[0])*(py-u[1])-(v[1]-u[1])*(px-u[0]);
     assert(side(...row.center)*side(tx,ty)<0,path);
    }
    assert((Math.min(x,tx)-8)*scale>row.left&&(Math.max(x,tx)+8)*scale<row.left+row.side,path);
    assert(y*scale>row.top&&ty*scale<row.top+row.side,path);
   }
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
console.log('161 rulers, 195 native 1080 squares and 19 crowns with 456 strands at 4:3 verified');

require('./test_remake_ceremonial_strands.cjs');
