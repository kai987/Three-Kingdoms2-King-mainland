'use strict';
// Encode one full-frame painting in both display sizes. No crops from other scenes.
const sharp=require('sharp'),fs=require('node:fs'),crypto=require('node:crypto'),path=require('node:path');
const data=require('./paintings.json');
const root='game/assets/loading/history',work='build/m508',report='docs/verification/map-508';
const hash=p=>crypto.createHash('sha256').update(fs.readFileSync(p)).digest('hex');
const files=Object.entries(data.scenes),rec=[];
const pending=files.filter(([,s])=>s.source);
if(!process.argv.includes('--partial')&&pending.length!==62)throw Error('Incomplete set');
sharp.concurrency(3);
async function run(){
 for(const [id,s] of pending){
  const key='record-'+id.padStart(3,'0');
  const file=path.join('generated_images',s.source);
  const src=hash(file);
  const original=sharp(file);
  const {width,height}=await original.metadata();
  if(Math.abs(width/height-16/9)>.1)throw Error('Check aspect '+key+' '+width+'x'+height);
  const variants=[[1672,941,88,''],[3840,2160,90,'4k/']];
  const row=[id,key,width,height,src];
  for(const [w,h,q,folder] of variants){
   const dst=root+'/'+folder+key+'.webp';
   const stamp=work+'/'+key+'-'+w+'.sha256';
   if(!fs.existsSync(stamp)||!fs.existsSync(dst)||fs.readFileSync(stamp,'utf8')!==[src,hash(dst)].join(' ')){
    await original.clone().resize(w,h,{fit:'cover',kernel:'lanczos3'}).webp({quality:q,effort:4,smartSubsample:true}).toFile(dst);
    fs.writeFileSync(stamp,[src,hash(dst)].join(' '));
   }
   row.push(hash(dst));
  }
  rec.push(row.join('\t'));console.log(key,width,height);
 }
 fs.writeFileSync(report+'/encode.tsv',['record\tkey\twidth\theight\tPNG\tpreview\tUHD',...rec].join('\n')+'\n');
}
run().catch(e=>{console.error(e);process.exitCode=1});
