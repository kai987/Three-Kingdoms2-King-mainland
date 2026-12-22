#!/usr/bin/env node
// Build the master chart first, then derive the campaign layers from its pixels.
'use strict';
const fs=require('node:fs'),path=require('node:path');
const sha=data=>require('node:crypto').createHash('sha256').update(data).digest('hex');
const {chromium}=require('../tools/browser-tests/node_modules/playwright');
const {paint}=require('./render_regional_map.cjs');
const {draw}=require('./render_seasons.cjs');
const read=name=>fs.readFileSync(path.join(__dirname,name));
const inputs=['build_extent.py','render_extent.cjs','geographic_grid.py','geographic_routes.py',
 'river_widths.py','river_curves.py','map-river-curves.js','config/river-network.json','config/river-bends-29.json','config/atlas-28.json',
 'config/southern-29.json','config/maritime-211.json','build_map_bridges.cjs','map-source/atlas-water.json',
 'build_geography.py','render_regional_map.cjs','render_seasons.cjs','map-geography.js',
 'config/geographic-216.json','map-source/extent-tiles.sha256','map-source/geographic-vectors.json',
 'map-source/regional-land.png','map-source/valleys.png', 'map-source/woodlands.png', 'map-extent.js', 'world-chart.js', 'land-chart.js', 'map-geo-bridges.js','map-source/ridges.png','map-source/riparian.png'];

// Neighbouring tiles overlap by a pixel to avoid hairline gaps on fractional zoom.
// Sample both projections from one master, at eight pixels per world unit.
function encodeTile({regional,x,y,w,h}){
 const {data:src,width:stride}=globalThis.detailMaster;
 const patch=document.createElement('canvas'),ctx=patch.getContext('2d');
 patch.width=w*8+2;patch.height=h*8+2;
 const tile=ctx.createImageData(patch.width,patch.height),out=tile.data;
 if(!regional){
  for(let j=0;j<patch.height;j++){
   const row=4*(Math.max(0,Math.min(1800*8-1,y*8+j-1))*stride+x*8);
   const start=j*patch.width*4+4;
   out.set(src.subarray(row,row+w*32),start);
   out.set(src.subarray(row-(x?4:0),row-(x?4:0)+4),start-4);
   const right=row+w*32-(x+w===1872?4:0);
   out.set(src.subarray(right,right+4),start+w*32);
  }
 }else{
  // Interpolate the same survey grid used by campaign_crop.cjs.
  const line=v=>Array.from({length:w+3},(_,u)=>GameMapExtent.fromBase([x+u-1,v]));
  let top=line(y-1);
  for(let b=-1;b<=h;b++){
   const bottom=line(y+b+1);
   for(let j=Math.max(0,-1-8*b);j<8&&8*b+j<=8*h;j++){
    const fy=(j+.5)/8;
    let index=((b*8+j+1)*patch.width)*4;
    for(let a=-1;a<=w;a++){
     const u=top[a+1][0]*(1-fy)+bottom[a+1][0]*fy,v=top[a+1][1]*(1-fy)+bottom[a+1][1]*fy;
     const du=top[a+2][0]*(1-fy)+bottom[a+2][0]*fy-u,dv=top[a+2][1]*(1-fy)+bottom[a+2][1]*fy-v;
     for(let i=Math.max(0,-1-8*a);i<8&&8*a+i<=8*w;i++){
      const sx=u*8+du*(i+.5)-.5,sy=v*8+dv*(i+.5)-.5;
      const left=Math.floor(sx),above=Math.floor(sy),fx=sx-left,f=sy-above;
      const p=(above*stride+left)*4,q=p+stride*4;
      if(p<0||q+7>=src.length)throw Error('Tile outside master');
      for(let k=0;k<3;k++)out[index++]=(src[p+k]*(1-fx)+src[p+k+4]*fx)*(1-f)+(src[q+k]*(1-fx)+src[q+k+4]*fx)*f;
      out[index++]=255;
     }
    }
   }
   top=bottom;
  }
 }
 ctx.putImageData(tile,0,0);
 return patch.toDataURL('image/webp',.91).split(',')[1];
}

