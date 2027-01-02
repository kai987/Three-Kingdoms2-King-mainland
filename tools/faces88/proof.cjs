// Validate the reviewed crop, its native dimensions and the shipped bytes together.
'use strict';
const fs=require('node:fs'), path=require('node:path'), crypto=require('node:crypto');
const assert=require('node:assert/strict');
const revisions=require('../../game/config/portrait-revisions.json');
const poses=require('../../docs/verification/faces88/angles.json');
const delta=require('../../docs/verification/faces88/changes.json');
const pairs=require('../../docs/verification/faces88/comparison.json');
const root=path.resolve(__dirname,'../..');
const folder=path.join(root,'docs/verification/faces88');
const digest=bytes=>crypto.createHash('sha256').update(bytes).digest('hex');
const expected=new Set([
 ...['mu','teng','zhu','yan','zhang','xu','qinghe','xie','quan','nanyang'].map(n=>'historical-lady-'+n),
 ...['0383','0825','0858'].map(n=>'san14-candidate-'+n),
 'world-okjeo-chief','world-matsura-chief',
]);
const subsequent=require('../faces89/proof.cjs');
const changes=new Map();
const raw=new Map();
const crops=fs.readFileSync(path.join(folder,'crops.csv'),'utf8').trim().split('\n').slice(1);
assert.equal(Object.keys(delta).length,expected.size);
assert.equal(Object.keys(poses).length,expected.size);
for(const line of crops){
 const [key,sheet,...fields]=line.split(',');
 assert(expected.delete(key),key);
 const [x,y,side,hair]=fields.map(Number);
 assert(fields.length===4&&fields.map(Number).every(Number.isInteger));
 assert(x>=0&&y>=0&&x%2===0&&y%2===0&&side>=274);
 const ruler=key.startsWith('world-');
 if(ruler)assert.equal(side,1080);
 const file='assets/'+(ruler?'court/rulers':'officers')+'/'+key+'.webp';
 const pose=poses[key], item=delta[file];
 if(!raw.has(sheet)){
  const bytes=fs.readFileSync(path.join(folder,'raw',sheet+'.png'));
  raw.set(sheet,{sha:digest(bytes),w:bytes.readUInt32BE(16),h:bytes.readUInt32BE(20)});
 }
 const src=raw.get(sheet);
 assert.equal(src.sha,pose.source);
 assert(x+side<=src.w&&y+side<=src.h,key);
 if(src.w===1024&&src.h===1536){
  assert.equal(Math.floor(x/512),Math.floor((x+side-1)/512));
  assert.equal(Math.floor(y/768),Math.floor((y+side-1)/768));
 }
 assert.equal(pose.gap,hair-y);
 assert(pose.gap>=.05*side&&pose.gap<=.1*side,key);
 assert(Math.abs(pose.yaw)<=25&&pose.pitch>-10&&pose.pitch<=16,key);
 assert(Math.abs(pose.yaw)>=10||pose.pitch<=0,key);
 assert.equal(pose.side,side);
 assert.equal(item.side,side);
 assert.equal(item.after,pose.sha);
 assert.notEqual(item.after,item.before);
 const next=subsequent.get('/'+file);
 if(next){
  assert.equal(next.before,item.after,file);
  assert.equal(next.priorSide,item.side,file);
 }
 const live=next||item;
 assert.equal(revisions[file].after,live.after);
 const data=fs.readFileSync(path.join(root,'game',file));
 assert.equal(digest(data),live.after);
 for(const i of [26,28])assert.equal(data.readUInt16LE(i)&16383,live.side);
 assert(pose.nearest.length>=1&&pose.nearest[0][0]<(ruler ? .85 : .80),key);
 changes.set('/'+file,{...item,after:live.after,side:live.side});
}
assert.equal(expected.size,0);
const bao=poses['san14-candidate-0825'];
assert(bao.eyeSpan>bao.oldSpan);
assert.equal(new Set(pairs.map(p=>[p.a,p.b].sort().join('/'))).size,21);
assert.equal(pairs.length,21);
assert(pairs.every(p=>p.after<p.before));
for(const [file,edit] of subsequent)if(!changes.has(file))changes.set(file,edit);
module.exports=changes;
