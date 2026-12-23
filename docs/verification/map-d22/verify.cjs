'use strict';
const fs=require('fs'),assert=require('assert/strict'),sharp=require('sharp');
const b='build/d22/',site='build/m315/public/d22/',grid=require('./grid.json');
const read=f=>JSON.parse(fs.readFileSync(f));
const src=read(b+'map.json'),p=read(b+'plan.json'),show=read(site+'control.json');
assert.deepEqual(src,require('./survey.json'));
const W=1248,H=1200,m=fs.readFileSync(b+'banks.raw');
const inside=([x,y])=>x>=0&&x<W&&y>=0&&y<H;
const wet=v=>inside(v)&&!!m[(v[1]|0)*W+(v[0]|0)];
const pos=([x,y])=>[(x-grid.l)*8,(y-grid.t)*8];
const dist=([x,y],[a,b])=>Math.hypot(x-a,y-b);
const mix=({a,z},t)=>a.map((x,i)=>x+(z[i]-x)*t);
function offset(q,d){
 const t=d.a.reduce((s,v,i)=>s+(q[i]-v)*(d.z[i]-v),0)/(d.length*d.length);
 return dist(mix(d,Math.min(1,Math.max(0,t))),q);
}
assert.equal(require('crypto').createHash('sha256').update(m).digest('hex'),'c8a57270dfbd094fda41937c842e5e531181bd291c6a22874207d95e8835e810');
const townIDs=src.towns.filter(t=>inside(pos([t.a,t.b]))).map(t=>t.id).sort();
assert.deepEqual(townIDs,grid.towns.map(t=>t.k).sort());
assert.deepEqual(townIDs,show.towns.map(t=>t.id).sort());
for(const t of show.towns){
 const v=src.towns.find(v=>v.id===t.id);
 assert(t.name&&v.a===t.a&&v.b===t.b&&dist(t.p,pos([v.x,v.y]))<.001&&!wet(t.p));
}
console.log('city registry & display anchors',townIDs.length,'unaltered; cut edge',show.towns.filter(t=>!inside(t.p)).map(t=>t.id));
console.log('old tile catalogue differences',grid.towns.filter(t=>!show.towns.some(q=>t.k===q.id&&t.x===q.a&&t.y===q.b)).map(t=>t.k));
assert.equal(p.lines.length,105);
assert.deepEqual(p.loose,[]);
assert.equal(p.decks.length,28);
for(const d of p.decks){
 assert(inside(d.a)&&inside(d.z)&&!wet(d.a)&&!wet(d.z));
 for(let t=1;t<=9;t++)assert(wet(mix(d,t/10)));
}
assert.equal(p.ports.length,15);
assert.equal(p.gangways.length,p.ports.length);
for(const v of p.ports){
 const orig=src.ports.find(s=>s.id===v.id),r=p.lines.find(s=>s.port===v.id),d=p.gangways.find(d=>d.id===v.id);
 assert(orig.kind===v.kind&&dist(pos(orig.p),v.p)<.001);
 assert(wet(v.p)&&!wet(d.a)&&dist(v.p,d.z)<.01&&dist(r.ps.at(-1),v.p)<.01);
 assert(r.ps.some(q=>dist(q,d.a)<1));
}
const spans=p.decks.concat(p.gangways);
let waterGap=0;
for(const r of p.lines){
 for(const q of [r.ps[0],r.ps.at(-1)])if(inside(q)){
  assert(p.ports.some(v=>dist(v.p,q)<2)||p.towns.some(v=>dist(v.p,q)<8)||p.lines.some(s=>s!==r&&s.ps.some(v=>dist(v,q)<1.5)),'unmatched end at '+q);
 }
 for(const q of r.ps.filter(wet)){
  const gap=Math.min(...spans.map(d=>offset(q,d)));
  waterGap=Math.max(waterGap,gap);
  assert(gap<3.1,'uncovered water at '+q+' gap '+gap);
 }
}
for(const q of p.passes.concat(p.forks))assert(!wet(q)&&p.lines.some(r=>r.ps.some(v=>dist(v,q)<1)));
for(const q of p.ferries)assert(p.ports.some(v=>v.kind==='river'&&dist(v.p,q)<.01));
for(const {kind,p:[x,y],size} of p.boats){
 const dx=Math.ceil(size*.5),dy=Math.ceil(size*(kind==='sea-junk'?.47:.33));
 for(let j=-dy;j<=dy;j++)for(let i=-dx;i<=dx;i++)assert(wet([x+i,y+j]));
}
console.log('paths',p.lines.length,'unattached 0; dry bridge ends',p.decks.length*2,'wet bridge samples',p.decks.length*9);
console.log('max distance to straight deck or gangway for wet path samples (8x)',waterGap.toFixed(3));
console.log('passes',p.passes.length,'forks',p.forks.length,'landings',p.ports.length,'including ferries',p.ferries.length,'boats',p.boats.length);
(async()=>{
 const raw=async file=>sharp(file).removeAlpha().resize(3744,3600,{fit:'fill'}).raw().toBuffer();
 const a=await raw(b+'terrain.png'),z=await raw(b+'surface.png');
 let locked=0;
 for(let y=0;y<3600;y++)for(let x=0;x<3744;x++)if(Math.min(x,y,3743-x,3599-y)<4){
  const i=(3744*y+x)*3;
  for(let c=i;c<i+3;c++)assert.equal(a[c],z[c]);
  locked++;
 }
 console.log('raw terrain border matching RGB pixels',locked);
 for(const file of ['roads','d22','terrain']){
  const meta=await sharp(site+file+'.webp').metadata();
  assert.deepEqual([meta.width,meta.height],[3744,3600]);
 }
 console.log('HD layers 3744 x 3600');
})();
