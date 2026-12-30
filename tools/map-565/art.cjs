'use strict';
const sharp=require('sharp');
sharp.concurrency(1);
async function exportSheet(source,keys,width,height,path){
 for(const [i,key] of keys.entries()){
  const part=sharp('docs/verification/map-565/'+source+'.png')
   .extract({top:source==='events'?i*height+[0,10,22][i]:0,left:source==='events'?0:i*width,width,height:source==='events'?341:height});
  if(source==='events')part.resize(2172,724,{fit:'fill'});
  await part.webp({quality:94}).toFile('game/assets/'+path+key+'.webp');
 }
}
(async()=>{
 const base='docs/verification/map-565/';
 const names=['town-xiongnu-outpost','town-xiongnu-normal','town-xiongnu-large','town-xiongnu-giant',
              'port-xiongnu-river','port-xiongnu-sea'];
 for(const [i,key] of names.entries()){
  const top=Math.floor(i/3)*512,left=i%3*512;
  // Trim transparent margins symmetrically so the map anchor remains centered.
  const side=[436,452,500,506,476,500][i];
  const sprite=sharp(base+'camps.png').extract({left:left+(512-side)/2,top:top+(512-side)/2,width:side,height:side});
  await sprite.webp({quality:94,alphaQuality:100}).toFile('game/assets/regional/'+key+'.webp');
  if(i<5)await sharp(base+'clerks.png').extract({left:left+2,top:top+2,width:508,height:508})
   .resize(224).webp({quality:94}).toFile('game/assets/frontier/local-xiongnu-'+(i+1)+'.webp');
 }
 await exportSheet('portraits',['chief','guard'],768,768,'officers/world-xiongnu-');
 await exportSheet('events',['southrevolt','southescort','southcourt'],1024,512,'event-scenes/historical-arc-');
})().catch(e=>{console.error(e);process.exitCode=1;});
