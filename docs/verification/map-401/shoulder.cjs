'use strict';
// Probe a plain outside all three legacy detail regions. Use the real
// Canvas/SVG pipeline with a known canopy and one wide, blue channel.
const {run,assert}=require('../map-400/browser.cjs');
run(async browser=>{
 const page=await browser.newPage();
 await page.addScriptTag({path:'game/map-roadside.js'});
 const sample=await page.evaluate(async()=>{
  const ns='http://www.w3.org/2000/svg';
  document.body.innerHTML='<svg data-projection="eqc" viewBox="1 1 45 45"><g id="map-detail"></g></svg>';
  const svg=document.querySelector('svg'),source=document.createElementNS(ns,'image');
  const tile=document.createElement('canvas');tile.width=tile.height=400;
  const c=tile.getContext('2d');
  c.fillStyle='#28491e';c.fillRect(0,0,400,400);
  c.fillStyle='#1d82b3';c.fillRect(225,0,56,400);
  source.onload=()=>{source.dataset.ready='1'};
  for(const [key,n] of Object.entries({x:-.125,y:-.125,width:50,height:50}))source.setAttribute(key,n);
  svg.querySelector('g').append(source);
  const loaded=new Promise((resolve,reject)=>{
   source.addEventListener('load',resolve,{once:true});source.addEventListener('error',reject,{once:true});
  });
  source.setAttribute('href',tile.toDataURL());await loaded;
  const refresh=GameRoadside.prepare(svg,['M0 8L47 8'],[[[28,8],[35,8]]]);
  refresh(8);await new Promise(requestAnimationFrame);
  const patch=svg.querySelector('#roadside-detail image');
  const img=new Image();img.src=patch.getAttribute('href');await img.decode();
  c.clearRect(0,0,400,400);c.drawImage(img,0,0);
  const pixel=(x,y)=>Array.from(c.getImageData(x,y,1,1).data);
  refresh(3);refresh(8);
  return {centre:pixel(100,64),upper:pixel(100,59),lower:pixel(100,68),outside:pixel(100,79),
   river:pixel(250,64),shore:pixel(222,173),cached:patch===svg.querySelector('#roadside-detail image')};
 });
 console.log('shoulder',JSON.stringify(sample));
 const {centre,upper,lower,river,shore,outside,cached}=sample;
 assert(centre[3]>220&&centre[0]>centre[1]&&centre[1]>centre[2]);
 for(const side of [upper,lower])assert(side[3]>0&&side[3]<centre[3]&&side[0]<centre[0]);
 assert.equal(outside[3],0);assert.equal(river[3],0);assert(shore[3]>0);assert(cached);
 await page.close();
}).catch(e=>{console.error(e);process.exitCode=1});
