#!/usr/bin/env node
// Build dated, transparent increments of the same painting as the base map.
'use strict';
const fs=require('node:fs'), path=require('node:path'), assert=require('node:assert/strict');
const sha=data=>require('node:crypto').createHash('sha256').update(data).digest('hex');
const {chromium}=require('../tools/browser-tests/node_modules/playwright');
const {prepare}=require('./render_extent.cjs');
const {paint}=require('./render_regional_map.cjs');
require('./map-canal-data.js');
require('./map-registration.js');
require('./project-map.js');
require('./map-extent.js');

const scale=8;
const inputs=['map-canal-data.js','project-map.js','render_canals.cjs','render_extent.cjs',
 'render_regional_map.cjs','map-extent.js','map-geography.js','map-geo-bridges.js','world-chart.js',
 'land-chart.js','map-source/regional-land.png','map-source/valleys.png','map-source/woodlands.png',
 'map-source/ridges.png','map-source/riparian.png'];
const read=file=>fs.readFileSync(path.join(__dirname,file));
const dist=(a,b)=>Math.hypot(a[0]-b[0],a[1]-b[1]);
const mix=(a,b,t)=>a.map((v,i)=>v+(b[i]-v)*t);
const round=p=>p.map(v=>+v.toFixed(3));

// Round the corners of the engineered alignment, keeping the original
// landing at each end and leaving long embankments straighter than rivers.
function alignment(course){
 const p=course.map(ll=>GameMapRegistration.project(...ll));
 const line=[p[0]];
 for(let i=1;i<p.length-1;i++){
  const a=p[i-1],b=p[i],c=p[i+1];
  const entry=mix(b,a,Math.min(.45,4.6/dist(a,b)));
  const exit=mix(b,c,Math.min(.45,4.6/dist(c,b)));
  const steps=Math.ceil((dist(b,entry)+dist(b,exit))/.52);
  for(let j=0;j<=steps;j++){
   const t=j/steps;
   line.push(mix(mix(entry,b,t),mix(b,exit,t),t));
  }
 }
 line.push(p.at(-1));
 return line.map(round);
}

function records(){
 const widths={xin:2.22,li:1.66,jia:1.83,taolu:1.95,baima:1.92,lukou:1.65,
  bian:2.16,huaiyang:1.82,baichi:1.78,pogang:1.91};
 const rows=[];
 for(const [id,w] of Object.entries(GameCanalData)){
  if(!w.course.length)continue;
  const key=id.slice('historical_canal_'.length),width=widths[key];
  assert.ok(width>0,'Set drawing width for '+key);
  const line=alignment(w.course);
  // Xin's surveyed transport leg begins on the plain, east of the stream.
  // Extend only the finished painting back into the wetted channel. Keep
  // the historical line for work progress, route matching and navigation.
  const mouth=key==='xin'?[[1169.1,303.25],[1171.4,303.02],[1172.9,302.98],[1174.1,303.3]]:[];
  const windowLine=mouth.map(([x,y])=>GameMapRegistration.project(72+x/26,50-y/30)).concat(line);
  rows.push({key,route:w.route,line,windowLine,width,eqc:mouth.concat(line.map(GameMapExtent.fromBase)),
   date:w.opens[0]*12+w.opens[1]});
 }
 return rows.sort((a,b)=>a.date-b.date);
}

