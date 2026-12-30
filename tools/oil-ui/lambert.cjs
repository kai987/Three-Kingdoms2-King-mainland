// Project legacy grid cell centres through the same inverse transform used
// by the game. Mark every shore cell, river and its neighbours off limits.
'use strict';
const fs=require('node:fs');
const assert=require('node:assert/strict');
require('../../game/map-geography.js');
require('../../game/map-extent.js');
const geo=globalThis.GameMapGeography,extent=globalThis.GameMapExtent;
const grid=new Uint8Array(676*512);
let n=0;
for(const run of Buffer.from(geo.land,'base64')){
 const end=n+(run&63)+1;
 grid.fill(run<64?1:run>=192?2:0,n,end);
 n=end;
}
assert.equal(n,grid.length);
for(const p of extent.isthmus)grid[p]=0;
for(const [p,length] of geo.water)grid.fill(2,p,p+length);
const dest=Buffer.alloc(1352*1024*4);
for(let j=1;j<511;j++)for(let i=1;i<675;i++){
 const p=j*676+i;
 if(grid[p]===2)continue;
 let protectedCell=false;
 for(let v=-1;v<=1;v++)for(let u=-1;u<=1;u++)
  if(grid[p+v*676+u]!==grid[p])protectedCell=true;
 if(protectedCell)continue;
 for(let y=j*2;y<j*2+2;y++)for(let x=i*2;x<i*2+2;x++){
  const [a,b]=extent.fromBase([x+.5,y+.5]);
  const col=Math.floor((a+312)*2),row=Math.floor((b+300)*2);
  if(col<0||col>=4368||row<0||row>=4200)continue;
  dest.writeUInt32LE(2*(1+row*4368+col)+grid[p],(y*1352+x)*4);
 }
}
fs.writeFileSync('build/oil-ui/lambert.bin',dest);
