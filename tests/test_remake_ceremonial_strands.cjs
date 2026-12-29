'use strict';
// These are production files. The art45–47 checks establish their lineage,
// while this test measures the coordinates used for the final WebPs.
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path');
const {createHash}=require('node:crypto');
const current=require('../docs/verification/art53/edition.json');
const trial=require('../docs/verification/art52/edition.json');
const geometry=require('../docs/verification/art53/rows.json');
const {data}=require('../tools/art53/fittings.cjs');
const {rows}=require('../tools/art53/paths.cjs');
const read=name=>fs.readFileSync(path.join(__dirname,'..',name));
const sha=bytes=>createHash('sha256').update(bytes).digest('hex');
const distance=([x,y],[u,v])=>Math.hypot(x-u,y-v);
const turn=([x,y],[u,v],[p,q])=>(u-x)*(q-y)-(v-y)*(p-x);
const pixels=read('docs/verification/art53/pixels.csv').toString().trim().split('\n').slice(1);
assert.equal(current.panels.length,7);
assert.equal(current.style,sha(read('game/assets/loading/history/record-183.webp')));
assert.equal(current.items.length,31);
assert.equal(current.items.filter(o=>o.cover).length,12);
assert.equal(Object.keys(current.assets).length,54);
assert.deepEqual(Object.keys(current.assets).sort(),Object.keys(trial.assets).sort());
for(const [file,entry] of Object.entries(current.assets)){
 const bytes=read(file),source=trial.assets[file];
 assert.deepEqual([entry.base,entry.review,entry.file],[source.base,source.sha,source.file],file);
 assert.equal(sha(bytes),entry.sha,file);
 assert(![entry.review,entry.base].includes(entry.sha),file);
 const expected=entry.file.startsWith('thumb/')?[176,176]:entry.file.startsWith('large/')?[3840,2160]:
   entry.file.includes('royal-')?[1080,1080]:[1672,941];
 assert.deepEqual([26,28].map(i=>bytes.readUInt16LE(i)&16383),expected,file);
}
let total=0,recoil=0;
for(const [i,{id,source,region,cover,rearVisible}] of current.items.entries()){
 assert.equal(id,trial.items[i].id);
 assert.equal(source,trial.items[i].source);
 const g=geometry[id];
 assert.deepEqual([g.x,g.y],region.slice(0,2));
 assert.deepEqual([g.front,g.rear],rows(i),id);
 assert.equal(g.visible.length,12);
 assert(g.visible.every(mask=>/^[01]{12}$/.test(mask)));
 assert.equal(g.visible.join('').replaceAll('0','').length,rearVisible);
 assert(rearVisible>0 && rearVisible<144);
 const lengths=[];
 for(const [side,group] of [g.front,g.rear].entries()){
   const [l,t,r,b,bow=0]=data[i][side];
   assert.equal(group.length,12,id);
   const [name,kind,full,exposed,hit,min]=pixels.shift().split(',');
   assert.deepEqual([name,kind,+full,+exposed,+hit],[id,side?'rear':'front',144,side?rearVisible:144,+exposed]);
   assert(+min>=8,id);
   for(const [j,line] of group.entries()){
     const u=j/11;
     assert.equal(line.length,13,id);
     assert(distance(line[0],[l+(r-l)*u,t+(b-t)*u+4*bow*u*(1-u)])<.001,id);
     let length=0;
     for(let k=1;k<=12;k++){
       const a=line[k-1],z=line[k],d=distance(a,z);
       assert(d>2 && (id==='ganlu'||z[1]>a[1]),id);
       assert(z[0]+g.x>0 && z[0]+g.x<(cover?1672:1080) && z[1]+g.y>0 && z[1]+g.y<(cover?941:1080));
       length+=d;
       total++;
       if(j){
         const neighbour=group[j-1];
         assert(distance(z,neighbour[k])>2,id);
         for(let q=1;q<=12;q++){
           const p=neighbour[q-1],n=neighbour[q];
           assert(turn(a,z,p)*turn(a,z,n)>=0 || turn(p,n,a)*turn(p,n,z)>=0,id+' crossing');
         }
       }
     }
     if(id==='ganlu'){
       assert(side?line[12][0]>line[0][0]:line[12][0]<line[0][0]);
       if(side && line[12][1]<line[11][1])recoil++;
     }
     if(!j)lengths.push(length);
     assert(Math.abs(lengths[side]-length)<.002,id);
   }
 }
 assert(Math.abs(lengths[0]-data[i][2])<.002 && Math.abs(lengths[0]*.75-lengths[1])<.002,id);
}
assert.equal(total,8928);
assert.equal(pixels.length,0);
assert(recoil>=3);
console.log('31 ceremonial paintings, 54 installed files, 744 strands, 8928 pearls before occlusion and 4:3 lengths checked');
