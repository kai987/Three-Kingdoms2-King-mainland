// Encode the full resurveyed panels at 16 px/unit, then reduce all 196 for the overview.
'use strict';
const fs=require('node:fs'),assert=require('node:assert/strict'),crypto=require('node:crypto'),sharp=require('sharp');
sharp.concurrency(1);
sharp.cache(false);
const work='build/route-art/',root='game/assets/map-426/',old=work+'original/';
const selected=fs.readFileSync(work+'tiles.txt','utf8').trim().split(' ').map(Number);
const name=n=>'eqc-'+(n%14-2)+'-'+(Math.floor(n/14)-2);
const hash=f=>crypto.createHash('sha256').update(fs.readFileSync(f)).digest('hex');
const report=['tile\tbefore\tafter'];
function publish(file){
 const target=root+file;
 if(!fs.existsSync(old+file))fs.copyFileSync(target,old+file);
 fs.renameSync(work+file,target);
 report.push([file,hash(old+file),hash(target)].join('\t'));
}
(async()=>{
 fs.mkdirSync(old,{recursive:true});
 const raw={width:2498,height:2402,channels:3};
 for(const n of selected){
  const key=name(n);
  const buf=fs.readFileSync('build/m512/raw/'+key+'.rgb');
  assert.equal(buf.length,raw.width*raw.height*3);
  await sharp(buf,{raw}).webp({quality:86,effort:3,smartSubsample:true}).toFile(work+key+'.webp');
 }
 const chips=[];
 for(let i=0;i<196;i++){
  const file=name(i)+'.webp';
  const input=await sharp((selected.includes(i)?work:root)+file)
   .extract({left:1,top:1,width:2496,height:2400}).resize(468,450).raw().toBuffer();
  chips.push({input,raw:{width:468,height:450,channels:3},left:(i%14)*468,top:Math.floor(i/14)*450});
 }
 await sharp({create:{width:6552,height:6300,channels:3,background:'#173837'}})
  .composite(chips).webp({quality:89,effort:4}).toFile(work+'expanded.webp');
 for(const n of selected)publish(name(n)+'.webp');
 publish('expanded.webp');
 fs.writeFileSync('docs/verification/map-544/panels.tsv',report.join('\n')+'\n');
 console.log('panels',selected.length,'overview 6552x6300');
})().catch(e=>{console.error(e);process.exitCode=1});
