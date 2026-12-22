const {chromium}=require('../../../tools/browser-tests/node_modules/playwright'),fs=require('fs');
require('../../../game/map-geography.js');require('../../../game/map-extent.js');
const lines=require('../../../build/m37/extent.json').geography.riverArt.lines;
const test=fs.readFileSync('tests/browser_ui.spec.mjs','utf8').split('const visibleWater=await map.evaluate')[1];
const sites=JSON.parse(test.split('points:')[1].split('.map')[0]);
(async()=>{
 const browser=await chromium.launch({channel:'chromium'});
 try{
 const page=await browser.newPage();
 const colors=await page.evaluate(async({sites,src})=>{
   const img=new Image();img.src=src;await img.decode();
   const c=document.createElement('canvas');c.width=img.width;c.height=img.height;
   const ctx=c.getContext('2d',{willReadFrequently:true});ctx.drawImage(img,0,0);
   return sites.map(([x,y])=>[...ctx.getImageData(4*x+4,4*y+4,1,1).data]);
 },{sites,src:'data:image/webp;base64,'+fs.readFileSync('game/assets/map-regions.webp','base64')});
 let passed=0;
 for(const [i,[a,b]] of sites.entries()){
  const [r,g,blue,alpha]=colors[i],[x,y]=GameMapExtent.fromBase([a+1.125,b+1.125]);
  let match='',min=Infinity,w=0;
  for(const {key,points} of lines)for(let j=1;j<points.length;j++){
   const [ax,ay,start]=points[j-1],[bx,by,end]=points[j],dx=bx-ax,dy=by-ay;
   const t=Math.min(1,Math.max(0,((x-ax)*dx+(y-ay)*dy)/(dx*dx+dy*dy)));
   const dist=Math.hypot(x-ax-dx*t,y-ay-dy*t);
   if(dist<min){min=dist;match=key;w=start+t*(end-start)}
  }
  const ok=blue-r>65&&blue-g>8&&alpha===255;
  console.log(a,b,ok?'wet':'FAIL',blue-r,blue-g,min<6?match+' d='+min.toFixed(2)+' w='+w.toFixed(2):'other');
  if(ok)passed++;
 }
 if(passed!==sites.length)process.exitCode=1;
 }finally{await browser.close()}
})();
