// Rebuild the 208-10 study's shoreline from the 3.26 registered bank layer
// plus the part of Xin canal inside this tile. Keep coordinates in EQC.
'use strict';
const sharp=require('sharp'),assert=require('node:assert/strict'),fs=require('fs');
const {createHash}=require('node:crypto');
const survey=require('../../docs/verification/map-d22/survey.json');
const cities=require('../../game/data/campaigns/208-10.json').cities;
require('../../game/map-bridge-banks.js');
const water=require('../../game/map-bridge-fit.js').banks('eqc');
const out='build/m410/',width=1248,height=1200;
const inside=(x,y)=>x>=1092&&x<1248&&y>=300&&y<450;
const names=new Map(cities.map(c=>[c.id,c.name]));
async function main(){
 const base=await sharp('game/assets/map-detail/eqc-3-1.webp')
   .extract({left:1249,top:1,width,height}).png().toBuffer();
 assert.deepEqual(survey.patches,[['historical_canal_xin',1161,294,62,26]]);
 const file='game/assets/map-canals/xin-eqc.webp';
 const rgb=await sharp(base).composite([{input:file,left:552,top:-48}]).removeAlpha().png().toBuffer();
 const paint=await sharp(rgb).removeAlpha().raw().toBuffer();
 const canal=await sharp(file).resize(496,208).ensureAlpha().raw().toBuffer();
 const mask=Buffer.alloc(width*height);
 for(let y=0;y<height;y++)for(let x=0;x<width;x++){
   const i=y*width+x,j=i*3;
   const blue=paint[j+2]-paint[j]>23&&paint[j+1]-paint[j]>16&&paint[j+2]>paint[j+1]-24;
   const cut=y<160&&x>=552&&x<1048&&canal[4*((y+48)*496+x-552)+3]>128&&blue;
   mask[i]=+(water(1092+(x+.5)/8,300+(y+.5)/8)||cut);
 }
 const hash=createHash('sha256').update(mask).digest('hex');
 assert.equal(hash,'c8a57270dfbd094fda41937c842e5e531181bd291c6a22874207d95e8835e810');
 fs.writeFileSync(out+'banks.raw',mask);
 const towns=survey.towns.filter(t=>inside(t.a,t.b)).map(t=>({...t,name:names.get(t.id)}));
 const ports=survey.ports.filter(t=>inside(...t.p)).map(t=>({...t,name:names.get(t.id.split('@')[0])}));
 assert.equal(towns.length,28);assert.equal(ports.length,15);
 assert([...ports,...towns].every(t=>t.name));
 const data={towns,ports,roads:survey.roads,bridges:survey.bridges};
 fs.writeFileSync(out+'public/network.json',JSON.stringify(data));
 const features=[...towns,...ports].map(t=>{
   const [x,y]=t.p||[t.a,t.b];
   return {type:'Feature',geometry:{type:'Point',coordinates:[72+x/26,50-y/30]},
    properties:{id:t.id,name:t.name,kind:t.kind||'town',eqc_x:x,eqc_y:y,
     display_x:t.x??x,display_y:t.y??y}};
 });
 fs.writeFileSync(out+'public/sites.geojson',JSON.stringify({type:'FeatureCollection',features}));
 console.log({banks:hash,ports:ports.length,cities:towns.length,pathsIncludingMargins:data.roads.length,spansIncludingMargins:data.bridges.length});
}
main().catch(e=>{console.error(e);process.exitCode=1});
