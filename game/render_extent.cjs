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
 'build_geography.py','render_regional_map.cjs','render_seasons.cjs','map-geography.js',
 'config/geographic-216.json','map-source/extent-tiles.sha256','map-source/geographic-vectors.json',
 'map-source/regional-land.png','map-source/ridges.png'];

async function main(){
 const source=fs.readFileSync(path.join(process.argv[2],'extent.json'));
 const {grid,levels,geography,additions,bounds,dry}=JSON.parse(source);
 const {land,projection}=global.GameMapGeography;
 geography.campaign={land,projection};
 const browser=await chromium.launch({channel:'chromium'});
 try{
  const page=await browser.newPage();
  const data=name=>'data:image/png;base64,'+read('map-source/'+name+'.png').toString('base64');
  const {webp,preview,...stats}=await page.evaluate(paint,{grid,levels,geography,additions,
   land:data('regional-land'),ridges:data('ridges')});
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
  fs.writeFileSync(path.join(__dirname,'map-source/extent.json'),JSON.stringify(receipt,null,2)+'\n');
  fs.writeFileSync(path.join(process.argv[2],'overview.webp'),Buffer.from(preview,'base64'));
 }finally{await browser.close();}
 for(const script of ['render_regional_map.cjs','render_seasons.cjs']){
  require('node:child_process').execFileSync(process.execPath,[path.join(__dirname,script)],{stdio:'inherit'});
 }
}
main().catch(error=>{console.error(error);process.exitCode=1;});