// The natural master and dated waterworks share the same inputs.
async function prepare(page,source,proof=false){
 const {grid,levels,geography,additions,riverLanes}=JSON.parse(source);
 require('./map-river-curves.js');
 if(JSON.stringify(riverLanes)!==JSON.stringify(globalThis.GameRiverCurves))
  throw Error('Rebuild river curves and extent grid together');
 if(!geography.riverArt)throw Error('Rebuild the extent grid with registered river artwork');
 geography.riverProof=proof;
 const {land,projection}=global.GameMapGeography;
 geography.campaign={land,projection};
 const data=name=>'data:image/png;base64,'+read('map-source/'+name+'.png').toString('base64');
 const sourceArt={grid,levels,geography,additions,
  land:data('regional-land'),valleys:data('valleys'),woodlands:data('woodlands'),ridges:data('ridges'),riparian:data('riparian')};
 await page.addScriptTag({path:path.join(__dirname,'map-geography.js')});
 await page.addScriptTag({path:path.join(__dirname,'map-extent.js')});
 // Register every opening once on the master sheet. No per-scenario
 // changes to the water survey or the campaign's movement graph.
 require('./map-extent.js');
 require('./world-chart.js');
 require('./map-geo-bridges.js');
 require('./land-chart.js');
 const {project,fromBase}=globalThis.GameMapExtent;
 const towns=[...Object.values(globalThis.GameMapGeography.cities).map(fromBase),
   ...Object.values(globalThis.GameWorldChart.sites).map(ll=>project(...ll))];
 const crossings=[...Object.values(globalThis.GameMapGeoBridges.bridges).map(b=>fromBase(b.center)),
   ...Object.values(globalThis.GameLandChart.bridges).flat(2)];
 return {...sourceArt,towns,crossings};
}

async function main(){
 const source=fs.readFileSync(path.join(process.argv[2],'extent.json'));
 const {bounds,dry}=JSON.parse(source);
 const browser=await chromium.launch({channel:'chromium'});
 try{
  const page=await browser.newPage();
  const prepared=await prepare(page,source,process.argv.includes('--river-proof'));
  const {geography,levels,grid,additions}=prepared;
  // Paint once. Decode neither a second illustration nor an overview
  // for the tiles. Both are sampled from the same full-resolution pixels.
  const {webp,preview,...stats}=await page.evaluate(paint,prepared);
  if(stats.masterPixels.join()!=='14976,14400')throw Error('Wrong master resolution');
  if(geography.riverProof){
   const proof=await page.evaluate(()=>{
    const {proof,...bounds}=globalThis.riverProof;
    const runs=[];
    for(let a=0,b=0;a<proof.length;a=b){
     while(b<proof.length&&proof[b]===proof[a])b++;
     if(proof[a])runs.push(a,b-a,proof[a]);
    }
    return {...bounds,runs};
   });
   fs.writeFileSync(path.join(process.argv[2],'river-proof.json'),JSON.stringify(proof));
  }
  const seasons=await page.evaluate(draw,{heights:levels,relief:{...grid,extent:true},additions});
  const files={'assets/map-wide.webp':webp};
  for(const [file,encoded] of Object.entries(seasons))files[file.replace('map-','map-wide-')]=encoded;
  const receipt={schema:'map-extent-v1',bounds,dry,stats,grid:sha(source),
   inputs:Object.fromEntries(inputs.map(name=>[name,sha(read(name))])),outputs:{}};
  for(const [file,encoded] of Object.entries(files)){
   const bytes=Buffer.from(encoded,'base64');
   if(!bytes.length||bytes.length>16*1024*1024)throw Error('Invalid size for '+file+' '+bytes.length);
   receipt.outputs[file]=sha(bytes);
   console.log(file,bytes.length);
  }
  for(const [file,encoded] of Object.entries(files))fs.writeFileSync(path.join(__dirname,file),Buffer.from(encoded,'base64'));
  fs.mkdirSync(path.join(__dirname,'assets/map-detail'),{recursive:true});
  for(const [projection,count,w,h] of [['eqc',6,312,300],['laea',4,338,256]]){
   for(let row=0;row<count;row++)for(let col=0;col<count;col++){
    const file=`assets/map-detail/${projection}-${col}-${row}.webp`;
    const bytes=Buffer.from(await page.evaluate(encodeTile,{regional:projection==='laea',x:col*w,y:row*h,w,h}),'base64');
    if(!bytes.length||bytes.length>4*1024*1024)throw Error('Invalid tile '+file);
    receipt.outputs[file]=sha(bytes);
    console.log(file,bytes.length);
    fs.writeFileSync(path.join(__dirname,file),bytes);
   }
  }
  fs.writeFileSync(path.join(__dirname,'map-source/extent.json'),JSON.stringify(receipt,null,2)+'\n');
  fs.writeFileSync(path.join(process.argv[2],'overview.webp'),Buffer.from(preview,'base64'));
 }finally{await browser.close();}
 for(const script of ['render_regional_map.cjs','render_seasons.cjs']){
  require('node:child_process').execFileSync(process.execPath,[path.join(__dirname,script)],{stdio:'inherit'});
 }
}
module.exports={prepare};
if(require.main===module)main().catch(error=>{console.error(error);process.exitCode=1;});
