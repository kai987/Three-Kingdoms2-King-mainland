const {chromium}=require('../../../tools/browser-tests/node_modules/playwright');
const {resolve}=require('node:path');
const assert=require('node:assert/strict');
(async()=>{
 const browser=await chromium.launch({channel:'chromium'});
 try{
  const page=await browser.newPage({viewport:{width:1040,height:760}});
  await page.route("http://map.test/**",route=>{
   const file=new URL(route.request().url()).pathname.slice(1);
   if(!["axis/index.html","axis/normal.png","large.png","axis/giant.png"].includes(file))return route.abort();
   return route.fulfill({path:resolve("art/map-400-forts",file)});
  });
  await page.goto("http://map.test/axis/index.html");
  const city=await page.evaluate(async()=>{
   const rows=[];
   for(const img of document.querySelectorAll('main img')){
    await img.decode();
    const w=img.naturalWidth,h=img.naturalHeight;
    const canvas=document.createElement('canvas');
    canvas.width=w;canvas.height=h;
    const c=canvas.getContext('2d');c.drawImage(img,0,0);
    const data=c.getImageData(0,0,w,h).data;
    let clear=0,solid=0,edge=0,common=0;
    for(let y=0;y<h;y++)for(let x=0;x<w;x++){
     const a=data[4*(y*w+x)+3];
     if(a===0)clear++;
     if(a>127){
      solid++;
      if(data[4*(y*w+w-1-x)+3]>127)common++;
      if(x===0||x===w-1||y===0||y===h-1)edge++;
     }
    }
    rows.push({name:img.getAttribute('src'),w,h,clear,solid,edge,mirrorIoU:common/(solid*2-common)});
   }
   return rows;
  });
  console.log(JSON.stringify(city,null,2));
  assert.equal(city.length,3);
  for(const c of city){assert(c.clear>0&&c.solid>0&&c.edge===0);}
  for(const c of [city[0],city[2]])assert(c.mirrorIoU>=.94);
  if(process.argv[2])await page.screenshot({path:process.argv[2],fullPage:true});
 }finally{await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1});
