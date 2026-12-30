'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs');
const sha=data=>require('node:crypto').createHash('sha256').update(data).digest('hex');
const canals=require('../game/map-canals.js');
globalThis.GameMapLandscape=require('../game/map-landscape.js');
require('../game/map-gis-data.js');
require('../game/map-canal-beds.js');
const entries=Object.entries(GameCanalData);
const gis={channel:k=>GameGISData.works[k]?.[2].map(p=>'M'+GameGISData.paths[p][1].map(x=>x.join(' ')).join('L')).join('')};
globalThis.GameMapRegistration={gis,path:d=>d};
const seasons=['spring','summer','autumn','winter'];
const routes=entries.map(([id,w])=>{
 const [from,to]=w.route.split(':');
 return {mode:'river',from,to,canal:w.course.length?id.slice(17):null,draw:[{mode:'river',points:'M0 0L1 1'}]};
});
const render=([year,month],table=routes)=>canals.layer(table,{year,month,day:1},v=>v);
const images=html=>[...html.matchAll(/<image data-canal="([^"]+)"[^>]+>/g)].map(m=>m[1]);
const before=([y,m])=>m===1?[y-1,12]:[y,m-1];
assert.equal(Object.keys(GameCanalBeds).length,10);
for(const [id,w] of entries){
 const mark='data-work-channel="'+id+'"';
 assert(!render(before(w.start)).includes(mark));
 for(const date of [w.start,before(w.opens)]){
  const html=render(date);
  assert(html.includes(mark+' class="excavation"'));
  assert(!images(html).includes(id));
 }
 const open=render(w.opens);
 if(!w.course.length){
  assert(!Object.hasOwn(GameCanalBeds,id));
  assert(open.includes(mark+' class="canal-dredged"'));
  continue;
 }
 assert.deepEqual(images(open).filter(k=>k===id),[id]);
 assert(open.includes('d="'+gis.channel(id)+'" '+mark+' class="canal-bed"'));
 const {rect:[x,y,width,height],hashes}=GameCanalBeds[id];
 for(const [i,key] of seasons.entries()){
  const file='assets/map-waterworks/'+id.slice(17)+'-'+key+'.webp';
  assert.equal(sha(fs.readFileSync(__dirname+'/../game/'+file)),hashes[i]);
  for(const month of [3*i+3,3*i+4,3*i+5]){
   const html=render([265,(month-1)%12+1]);
   assert(html.includes('data-canal="'+id+'" href="/'+file+'?v='+hashes[i]+'" x="'+x+'" y="'+y+'" width="'+width+'" height="'+height+'"'));
   assert.equal(images(html).length,10);
   assert(!html.includes('<path class="canal-bank"'));
  }
 }
 assert(!images(render(before(w.opens))).includes(id));
}
assert.equal(render([265,1],[]),'');
console.log('14 works, 10 GIS cuttings, 40 dated textures, 12 months, construction, completion and rewind verified');
