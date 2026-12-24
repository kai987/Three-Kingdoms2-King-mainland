'use strict';
const fs=require('node:fs'),assert=require('node:assert/strict'),sharp=require('sharp');
const {register,smooth}=require('./register.cjs');
const z='build/m513/',d='docs/verification/map-513/',out=z+'out/';
const rows=JSON.parse(fs.readFileSync(d+'baseline.json'));
const groups=JSON.parse(fs.readFileSync(d+'slots.json'));
const studies=require('../map-512/paintings.json');
const encode=image=>image.webp({quality:94,smartSubsample:true,effort:4});
const sleep=ms=>new Promise(yes=>setTimeout(yes,ms));
sharp.concurrency(2);sharp.cache(false);
async function frame(row,patch,box,stats){
 const {id,size,n}=row;
 const target=out+'4k/'+id+'.webp',small=out+'small/'+id+'.webp';
 const old=z+'old/'+id+'.webp';
 if(id==='baima'){
  const detail=await sharp(d+'baima-detail.png').ensureAlpha().raw().toBuffer();
  const raw={width:1672,height:941,channels:4};
  assert.equal(detail.length,1672*941*4);
  // The top of the inset already coincides with the edge of the full painting.
  for(let y=0;y<941;y++)for(let x=0;x<1672;x++){
   const weight=smooth((Math.min(x,1671-x)-36)/235)*smooth((940-y-24)/157);
   detail[(y*1672+x)*4+3]=Math.round(255*weight);
  }
  box={left:Math.round(783*3840/1672),top:0,width:1672,height:941};
  await encode(sharp(d+'baima.png').resize(3840,2160,{fit:'fill'}).composite([{input:detail,raw,left:box.left,top:0}])).toFile(target);
 }else if(!patch){
  const {left,top}=studies.find(r=>r.id===id);
  box={left:Math.round(left*3840/1672),top:Math.round(top*2160/941),width:1672,height:941};
  fs.copyFileSync('docs/verification/map-512/art/'+id+'-study.webp',target);
 }else{
  const {left,top,width,height}=box;
  await encode(sharp(old).composite([{input:patch,raw:{width,height,channels:3},left,top}])).toFile(target);
 }
 await encode(sharp(target).resize(size[0],size[1],{fit:'fill'})).toFile(small);
 const details=[];
 for(const [i,input] of [old,target].entries()){
  details.push({input:await sharp(input).extract(box).resize(280,280,{fit:'contain'}).png().toBuffer(),left:i*281,top:0});
 }
 await sharp({create:{width:561,height:280,channels:3,background:'#111'}}).composite(details).jpeg({quality:94}).toFile(out+'samples/'+n+'.jpg');
 fs.writeFileSync(out+'data/'+n+'.json',JSON.stringify({n,id,...box,...stats}));
 console.log(n,id,JSON.stringify(stats));
}
async function main(){
 for(const dir of ['4k','small','samples','data'])fs.mkdirSync(out+dir,{recursive:true});
 if(!process.env.FROM)for(const row of rows.filter(r=>r.id==='baima'||studies.some(s=>s.id===r.id))){
  await frame(row,null,null,{source:row.id==='baima'?'5.13':'5.12'});
 }
 for(const {id,side,slots} of groups){
  if(+id<(+process.env.FROM||1)||+id>(+process.env.TO||26))continue;
  const file=d+'plates/'+id+'.png';
  if(process.argv.includes('--wait')){
   const stop=Date.now()+1800000;
   while(!fs.existsSync(file)&&Date.now()<stop)await sleep(2500);
   await sleep(400);
  }
  const {width,height}=await sharp(file).metadata();
  assert.equal(width,height);assert.ok(width>=1024);
  for(const [index,{id:scene,left,top,size,n}] of slots.entries()){
   const x=index%side,y=Math.floor(index/side),pos=i=>Math.round(width*i/side);
   const box={left,top,width:size,height:size};
   const original=await sharp(z+'old/'+scene+'.webp').extract(box).removeAlpha().raw().toBuffer();
   const paint=await sharp(file).extract({left:pos(x),top:pos(y),width:pos(x+1)-pos(x),height:pos(y+1)-pos(y)})
    .resize(size,size,{fit:'fill'}).removeAlpha().raw().toBuffer();
   const {output,delta,error}=await register(original,paint,size);
   assert.equal(rows[n-1].id,scene); assert.ok(delta>0);
   await frame(rows[n-1],output,box,{source:id,cell:index,native:width,delta,error});
  }
 }
}
main().catch(e=>{console.error(e);process.exitCode=1});
