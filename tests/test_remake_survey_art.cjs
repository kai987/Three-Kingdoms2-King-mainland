'use strict';
const fs=require('node:fs'),assert=require('node:assert/strict'),path=require('node:path');
const {sceneAsset,sceneForEvent}=require('../game/events.js');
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
const baseline=new Map(fs.readFileSync(path.join(root,'docs/verification/art31/before.csv'),'utf8')
 .trim().split(/\r?\n/).slice(1).map(line=>{
  const fields=line.split(',');
  return [fields[0],fields.slice(-2)];
 }));
const rows=require('../tools/art40/scope.json');
const repaint=new Map(fs.readFileSync(path.join(root,'docs/verification/art40/files.tsv'),'utf8')
 .trim().split(/\r?\n/).slice(1).map(line=>{
  const [id,w,h,source,standard,uhd,fallback]=line.split('\t');
  assert(['1671','1672','1673'].includes(w) && h==='941',id);
  return [id,{source,standard,uhd,fallback}];
 }));
assert.equal(rows.length,110);
assert.deepEqual(rows.filter(r=>r.regaliaOnly).map(r=>r.id),
 ['record-004','record-106','spring-town','record-143','record-062','record-068']);
assert.deepEqual(rows.filter(r=>r.movingRegalia).map(r=>r.id),['ganlu']);
const crowns=fs.readFileSync(path.join(root,'docs/verification/art40/crowns.csv'),'utf8')
 .trim().split(/\r?\n/).slice(1);
const remaining=new Set(['record-004','record-020','record-062','record-068','record-106','record-143',
 'record-154','record-163','record-188','spring-town','ganlu','record-007']);
for(const row of crowns){
 const [id,x,y,fx,fy,rx,ry,material,front,rear]=row.split(',');
 assert(remaining.delete(id)&&repaint.has(id),id);
 assert.equal((+fx + +rx)/2,Number(x),id);
 assert.equal((+fy + +ry)/2,Number(y),id);
 if(id==='record-007'){
  assert(Math.abs(fx-rx)>29 && Math.abs(fx-rx)<31);
  assert(rows.some(row=>row.id===id&&row.bowedRegalia));
 }else assert(Math.abs(fx-rx)>60,id);
 assert.deepEqual([Number(front),Number(rear)],[12,12]);
 assert.equal(material,['record-068','record-188','ganlu'].includes(id)?'coral':'jade',id);
}
assert.equal(remaining.size,0);
// Ganlu has two opposed sweeps, not the static vertical court curtains.
// The rear three attachment points are hidden by the emperor's hair.
const strands=fs.readFileSync(path.join(root,'docs/verification/art40/ganlu.csv'),'utf8')
 .trim().split(/\r?\n/).slice(1).map(row=>row.split(','));
assert.equal(strands.length,24);
for(const side of ['front','rear']){
 const group=strands.filter(r=>r[0]===side);
 assert.equal(group.length,12);
 const front=side==='front';
 const [left,top,right,bottom]=front?[353,253,541,257]:[543,490,711,495];
 for(const [i,entry] of group.entries()){
  const [index,x,y,x1,y1,x2,y2,tx,ty]=entry.slice(1).map(Number);
  const t=(i+.5)/12;
  assert.equal(index,i+1);
  assert(Math.abs(x-left-t*(right-left))<.001 && Math.abs(y-top-t*(bottom-top))<.001);
  assert(front ? tx<x2 && x2<x1 && x1<x : tx>x2 && x2>x1 && x1>x);
  assert(y1>y && ty>y && (front ? tx<x-150 : tx>x+60));
 }
 // Outermost rear tips curl upwards, the lower strands still trail down.
 if(!front)assert(group.filter(r=>+r[9]<+r[7]).length>=3);
}
assert.equal(rows.filter(r=>r.revision).length,25);
assert.equal(rows.filter(r=>r.revision==='綸巾').length,17);
assert.deepEqual(rows.filter(r=>r.hero).map(r=>r.id),['baima','changban']);
assert.equal(repaint.size,110);
assert.equal(rows.filter(r=>r.special).length,15);
assert(!repaint.has('record-183'));
assert.equal(sceneAsset('red-cliffs'),'/assets/loading/refined/river-dusk.webp');
for(const [kind,key] of Object.entries({
 historical_arc_wei:'record-062',historical_arc_ganlu:'ganlu',historical_arc_zhoumu:'record-004',
 historical_arc_lubu:'record-012',historical_gaopingling:'249-01',historical_tongguan:'211-07-tongguan',
 historical_arc_longzhong:'longzhong',historical_arc_baidi:'record-064',historical_memorial:'227-02',
 historical_nanzhong:'225-07',historical_arc_fire:'208-10',historical_longzhong:'207-09'
})){
 assert.equal(sceneAsset(sceneForEvent({kind})),'/assets/loading/history/'+key+'.webp',kind);
}
const checks=new Set();
for(const [key,w,h,input,display,large] of audit('map-544')){
 if(key==='rui'){
  const rui=require('../docs/verification/map-564/portraits.json').find(p=>p.id==='san14-candidate-0501');
  assert.equal(rui.material,'coral');
  const oil=require('../docs/verification/art46/installed.json')['/'+rui.path.replace(/^\//,'')];
  assert.equal(oil.old,rui.sha);
  assert.equal(oil.material,rui.material);
  assert.equal(hash(path.join(root,'game',rui.path)),oil.sha);
  continue;
 }
 assert(expected.delete(key)&&gallery.includes(key),key);
 assert.deepEqual(baseline.get('history/'+key+'.webp'),[display,large],key);
 assert(repaint.has(key),key);
 checks.add(display);
}
assert.equal(expected.size,0);
assert.equal(checks.size,54);
assert.equal(sceneAsset('historical-arc-xiyu'),'/assets/loading/history/record-201.webp');
const changed=new Set();
for(const {id,target,large,fallback} of rows){
 const entry=repaint.get(id);
 assert(entry,id);
 const file=(fallback||target).replace('game/assets/loading/','');
 const [old,oldLarge]=baseline.get(file);
 assert.notEqual(entry.standard,old);
 assert.notEqual(entry.uhd,oldLarge);
 changed.add(entry.standard);
 assert.equal(hash(path.join(root,target)),entry.standard,id);
 assert.equal(hash(path.join(root,large)),entry.uhd,id);
 if(fallback){
  assert.equal(entry.fallback,entry.standard);
  assert.equal(hash(path.join(root,fallback)),entry.standard);
 }else assert.equal(entry.fallback,'-');
}
assert.equal(changed.size,110);
assert.equal(hash(path.join(root,'game/assets/court/red-cliffs.webp')),repaint.get('red-fleet').standard);
for(const [file,stamps] of baseline){
 if(repaint.has(path.basename(file,'.webp')))continue;
 const target=path.join(root,'game/assets/loading',file);
 assert.deepEqual([hash(target),hash(path.join(path.dirname(target),'4k',path.basename(file)))],stamps,file);
}
console.log('110 updated paintings including the bowed Shaodi and Ganlu swinging strands, 99 preserved pairs, 54 prior repaints, scene links and Cao Rui verified');