// Runs inside the offline Chromium painter. Compare the very same window
// immediately before and after a cut. A crossing cannot reveal a future canal.
function draw({rows,index,scale}){
 const row=rows[index],project=GameMapExtent.fromBase;
 function box(points,pad){
  const x=points.map(p=>p[0]),y=points.map(p=>p[1]);
  const left=Math.floor(Math.min(...x))-pad,top=Math.floor(Math.min(...y))-pad;
  return [left,top,Math.ceil(Math.max(...x))+pad-left,Math.ceil(Math.max(...y))+pad-top];
 }
 const [left,top,width,height]=box(row.eqc,16).map(v=>v*scale);
 const field=new Float32Array(width*height).fill(-12);
 function cut({eqc,width:span}){
  const radius=span*.5,reach=(radius+5)*scale;
  for(let n=1;n<eqc.length;n++){
   const [x,y]=eqc[n-1],ax=x*scale-left,ay=y*scale-top;
   const dx=(eqc[n][0]-x)*scale,dy=(eqc[n][1]-y)*scale,len=dx*dx+dy*dy;
   if(!len)continue;
   const x0=Math.max(0,Math.floor(ax+Math.min(0,dx)-reach));
   const x1=Math.min(width,Math.ceil(ax+Math.max(0,dx)+reach));
   const y0=Math.max(0,Math.floor(ay+Math.min(0,dy)-reach));
   const y1=Math.min(height,Math.ceil(ay+Math.max(0,dy)+reach));
   for(let j=y0;j<y1;j++)for(let i=x0;i<x1;i++){
    const u=i+.5-ax,v=j+.5-ay,t=Math.max(0,Math.min(1,(u*dx+v*dy)/len));
    const p=j*width+i;
    field[p]=Math.max(field[p],radius-Math.hypot(u-t*dx,v-t*dy)/scale);
   }
  }
 }
 const previous=new Uint8Array(field.length),wet=new Uint8Array(field.length);
 for(let i=0;i<index;i++)cut(rows[i]);
 const before=globalThis.paintCanalWindow(left,top,width,height,field,previous).data;
 if(row.key==='xin'){
  const [x,y]=row.eqc[0];
  if(previous[Math.floor(x*scale)-left+(Math.floor(y*scale)-top)*width]<128)
   throw Error('Xin mouth outside existing river');
 }
 cut(row);
 const after=globalThis.paintCanalWindow(left,top,width,height,field,wet).data;
 // Identical pixels remain transparent even at lake mouths. Filter colours
 // premultiplied when resampling to keep transparent shores free of dark rims.
 for(let k=0;k<after.length;k+=4){
  const different=after[k]!==before[k]||after[k+1]!==before[k+1]||after[k+2]!==before[k+2];
  after[k+3]=different?255:0;
 }
 function sample(u,v){
  const x=u*scale-left-.5,y=v*scale-top-.5,i=Math.floor(x),j=Math.floor(y);
  if(i<0||j<0||i+1>=width||j+1>=height)throw Error('Outside work window');
  const p=i+j*width,dx=x-i,dy=y-j;
  const out=[0,0,0,0];
  for(const [q,w] of [[p,(1-dx)*(1-dy)],[p+1,dx*(1-dy)],[p+width,(1-dx)*dy],[p+width+1,dx*dy]]){
   const a=after[4*q+3]*w;
   out[3]+=a;
   for(let c=0;c<3;c++)out[c]+=a*after[4*q+c];
  }
  if(out[3])for(let c=0;c<3;c++)out[c]/=out[3];
  return out;
 }
 function encode(regional){
  const rect=box(regional?row.windowLine:row.eqc,8);
  const [x,y,w,h]=rect;
  const canvas=document.createElement('canvas');
  canvas.width=w*scale;canvas.height=h*scale;
  const ctx=canvas.getContext('2d'),image=ctx.createImageData(canvas.width,canvas.height);
  let active=0;
  for(let j=0,k=0;j<canvas.height;j++)for(let i=0;i<canvas.width;i++,k+=4){
   const u=x+(i+.5)/scale,v=y+(j+.5)/scale;
   const p=regional?project([u,v]):[u,v];
   const rgba=sample(...p);
   if(rgba[3]){
    if(!i||!j||i===canvas.width-1||j===canvas.height-1)throw Error('Clipped canal bank '+row.key);
    active++;
   }
   image.data.set(rgba,k);
  }
  ctx.putImageData(image,0,0);
  return {rect,active,bytes:canvas.toDataURL('image/webp',.97).split(',')[1]};
 }
 const counts={samples:0,existing:0,miss:0};
 for(let n=1;n<row.eqc.length;n++){
  const [x,y]=row.eqc[n-1],dx=row.eqc[n][0]-x,dy=row.eqc[n][1]-y;
  const steps=Math.ceil(Math.hypot(dx,dy)*5);
  for(let i=n===1?0:1;i<=steps;i++){
   const p=Math.floor((x+dx*i/steps)*scale)-left+(Math.floor((y+dy*i/steps)*scale)-top)*width;
   counts.samples++;
   if(previous[p]>=128)counts.existing++;
   if(wet[p]<128)counts.miss++;
  }
 }
 return {counts,eqc:encode(false),laea:encode(true)};
}

async function main(){
 const cache=process.argv[2],check=process.argv.includes('--check');
 const source=fs.readFileSync(path.join(cache,'extent.json'));
 const receipt={grid:sha(source),inputs:Object.fromEntries(inputs.map(f=>[f,sha(read(f))])),outputs:{}};
 const rows=records(),art={},stats=[];
 const browser=await chromium.launch({channel:'chromium'});
 const files=new Map();
 try{
  const page=await browser.newPage();
  const initial=await prepare(page,source);
  initial.geography.canalWindows=true;
  await page.evaluate(paint,initial);
  for(const [index,{key,line,route}] of rows.entries()){
   const result=await page.evaluate(draw,{rows,index,scale});
   const entry=art[route]={line};
   const statsRow={key,...result.counts};
   assert.equal(statsRow.miss,0,key);
   for(const view of ['eqc','laea']){
    const {rect,bytes,active}=result[view];
    const file='assets/map-canals/'+key+'-'+view+'.webp',data=Buffer.from(bytes,'base64');
    assert.ok(active>0&&data.length<256*1024,file);
    entry[view]={rect,file,hash:sha(data)};
    files.set(file,data);
    statsRow[view]=active;
   }
   stats.push(statsRow);
   console.log(JSON.stringify(statsRow));
  }
 }finally{await browser.close()}
 files.set('map-canal-art.js',Buffer.from('globalThis.GameCanalArt='+JSON.stringify(art)+';\n'));
 for(const [name,data] of files)receipt.outputs[name]=sha(data);
 files.set('map-source/canal-render.json',Buffer.from(JSON.stringify(receipt,null,2)+'\n'));
 if(!check)fs.mkdirSync(path.join(__dirname,'assets/map-canals'),{recursive:true});
 for(const [file,bytes] of files){
  if(check)assert.ok(read(file).equals(bytes),'Stale '+file);
  else fs.writeFileSync(path.join(__dirname,file),bytes);
 }
 fs.writeFileSync(path.join(cache,'canal-wet.json'),JSON.stringify(stats,null,2)+'\n');
}
if(require.main===module)main().catch(error=>{console.error(error);process.exitCode=1});
