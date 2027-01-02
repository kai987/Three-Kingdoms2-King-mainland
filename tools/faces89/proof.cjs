// Validate the reviewed crop, its native dimensions and the shipped bytes together.
'use strict';
const fs=require('node:fs'), path=require('node:path'), crypto=require('node:crypto');
const assert=require('node:assert/strict');
const revisions=require('../../game/config/portrait-revisions.json');
const poses=require('../../docs/verification/faces89/angles.json');
const delta=require('../../docs/verification/faces89/changes.json');
const pairs=require('../../docs/verification/faces89/comparison.json');
const root=path.resolve(__dirname,'../..');
const folder=path.join(root,'docs/verification/faces89');
const digest=bytes=>crypto.createHash('sha256').update(bytes).digest('hex');
const expected=new Set([
 ...['mu','teng','zhu','yan','xu','qinghe','quan'].map(n=>'historical-lady-'+n),
 ...['0383','0858','0595','0884','0798','0361','0649','0980','0617','0516','0962','0322'].map(n=>'san14-candidate-'+n),
 'historical-expansion-0024','kin-13','kin-15'
]);
require('../../game/officer-paintings.js');
const survey=fs.readFileSync(path.join(folder,'survey.csv'),'utf8').trim().split('\n').slice(1);
const prior=new Map(survey.map(row=>row.split(',').slice(3)));
assert.equal(prior.size,3234);
assert.equal(survey.filter(line=>line.startsWith('1,')).length,2946);
const changes=new Map();
const subsequent=require('../faces90/proof.cjs');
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
 const kin=key.startsWith('kin-');
 const file='assets/'+(kin?'frontier/bust':'officers')+'/'+key+'.webp';
 const next=subsequent.get('/'+file);
 assert.equal((kin?ClerkBusts:OfficerPaintings)[key],next?.side??side);
 if(!kin)assert.deepEqual(PortraitFraming[key].slice(0,3),[500,500,1000]);
 const pose=poses[key], item=delta[file];
 if(!raw.has(sheet)){
  const bytes=fs.readFileSync(path.join(folder,'raw',sheet+'.png'));
  raw.set(sheet,{sha:digest(bytes),w:bytes.readUInt32BE(16),h:bytes.readUInt32BE(20)});
 }
 const src=raw.get(sheet);
 assert.equal(src.sha,pose.source);
 assert(x+side<=src.w&&y+side<=src.h,key);
 if(sheet==='p020'){
  const parent=require('../../docs/verification/art54/sheets.json').p020;
  assert.equal(src.sha,parent.sha);
  assert(x>=parent.x[2]&&x+side<=parent.x[3]&&y+side<=parent.y[1]);
 }else if(src.w===src.h){
  const cell=src.w/2;
  for(const offset of [x,y])assert.equal(Math.floor(offset/cell),Math.floor((offset+side-1)/cell));
 }
 assert.equal(item.before,prior.get('game/'+file));
 assert.equal(pose.gap,hair-y);
 assert(pose.gap>=.05*side&&pose.gap<=.1*side,key);
 assert(Math.abs(pose.yaw)<=25&&pose.pitch>-10&&pose.pitch<=16,key);
 assert(Math.abs(pose.yaw)>=10||pose.pitch<=0,key);
 assert.equal(pose.side,side);
 assert.equal(item.side,side);
 assert.equal(item.after,pose.sha);
 assert.notEqual(item.after,item.before);
 if(next){
  assert.equal(next.before,item.after,file);
  assert.equal(next.priorSide,item.side,file);
 }
 const live=next||item;
 assert.equal(revisions[file].after,live.after);
 const data=fs.readFileSync(path.join(root,'game',file));
 assert.equal(digest(data),live.after);
 for(const i of [26,28])assert.equal(data.readUInt16LE(i)&16383,live.side);
 assert.equal(pose.nearest.length,3);
 assert.equal(pose.review.length>0,pose.nearest[0][0]>=.8);
 changes.set('/'+file,{...item,after:live.after,side:live.side});
}
assert.equal(expected.size,0);
assert.equal(new Set(pairs.map(p=>[p.a,p.b].sort().join('/'))).size,21);
assert.equal(pairs.length,21);
assert(pairs.every(p=>p.after<.8));
for(const [file,edit] of subsequent)if(!changes.has(file))changes.set(file,edit);
module.exports=changes;
