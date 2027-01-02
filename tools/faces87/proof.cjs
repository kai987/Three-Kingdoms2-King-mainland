// Chain the user-requested replacements to their earlier immutable editions.
'use strict';
const fs=require('node:fs'), path=require('node:path'), crypto=require('node:crypto');
const assert=require('node:assert/strict');
const revisions=require('../../game/config/portrait-revisions.json');
const poses=require('../../docs/verification/faces87/angles.json');
const digest=bytes=>crypto.createHash('sha256').update(bytes).digest('hex');
const root=path.resolve(__dirname,'../..');
const current=require('../faces88/proof.cjs');
const priorSides={'san14-candidate-0292':274,'san14-candidate-0636':410};
const changes=new Map();
const crops=fs.readFileSync(path.join(root,'docs/verification/faces87/crops.csv'),'utf8').trim().split('\n').slice(1);
assert.equal(crops.length,23);
for(const row of crops){
 const [key,sheet,...fields]=row.split(',');
 const [x,y,side,hair]=fields.map(Number);
 assert(fields.length===4&&fields.map(Number).every(Number.isInteger));
 assert(x%2===0&&y%2===0&&side>=274);
 if(key.startsWith('kin-')){
  assert.equal(side,274);
  assert.equal(Math.floor(x/362),Math.floor((x+side-1)/362),key);
  assert.equal(Math.floor(y/362),Math.floor((y+side-1)/362),key);
 }
 const file='assets/'+(key.startsWith('kin-')?'frontier':'officers')+'/'+key+'.webp';
 const pose=poses[key], change=revisions[file];
 const raw=fs.readFileSync(path.join(root,'docs/verification/faces87/raw',sheet+'.png'));
 assert.equal(digest(raw),pose.source);
 assert(x>=0&&y>=0&&x+side<=raw.readUInt32BE(16)&&y+side<=raw.readUInt32BE(20));
 assert.equal(hair-y,pose.gap);
 assert(pose.gap>=.05*side&&pose.gap<=.1*side,key);
 assert(Number.isFinite(pose.yaw)&&Math.abs(pose.yaw)<=25&&Number.isFinite(pose.pitch)&&pose.pitch>-10&&pose.pitch<=16);
 assert(Math.abs(pose.yaw)>=10||pose.pitch<=0);
 assert.equal(pose.side,side);
 const bytes=fs.readFileSync(path.join(root,'game',file));
 const next=current.get('/'+file);
 if(next){
  assert.equal(next.before,pose.sha);
  assert.equal(next.priorSide,pose.side);
 }
 assert.equal(digest(bytes),next?.after??pose.sha);
 assert.equal(change.after,next?.after??pose.sha);
 assert.notEqual(change.before,change.after);
 assert.equal(bytes.readUInt16LE(26)&16383,next?.side??pose.side);
 assert.equal(bytes.readUInt16LE(28)&16383,next?.side??pose.side);
 changes.set('/'+file,{...change,side:next?.side??pose.side,priorSide:priorSides[key]});
}
assert.equal(changes.size,23);
for(const [file,edit] of current){
 if(!changes.has(file)){
  assert.equal(revisions[file.slice(1)].before,edit.before);
  changes.set(file,edit);
 }
}
function updated(file,previous){
 const item=revisions[file.replace(/^\//,'')];
 if(!item)return previous;
 assert.equal(item.before,previous,file);
 return item.after;
}
module.exports={changes,updated};
