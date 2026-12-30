'use strict';
const fs=require('node:fs'),assert=require('node:assert/strict'),path=require('node:path');
const {sceneAsset,sceneForEvent}=require('../game/events.js');
const hash=p=>require('node:crypto').createHash('sha256').update(fs.readFileSync(p)).digest('hex');
const root=path.resolve(__dirname,'..');
const audit=k=>fs.readFileSync(path.join(root,'docs/verification',k,'art.tsv'),'utf8').trim().split('\n').slice(1).map(line=>line.split('\t'));
const covers=require('../docs/verification/event-oils/covers.json');
function checkBanner(id,cover){
 assert.equal(covers[id],cover,id);
 assert.equal(sceneAsset(id),'/assets/event-scenes/'+id+'.webp',id);
 assert.ok(fs.existsSync(path.join(root,'game',sceneAsset(id))),id);
}
const expected=new Set(['baima']);
for(const [id,original] of audit('map-510')){
 if(!original.startsWith('game/assets/event-scenes/'))continue;
 checkBanner(path.basename(original,'.webp'),id);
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
// The previous 110-image manifest remains immutable. Only the two new
// paintings, Liu Shan's cap and the twelve crown studies supersede it.
const revisions=require('../docs/verification/art47/files.json');
assert.deepEqual(new Set(Object.keys(revisions)), new Set([
 '191-10','record-179','record-155',...crowns.map(row=>row.split(',')[0])
]));
for(const [id,{previous,files,source}] of Object.entries(revisions)){
 const old=repaint.get(id);
 assert.deepEqual(previous,[old.standard,old.uhd],id);
 assert.notEqual(old.source,source);
 assert(files.every((f,i)=>/^[0-9a-f]{64}$/.test(f)&&f!==previous[i]));
 repaint.set(id,{source,standard:files[0],uhd:files[1],fallback:old.fallback==='-'?'-':files[0]});
}
const threads=fs.readFileSync(path.join(root,'docs/verification/art47/threads.csv'),'utf8')
 .trim().split('\n').slice(1).map(row=>row.split(','));
assert.equal(threads.length,264);
// The low-angle portraits show the underside. Check the two projected short
// rims independently of the renderer. A reversed winding hides the far
// attachments behind the board even when the drops are the correct length.
const rims=fs.readFileSync(path.join(root,'docs/verification/art47/rims.csv'),'utf8')
 .trim().split('\n').slice(1).map(row=>row.split(','));
const rightFacing=['record-062','record-068','record-106','record-154','record-163'];
assert.equal(rims.length,10);
assert.deepEqual(new Set(rims.map(r=>r[0])),new Set(threads.map(r=>r[0]).filter(id=>id!=='record-007')));
for(const [id,...values] of rims){
 const [cx,cy,x0,y0,x1,y1,u0,v0,u1,v1,mx,my,head]=values.map(Number);
 assert(Math.abs(2*mx+u0+u1-4*cx)<.001,id);
 assert(Math.abs(2*my+v0+v1-4*cy)<.001,id);
 // The centre of the rounded forehead rim leads its chord by 0.72 cun.
 for(const [m,c,p,q] of [[mx,cx,x0,x1],[my,cy,y0,y1]])
  assert(Math.abs(m-(p+q)/2-.72*(m-c)/6)<.001,id);
 assert.equal(Math.sign(x0-u0),rightFacing.includes(id)?1:-1,id);
 assert(Math.hypot(x0-u0,y0-v0)>Math.hypot(x1-x0,y1-y0),id);
 const span=(Math.max(x1,u1)-Math.min(x0,u0))/head;
 assert(span>=1.5&&span<=1.91,id);
 for(const [,end,n,x,y,tx,ty] of threads.filter(t=>t[0]===id)){
  const [a,b,c,d]=end==='rear'?[u0,v0,u1,v1]:[x0,y0,x1,y1];
  const t=(n-.5)/12;
  assert(Math.abs(x-a-(c-a)*t)<.002,id+' '+end+' '+n);
  if(end==='rear'){
   assert(Math.abs(y-b-(d-b)*t)<.002,id);
   const side=(px,py)=>(c-a)*(py-b)-(d-b)*(px-a);
   assert(side(cx,cy)*side(tx,ty)<0,id+' obscured rear rim');
  }else{
   // Reconstruct the actual painted quadratic and locate the knot by
   // bisection, independent of the renderer's closed-form attachment.
   const arc=(p,q,m,z)=>p+(q-p)*z+4*z*(1-z)*(m-(p+q)/2);
   let lo=0,hi=1;
   for(let j=0;j<28;j++){
    const mid=(lo+hi)/2;
    if(arc(a,c,mx,mid)<a+(c-a)*t)lo=mid;else hi=mid;
   }
   assert(Math.abs(y-arc(b,d,my,lo))<.002,id+' floating knot '+n);
  }
 }
}
for(const row of crowns){
 const id=row.split(',')[0];
 if(id==='ganlu')continue; // The moving strands are checked by arc length below.
 const lengths=[];
 for(const side of ['front','rear']){
  const list=threads.filter(t=>t[0]===id&&t[1]===side);
  assert.equal(list.length,12);
  assert(new Set(list.map(t=>t[8])).size>=10);
  assert(new Set(list.map(t=>t[9])).size>=8);
  let last=0;
  for(const [i,t] of list.entries()){
   const [n,x,y,tx,ty,length,angle,gain]=t.slice(2).map(Number);
   assert(n===i+1&&tx>last&&ty>y&&Math.abs(angle)<12&&gain>0&&gain<1.2,id);
   assert(Math.abs(Math.hypot(tx-x,ty-y)-length)<.002);
   assert.equal(length,+list[0][7]);
   last=tx;
  }
  lengths.push(+list[0][7]);
 }
 assert.equal(3*lengths[0],4*lengths[1],id);
 if(id==='record-062')assert.equal(lengths[0],320,id);
 if(id==='record-163')assert.equal(lengths[0],282,id);
}
// Ganlu has two opposed sweeps, not the static vertical court curtains.
// The rear three attachment points are hidden by the emperor's hair.
const strands=fs.readFileSync(path.join(root,'docs/verification/art47/ganlu.csv'),'utf8')
 .trim().split(/\r?\n/).slice(1).map(row=>row.split(','));
assert.equal(strands.length,24);
for(const side of ['front','rear']){
 const group=strands.filter(r=>r[0]===side);
 assert.equal(group.length,12);
 const front=side==='front';
 const [left,top,right,bottom]=front?[353,253,541,257]:[543,490,711,495];
 const tips=[];
 for(const [i,entry] of group.entries()){
  const [index,x,y,x1,y1,x2,y2,tx,ty]=entry.slice(1).map(Number);
  const t=(i+.5)/12;
  assert.equal(index,i+1);
  assert(Math.abs(x-left-t*(right-left))<.001 && Math.abs(y-top-t*(bottom-top))<.001);
  assert(front ? tx<x2 && x2<x1 && x1<x : tx>x2 && x2>x1 && x1>x);
  assert(y1>y && ty>y && (front ? tx<x-150 : tx>x+60));
  // Independently measure the emitted curves by subdividing the painted
  // path. The renderer itself integrates the speed of the cubic.
  let px=x,py=y,length=0;
  for(let j=1;j<=2048;j++){
   const v=j/2048,u=1-v;
   const at=(a,b,c,d)=>a*u**3+3*b*u*u*v+3*c*u*v*v+d*v**3;
   const nx=at(x,x1,x2,tx),ny=at(y,y1,y2,ty);
   length+=Math.hypot(nx-px,ny-py);
   px=nx;py=ny;
  }
  assert(Math.abs(length-(front?232:174))<.002,side+' '+index+' arc length '+length);
  assert(tips.every(([a,b])=>Math.hypot(tx-a,ty-b)>13),'overlapping terminal beads');
  tips.push([tx,ty]);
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
checkBanner('red-cliffs','../refined/river-dusk');
for(const [kind,key] of Object.entries({
 historical_arc_wei:'record-062',historical_arc_ganlu:'ganlu',historical_arc_zhoumu:'record-004',
 historical_arc_lubu:'record-012',historical_gaopingling:'249-01',historical_tongguan:'211-07-tongguan',
 historical_arc_longzhong:'longzhong',historical_arc_baidi:'record-064',historical_memorial:'227-02',
 historical_nanzhong:'225-07',historical_arc_fire:'208-10',historical_longzhong:'207-09'
})){
 checkBanner(sceneForEvent({kind}),key);
}
const ceremonial=require('../docs/verification/art53/edition.json').assets;
const checks=new Set();
for(const [key,w,h,input,display,large] of audit('map-544')){
 if(key==='rui'){
  const rui=require('../docs/verification/map-564/portraits.json').find(p=>p.id==='san14-candidate-0501');
  assert.equal(rui.material,'coral');
  const oil=require('../docs/verification/art46/installed.json')['/'+rui.path.replace(/^\//,'')];
  assert.equal(oil.old,rui.sha);
  assert.equal(oil.material,rui.material);
  const current=ceremonial[path.posix.join('game',rui.path)];
  assert.equal(current.base,oil.sha);
  assert.equal(hash(path.join(root,'game',rui.path)),current.sha);
  continue;
 }
 assert(expected.delete(key)&&gallery.includes(key),key);
 assert.deepEqual(baseline.get('history/'+key+'.webp'),[display,large],key);
 assert(repaint.has(key),key);
 checks.add(display);
}
assert.equal(expected.size,0);
assert.equal(checks.size,54);
checkBanner('historical-arc-xiyu','record-201');
// Carry the original court paintings through both revisions. The old
// geometry above remains the baseline. Check the final paths separately.
for(const line of crowns){
 const id=line.split(',')[0];
 const {target,large,fallback}=rows.find(r=>r.id===id);
 const old=repaint.get(id), standard=ceremonial[target], uhd=ceremonial[large];
 assert.equal(old.standard,standard.base,id);
 assert.equal(old.uhd,uhd.base,id);
 if(fallback){
   assert.equal(old.fallback,ceremonial[fallback].base,id);
   assert.equal(standard.sha,ceremonial[fallback].sha,id);
 }
 repaint.set(id,{standard:standard.sha,uhd:uhd.sha,fallback:fallback?standard.sha:'-'});
}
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
console.log('110 paintings including 15 revisions, 99 preserved pairs, 264 hanging strands, Ganlu sweeps, scene links and Cao Rui verified');
