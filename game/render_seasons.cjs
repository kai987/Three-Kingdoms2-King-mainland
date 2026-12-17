#!/usr/bin/env node
// Offline vegetation, mountain snow and land stencil. The game never loads a DEM.
'use strict';
const fs=require('node:fs'),path=require('node:path'),zlib=require('node:zlib');
const {createHash}=require('node:crypto');
const {chromium}=require('../tools/browser-tests/node_modules/playwright');
const read=name=>fs.readFileSync(path.join(__dirname,name));
const digest=bytes=>createHash('sha256').update(bytes).digest('hex');
const grid='map-source/regional-metres.zlib', water='map-source/hydrology-ground.png';
const extra='map-source/atlas-water.json';
require('./map-relief.js');

async function draw({heights,relief,hydro,additions}){
 const w=1352,h=1024,canvas=document.createElement('canvas');
 canvas.width=w;canvas.height=h;
 const ctx=canvas.getContext('2d',{willReadFrequently:true});
 const source=new Image();source.src=hydro;await source.decode();
 if(source.width!==w||source.height!==h||relief.step!==2)throw Error('Unexpected hydrology');
 ctx.drawImage(source,0,0);
 const levels=new Uint16Array(Uint8Array.from(atob(heights),c=>c.charCodeAt(0)).buffer);
 const stream=ctx.getImageData(0,0,w,h).data,ground=new Uint8Array(w*h);
 let n=0;
 for(const c of atob(relief.runs)){
  const run=c.charCodeAt(0);
  for(let i=0;i<=(run&63);i++,n++){
   if(run<64)continue;
   const p=Math.floor(n/relief.width)*2*w+2*(n%relief.width),k=p*4;
   if((stream[k]===0&&stream[k+1]===42&&stream[k+2]===248)||
      (stream[k]===33&&stream[k+1]===69&&stream[k+2]===255))continue;
   ground[p]=ground[p+1]=ground[p+w]=ground[p+w+1]=1;
  }
 }
 if(ground.length!==levels.length||n*4!==w*h)throw Error('Invalid elevation or land grid');
 for(const [start,length] of additions){
  const p=Math.floor(start/relief.width)*2*w+2*(start%relief.width);
  ground.fill(0,p,p+length*2);ground.fill(0,p+w,p+w+length*2);
 }
 const clamp=x=>Math.max(0,Math.min(1,x));
 const mix=(a,b,t)=>a+(b-a)*t;
 const units=(x,y)=>{
  let s=Math.imul(x,141529)+Math.imul(y,1201351);
  s=Math.imul(s^(s>>>13),1664525);return ((s^(s>>>15))>>>0)/4294967296;
 };
 function field(x,y,scale){
  x/=scale;y/=scale;
  const i=Math.floor(x),j=Math.floor(y);
  return mix(mix(units(i,j),units(i+1,j),x-i),mix(units(i,j+1),units(i+1,j+1),x-i),y-j);
 }
 const sheets={},images=['spring','summer','autumn','winter','land'].map(()=>ctx.createImageData(w,h));
 const [spring,summer,autumn,winter,land]=images.map(i=>i.data);
 for(let y=0,p=0;y<h;y++){
  for(let x=0;x<w;x++,p++){
   if(!ground[p])continue;
   const z=levels[p],idx=4*p;
   land[idx]=land[idx+1]=land[idx+2]=land[idx+3]=255;
   // Broad moisture and latitude bands break into groves on sheltered slopes.
   const broad=field(x,y,49),patch=field(x,y,11),grain=units(x,y),leaf=field(x,y,2.3);
   const rough=field(x,y,4)*.54+leaf*.28+grain*.18;
   const north=clamp((425-y+80*(broad-.5))/300);
   const arid=clamp((580-x+.55*(200-y))/250)*clamp((304-y+80*(broad-.5))/148);
   const evergreen=clamp((y-490+60*(patch-.5)-z*.061)/270);
   const canopy=clamp((broad*.36+patch*.34+rough*.3-.36)*3.9+Math.min(.28,z/1400));
   const growth=clamp((3730-z)/960)*(1-arid*.94);
   const nw=levels[Math.max(0,y-3)*w+Math.max(x-3,0)];
   const se=levels[Math.min(h-1,y+3)*w+Math.min(x+3,w-1)];
   const face=Math.max(-1,Math.min(1,(se-nw)/440));
   const light=face*58+41*(rough-.52)+14*(grain-.5);
   const ridge=(nw+se)/2-z;
   // This is persistent high-altitude snow only. Live city snow is a separate layer.
   const snow=clamp((z+750*north+310*(patch-.5)+370*(rough-.5)-ridge*.36-1220)/790);
   const blossom=clamp((patch+leaf*.42+grain*.15-1.23)*6)*(1-evergreen);
   const red=clamp((patch*.44+rough*.56-.52)*4.5)*canopy,leaves=1-evergreen*.77;
   const frost=clamp((north*.8+.39+z/2800-evergreen*.83));
   const set=(a,r,g,b,alpha)=>{
    a[idx]=r+light;a[idx+1]=g+light;a[idx+2]=b+light;a[idx+3]=255*clamp(alpha);
   };
   set(spring,167-96*canopy+142*blossom,202-48*canopy+47*blossom,59+31*canopy+105*blossom,
    growth*(.34+.22*canopy+.32*blossom));
   set(summer,69-53*canopy,151-44*canopy,44+36*canopy+evergreen*11,
    growth*(.36+.23*canopy));
   set(autumn,mix(64,222-19*red,leaves),mix(122,162-97*red,leaves),mix(74,36-13*red,leaves),
    growth*(.25+.19*canopy+.15*red));
   const cover=clamp(snow*(1-arid*.64));
   set(winter,mix(81+73*frost,224,cover),mix(128+26*frost,237,cover),mix(105+61*frost,249,cover),
    .12+.31*frost+.38*cover);
  }
 }
 for(const [i,name] of ['spring','summer','autumn','winter','land'].entries()){
  ctx.putImageData(images[i],0,0);
  const mask=name==='land',file='assets/map-'+name+(mask?'.png':'.webp');
  sheets[file]=canvas.toDataURL(mask?'image/png':'image/webp',.86).split(',')[1];
 }
 return sheets;
}

