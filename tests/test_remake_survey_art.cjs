'use strict';
const fs=require('node:fs'),assert=require('node:assert/strict'),path=require('node:path');
const {sceneAsset}=require('../game/events.js');
const hash=p=>require('node:crypto').createHash('sha256').update(fs.readFileSync(p)).digest('hex');
const root=path.resolve(__dirname,'..');
const audit=k=>fs.readFileSync(path.join(root,'docs/verification',k,'art.tsv'),'utf8').trim().split('\n').slice(1).map(line=>line.split('\t'));
const expected=new Set(['baima']);
for(const [id,original] of audit('map-510')){
 if(!original.startsWith('game/assets/event-scenes/'))continue;
 assert.equal(sceneAsset(path.basename(original,'.webp')),'/assets/loading/history/'+id+'.webp');
 expected.add(id);
}
assert.equal(expected.size,54);
const gallery=fs.readFileSync(path.join(root,'game/loading-cover.js'),'utf8');
const assets=path.join(root,'game/assets/loading/history');
const checks=new Set();
for(const [key,w,h,input,display,large] of audit('map-544')){
 if(key==='rui'){
  const rui=require('../docs/verification/map-564/portraits.json').find(p=>p.id==='san14-candidate-0501');
  assert.equal(rui.material,'coral');
  assert.equal(hash(path.join(root,'game',rui.path)),rui.sha);
  continue;
 }
 assert(expected.delete(key)&&gallery.includes(key),key);
 assert.equal(hash(path.join(assets,key+'.webp')),display);
 assert.equal(hash(path.join(assets,'4k',key+'.webp')),large);
 checks.add(display);
}
assert.equal(expected.size,0);
assert.equal(checks.size,54);
console.log('54 distinct repainted covers, both sizes, 53 event references and Cao Rui verified');
