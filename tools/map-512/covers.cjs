// Pair the full-frame redraw and the second, independently painted detail
// pass in output pixel coordinates. Preserve the 1672 x 941 detail at 1:1.
'use strict';
const fs=require('node:fs'),sharp=require('sharp'),assert=require('node:assert/strict'),crypto=require('node:crypto');
const {join}=require('node:path');
const src='docs/verification/map-512/art',out='build/m503/public/map512';
const hash=f=>crypto.createHash('sha256').update(fs.readFileSync(f)).digest('hex');
const manifest=require('./paintings.json');
const smooth=t=>t<=0?0:t>=1?1:t*t*(3-2*t);
async function prepare(){
 fs.mkdirSync(out,{recursive:true});
 const rows=['id\tsource\twidth\theight\tsha256'];
 for(const r of manifest){
  const {id,left,top,reference}=r;
  const old=reference.replace(/(history|refined)\//,id==='red-fleet'?'4k/':'history/4k/');
  const base=join(src,id+'.png'), detail=join(src,id+'-detail.png');
  async function record(role,file,w,h){
   const {width,height}=await sharp(file).metadata();
   assert.deepEqual([width,height],[w,h]);
   rows.push([id,role,width,height,hash(file)].join('\t'));
  }
  await record('original',old,3840,2160);
  await record('full',base,1672,941);
  await record('detail',detail,1672,941);
  // Write the exact crop used for the independent redraw to the work area.
  await sharp(base).extract({left,top,width:728,height:410}).png().toFile('build/m512/'+id+'-reference.png');
  const x=Math.round(left*3840/1672),y=Math.round(top*2160/941);
  const patch=await sharp(detail).ensureAlpha().raw().toBuffer();
  const raw={width:1672,height:941,channels:4};
  // The outer margin is only registration bleed. The middle of the second
  // painting is used verbatim. No sharpening or texture simulation.
  for(let j=0;j<941;j++)for(let i=0;i<1672;i++){
   const w=smooth((Math.min(i,1671-i)-36)/235)*smooth((Math.min(j,940-j)-24)/157);
   patch[(1672*j+i)*4+3]=Math.round(255*w);
  }
  const newFile=join(out,id+'-study.webp');
  await sharp(base).resize(3840,2160,{fit:'fill'}).composite([{input:patch,raw,left:x,top:y}])
    .webp({quality:96,smartSubsample:true,effort:4}).toFile(newFile);
  await record('mixed-UHD',newFile,3840,2160);
  fs.copyFileSync(old,join(out,id+'-old.webp'));
  await sharp(old).extract({left:x,top:y,width:1672,height:941}).png().toFile(join(out,id+'-old-detail.png'));
  fs.copyFileSync(detail,join(out,id+'-detail.png'));
  await sharp(base).extract({left,top,width:728,height:410}).resize(1672,941,{fit:'fill'}).png().toFile(join(out,id+'-control.png'));
  console.log(id,x,y,hash(newFile));
 }
 fs.writeFileSync('build/m512/art.tsv',rows.join('\n')+'\n');
 fs.copyFileSync('tools/map-512/index.html',join(out,'index.html'));
}
prepare().catch(e=>{console.error(e);process.exitCode=1});
