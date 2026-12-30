'use strict';
const sharp=require('sharp');
const {execFileSync}=require('node:child_process');
const base=require('../../docs/verification/art37/base.json');
const revision='3adc6678d4a2e117f28bdc349791584d1734e710';
const chosen=[1170,1173,1177,1178,1200];
const original=file=>execFileSync('git',['show',revision+':'+file],{maxBuffer:9<<20});
const read=id=>original('game/'+base[id].path);
const width=1024,height=368;
async function sheet(){
 const layers=[];
 for(const [k,id] of chosen.entries()){
  const source=read(id),w=(await sharp(source).metadata()).width;
  const target=Math.round(w*.82);
  const input=await sharp(source).extract({top:0,left:Math.floor((w-target)/2),width:target,height:Math.round(target*height/width)})
    .resize(width,height,{fit:'fill'}).png().toBuffer();
  layers.push({input,left:0,top:height*k});
 }
 return sharp({create:{width,height:5*height,channels:3,background:'#333'}}).composite(layers).png().toBuffer();
}
if(require.main===module)sheet().then(data=>require('fs').writeFileSync('build/art44/input/heads.png',data));
module.exports={revision,chosen,base,read,original,width,height,sheet};
