// Source tools/map-502/env.sh before running. Encode one full cover at a time.
'use strict';
const sharp=require('sharp'),fs=require('node:fs'),assert=require('node:assert/strict');
const path=require('node:path'), crypto=require('node:crypto');
sharp.concurrency(1);sharp.cache(false);
const base='build/route-art/',art='game/assets/loading/history/',court='game/assets/court/rulers/';
const hash=f=>crypto.createHash('sha256').update(fs.readFileSync(f)).digest('hex');
const keys=fs.readFileSync('docs/verification/map-510/art.tsv','utf8').split('\n').filter(line=>line.includes('game/assets/event-scenes/')).map(line=>line.split('\t')[0]);
keys.push('baima');
assert.equal(new Set(keys).size,54);
async function encode(file,target,w,h){
 const data=await sharp(file).resize(w,h,{fit:'cover'}).webp({quality:94,effort:3,smartSubsample:true}).toBuffer();
 if(fs.existsSync(target)&&!fs.existsSync(base+path.basename(path.dirname(target))+'-'+path.basename(target)))fs.copyFileSync(target,base+path.basename(path.dirname(target))+'-'+path.basename(target));
 fs.writeFileSync(target+'.tmp',data);fs.renameSync(target+'.tmp',target);
}
(async()=>{
 const log=[];
 for(const id of ['rui',...keys]){
  const file=base+id+'-new.png',isRuler=id==='rui';
  if(!fs.existsSync(file)){if(process.argv.includes('--partial'))continue;throw Error('Missing '+id);}
  const {width,height}=await sharp(file).metadata();
  assert(isRuler?width===height&&width>=1024:width>=1500&&Math.abs(width/height-16/9)<.03,id+' '+width+'x'+height);
  const output=isRuler?court+'san14-candidate-0501.webp':art+id+'.webp';
  const hd=isRuler?null:art+'4k/'+id+'.webp',sum=hash(file);
  const stamp=base+id+'.sha';
  if(!fs.existsSync(stamp)||fs.readFileSync(stamp,'utf8')!==sum){
   if(isRuler)await encode(file,output,1254,1254);
   else {await encode(file,output,1672,941);await encode(file,hd,3840,2160);}
   fs.writeFileSync(stamp,sum);console.log('installed',id,width,height);
  }
  log.push([id, width,height,sum,hash(output),hd?hash(hd):'-'].join('\t'));
 }
 fs.writeFileSync(base+'art.tsv',['id\twidth\theight\tinput\tgame\tUHD',...log].join('\n')+'\n');
 console.log(log.length,'paintings checked');
})().catch(e=>{console.error(e);process.exitCode=1;});
