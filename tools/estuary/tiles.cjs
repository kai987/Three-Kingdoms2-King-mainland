// Same 16 px/unit painter and 3 px/unit overview sampling as Map 5.54.
'use strict';
const fs=require('node:fs'),sharp=require('sharp'),assert=require('node:assert/strict');
const work=process.argv[2]||'build/estuary';
sharp.concurrency(1);
sharp.cache(false);
const raw={width:2498,height:2402,channels:3},tiles=JSON.parse(fs.readFileSync(work+'/panels.json')).map(n=>'eqc-'+(n%14-2)+'-'+(Math.floor(n/14)-2));
(async()=>{
 for(const season of ['spring','summer','autumn','winter']){
  const dir='game/assets/map-426/'+(season==='autumn'?'':season+'/');
  const changed=new Map();
  for(const tile of tiles){
  const input=fs.readFileSync(work+'/'+season+'/'+tile+'.rgb');
  assert.equal(input.length,raw.width*raw.height*3);
  const encoded=await sharp(input,{raw}).webp({quality:86,effort:3,smartSubsample:true}).toBuffer();
  changed.set(tile,encoded);
  }
  const chips=[];
  for(let y=0;y<14;y++)for(let x=0;x<14;x++){
   const k='eqc-'+(x-2)+'-'+(y-2);
   const pixels=await sharp(changed.get(k)??dir+k+'.webp').extract({left:1,top:1,width:2496,height:2400})
    .resize(468,450).raw().toBuffer();
   chips.push({input:pixels,raw:{width:468,height:450,channels:3},left:x*468,top:y*450});
  }
  for(const n of [0,2]){
   const group=chips.filter(t=>t.left>=468*n&&t.top>=450*n)
    .map(t=>({...t,left:t.left-468*n,top:t.top-450*n}));
   const create={width:468*(14-n),height:450*(14-n),channels:3,background:'#173837'};
   await sharp({create}).composite(group).webp({quality:89,effort:4}).toFile(dir+(n?'world':'expanded')+'.webp');
  }
  for(const [tile,encoded] of changed)fs.writeFileSync(dir+tile+'.webp',encoded);
  console.log(season,'tile and both overviews');
 }
})().catch(e=>{console.error(e);process.exitCode=1});
