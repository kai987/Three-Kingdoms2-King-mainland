'use strict';
const fs=require('node:fs'),assert=require('node:assert/strict'),crypto=require('node:crypto'),sharp=require('sharp');
const z='build/m512/',base=process.env.MAP511_TILES||'game/assets/map-426/',target=z+'tiles/';
const rows=fs.readFileSync(z+'selection.tsv','utf8').trim().split('\n').slice(1).map(s=>s.split('\t'));
const raw={width:2498,height:2402,channels:3},report=[],chips=[];
const hash=f=>crypto.createHash('sha256').update(fs.readFileSync(f)).digest('hex');
const wait=ms=>new Promise(resolve=>setTimeout(resolve,ms));
let next=0;
sharp.concurrency(1);
async function processTile(){
 while(next<rows.length){
  const n=next++,[,key,mode]=rows[n],file=key+'.webp',src=base+file,dst=target+file;
  const bitmap=z+'raw/'+key+'.rgb';
  if(mode!=='unchanged'){
   for(let k=0;!fs.existsSync(bitmap)&&k<1800;k++)await wait(1000);
   const bytes=fs.readFileSync(bitmap);
   assert.equal(bytes.length,raw.width*raw.height*3);
   await sharp(bytes,{raw}).webp({quality:86,effort:3,smartSubsample:true}).toFile(dst);
  }else fs.copyFileSync(src,dst);
  const input=await sharp(dst).extract({left:1,top:1,width:2496,height:2400}).resize(468,450).png().toBuffer();
  chips[n]={input,left:(n%14)*468,top:Math.floor(n/14)*450};
  report[n]=[key,mode,hash(src),hash(dst)].join('\t');
  console.log(n,key,mode);
 }
}
(async()=>{
 fs.mkdirSync(target,{recursive:true});
 assert.equal(rows.length,196);
 // Process the native survey first, then the northern and western revision.
 const order=rows.slice().sort((a,b)=>a[2].localeCompare(b[2]));
 rows.splice(0,rows.length,...order);
 await Promise.all([processTile(),processTile()]);
 // Geometry in the sorted work queue must not affect overview positions.
 for(const [i,[n]] of rows.entries()){
  chips[i].left=(+n%14)*468;chips[i].top=Math.floor(+n/14)*450;
 }
 const overview='expanded.webp';
 await sharp({create:{width:6552,height:6300,channels:3,background:'#173837'}}).composite(chips).webp({quality:89,effort:4}).toFile(target+overview);
 report.push([overview,'overview',hash(base+overview),hash(target+overview)].join('\t'));
 fs.writeFileSync(z+'panels.tsv',['tile\tmode\tbefore\tafter',...report].join('\n')+'\n');
})().catch(e=>{console.error(e);process.exitCode=1});
