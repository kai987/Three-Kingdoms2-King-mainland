'use strict';
// Prepare the two existing loading-screen formats from individual paintings.
const sharp=require('sharp'),fs=require('node:fs'),crypto=require('node:crypto'),assert=require('node:assert/strict');
const root='game/assets/loading/history/',work='build/m510/',report='docs/verification/map-510/';
const hash=p=>crypto.createHash('sha256').update(fs.readFileSync(p)).digest('hex');
const read=p=>fs.readFileSync(p,'utf8').trim();
const rows=[['012','','','','','','!'],...read('tools/map-510/episodes.txt').split('\n').map(r=>r.split('|'))];
const prompts={},records=[],missing=[];
let next=0;
sharp.concurrency(2);
async function worker(){
 while(next<rows.length){
  const [id,,,,,,spec]=rows[next++],key='record-'+id;
  const name=spec.startsWith('@')?spec.slice(1):key;
  let src;
  if(/^[!@]/.test(spec)){
   const ref=work+name+'.source';
   if(!fs.existsSync(ref)){missing.push(key);continue}
   src='generated_images/'+read(ref);
   prompts[key]={prompt:read(work+name+'.txt'),source:read(ref),sha256:hash(src)};
  }else{
   src='game/assets/event-scenes/'+(spec.startsWith('chronicle-')||spec==='guandu'?'':'historical-')+spec+'.webp';
  }
  const digest=hash(src),{width,height}=await sharp(src).metadata();
  const row=[key,src,width,height,digest];
  for(const [w,h,q,folder] of [[1672,941,88,''],[3840,2160,90,'4k/']]){
   const dst=root+folder+key+'.webp',stamp=work+key+'-'+w+'.sha256';
   if(!fs.existsSync(stamp)||!fs.existsSync(dst)||read(stamp)!==[digest,hash(dst)].join(' ')){
    await sharp(src).resize(w,h,{fit:'cover',position:'centre',kernel:'lanczos3'}).webp({quality:q,effort:4,smartSubsample:true}).toFile(dst);
    fs.writeFileSync(stamp,[digest,hash(dst)].join(' '));
   }
   row.push(hash(dst));
  }
  records.push(row.join('\t'));
 }
}
(async()=>{
 await Promise.all([worker(),worker(),worker()]);
 console.log(records.length,'prepared, waiting for',missing);
 if(missing.length){assert(process.argv.includes('--partial'));return}
 const order=Object.keys(prompts).sort().map(k=>[k,prompts[k]]);
 fs.writeFileSync('tools/map-510/prompts.json',JSON.stringify(Object.fromEntries(order),null,2)+'\n');
 fs.writeFileSync(report+'art.tsv',['key\tinput\twidth\theight\tsha256\tpreview\tUHD',...records.sort()].join('\n')+'\n');
})().catch(e=>{console.error(e);process.exitCode=1});