async function main(){
 const browser=await chromium.launch({channel:'chromium'});
 const receipt={schema:'map-seasons-v1',chromium:browser.version(),inputs:{},outputs:{}};
 for(const file of ['render_seasons.cjs','map-relief.js',water,grid,extra])receipt.inputs[file]=digest(read(file));
 const check=process.argv.includes('--check');
 const save=(file,data)=>{
  if(!check)fs.writeFileSync(path.join(__dirname,file),data);
  else if(!read(file).equals(data))throw Error('Outdated '+file);
 };
 try{
  const page=await browser.newPage();
  const result=await page.evaluate(draw,{additions:JSON.parse(read(extra)).spans,relief:global.GameMapRelief,heights:zlib.inflateSync(read(grid)).toString('base64'),
   hydro:'data:image/png;base64,'+read(water).toString('base64')});
  let total=0;
  for(const [file,encoded] of Object.entries(result)){
   const bytes=Buffer.from(encoded,'base64');total+=bytes.length;
   if(bytes.length>=2*1024*1024||total>=6*1024*1024)throw Error('Seasonal layers exceed budget');
   receipt.outputs[file]=digest(bytes);
   save(file,bytes);
  }
  const body=Buffer.from(JSON.stringify(receipt,null,2)+'\n');
  save('map-source/seasons.json',body);
  console.log(JSON.stringify({bytes:total,sha256:digest(body),...receipt}));
 }finally{await browser.close();}
}
main().catch(e=>{console.error(e);process.exitCode=1;});
