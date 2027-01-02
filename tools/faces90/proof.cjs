// The current WebP, registry, individual reference and reviewed crop must agree.
'use strict';
const assert=require('node:assert/strict');
const fs=require('node:fs'),path=require('node:path'),crypto=require('node:crypto');
const root=path.resolve(__dirname,'../..');
const folder=path.join(root,'docs/verification/faces90');
const read=file=>fs.readFileSync(path.join(folder,file));
const subjects=JSON.parse(read('subjects.json'));
const changes=JSON.parse(read('changes.json'));
const angles=JSON.parse(read('angles.json'));
const revisions=require('../../game/config/portrait-revisions.json');
const hash=data=>crypto.createHash('sha256').update(data).digest('hex');
require('../../game/officer-paintings.js');
const portraits=require('../../game/portraits.js').create();
const roster=new Map(subjects.map(t=>[t.key,t]));
const crops=read('crops.csv').toString().trim().split('\n').slice(1);
const verified=new Map(),sources=new Map();
assert.equal(roster.size,20);
assert.equal(Object.keys(changes).length,20);
assert.equal(Object.keys(angles).length,20);
for(const line of crops){
 const [key,sheet,px,py,edge,top,option,selected]=line.split(',');
 if(selected!=='1')continue;
 const t=roster.get(key);
 assert(roster.delete(key),key);
 const {before,after,option:chosen}=angles[key];
 const [x,y,side,hair]=[px,py,edge,top].map(Number);
 assert([x,y,side,hair].every(Number.isInteger));
 assert.equal(option,chosen);
 assert.equal(after.gap,hair-y);
 assert(x>=0&&y>=0&&x%2===0&&y%2===0&&side>=274);
 assert(after.gap*100>=5*side&&after.gap*100<=10*side);
 if(!sources.has(sheet))sources.set(sheet,read('raw/'+sheet+'.png'));
 const src=sources.get(sheet);
 assert.equal(hash(src),after.source,key);
 assert(x+side<=src.readUInt32BE(16)&&y+side<=src.readUInt32BE(20),key);
 const civil=/^(local|kin)-/.test(t.k);
 if(civil){
  assert.equal(side,274);
  assert.equal(src.readUInt32BE(16),1448);
  assert.equal(src.readUInt32BE(20),1086);
  for(const p of [x,y])assert.equal(Math.floor(p/362),Math.floor((p+side-1)/362));
 }
 const art=civil?portraits.civilAsset(t.k):portraits.asset(t.k,'roster');
 assert.equal('game'+art.path,t.file);
 assert.equal(!!art.mirror,t.mirrored);
 assert.equal(art.width,side);
 assert.equal(art.height,side);
 const file=art.path.slice(1),item=changes[file];
 assert.equal(item.before,t.sha);
 assert.equal(before.sha,t.sha);
 assert.equal(item.after,after.sha);
 assert.notEqual(item.after,item.before);
 assert.equal(item.side,side);
 assert.equal(revisions[file].after,item.after);
 const bytes=fs.readFileSync(path.join(root,t.file));
 assert.equal(hash(bytes),item.after);
 for(const offset of [26,28])assert.equal(bytes.readUInt16LE(offset)&16383,side);
 assert.equal(after.passes,2);
 assert(before.yaw*after.yaw>0&&Math.abs(after.yaw)>=10&&Math.abs(after.yaw)<=25,key);
 assert(after.pitch>=-5&&after.pitch<=8&&after.pitch<before.pitch,key);
 for(const [field,limit] of [['roll',5],['chin',10]]){
  assert(Math.abs(after[field])<=limit&&Math.abs(after[field])<Math.abs(before[field]),key);
 }
 verified.set(art.path,item);
}
assert.equal(roster.size,0);
assert.equal(verified.size,20);
module.exports=verified;
