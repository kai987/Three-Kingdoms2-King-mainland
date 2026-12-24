// The grids are the unmodified generated originals. Keep their row-major order.
const sharp=require('sharp'),fs=require('node:fs');
const base='docs/verification/map-514/';
const west='purusa nagara kabul kapisa balkh emshi termez dalverzin';
const north='khovd orkhon tuul kerulen selenga zhangbei';
const garrisons=ids=>ids.split(' ').flatMap(id=>['chief','guard'].map(role=>'world-'+id+'-'+role));
const clerks=['selenga','zhangbei','balkh'].flatMap(city=>[1,2,3,4,5].map(n=>'local-'+city+'-'+n));
(async()=>{
 for(const [sheet,ids] of Object.entries({west:garrisons(west),north:garrisons(north),clerks})){
  const input=fs.readFileSync(base+sheet+'.png'),{width,height}=await sharp(input).metadata();
  for(const [i,name] of ids.entries()){
   const left=Math.round((i%4)*width/4)+6,top=Math.round(Math.floor(i/4)*height/4)+6;
   await sharp(input).extract({left,top,width:Math.floor(width/4)-12,height:Math.floor(height/4)-12})
    .resize(224,224).webp({quality:93}).toFile('game/assets/frontier/'+name+'.webp');
  }
 }
})();
