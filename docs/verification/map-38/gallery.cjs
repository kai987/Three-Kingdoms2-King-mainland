'use strict';
const {chromium}=require('../../../tools/browser-tests/node_modules/playwright');
const assert=require('node:assert/strict'),fs=require('node:fs');
const output='build/road-study-5ccedb40/public/river38/';
fs.mkdirSync(output,{recursive:true});
fs.copyFileSync(__dirname+'/gallery.html',output+'index.html');
for(const key of ['hai','lu','ying','qian','cangwu','xiang','wu','jialing','gan','qingjiang']){
 for(const v of ['old','new'])fs.copyFileSync('build/m38/'+key+'-'+v+'.png',output+key+'-'+v+'.png');
}
(async()=>{
 const browser=await chromium.launch({channel:'chromium'});
 try{
  // Decode the game's own 8 px/unit detail tiles at the original pixel
  // scale. The one-pixel gutter is not part of either neighbouring tile.
  const atlas=await browser.newPage();
  const frames={hai:[1161,342],lu:[1159,301],ying:[1115,502],qian:[1238,602],
   cangwu:[993,793],xiang:[1044,700],wu:[913,644],jialing:[868,506],
   gan:[1124,714],qingjiang:[983,595]};
  for(const [id,[cx,cy]] of Object.entries(frames)){
   for(const version of ['old','new']){
    const dir=version==='old'?'build/m38/base':'build/web';
    const x=cx-49,y=cy-34,parts=[];
    for(let i=Math.floor(x/312);i*312<x+98;i++)for(let j=Math.floor(y/300);j*300<y+68;j++){
     const bytes=fs.readFileSync(dir+'/assets/map-detail/eqc-'+i+'-'+j+'.webp');
     parts.push({left:(312*i-x)*8,top:(300*j-y)*8,src:'data:image/webp;base64,'+bytes.toString('base64')});
    }
    const url=await atlas.evaluate(async pieces=>{
     const canvas=document.createElement('canvas');canvas.width=784;canvas.height=544;
     const ctx=canvas.getContext('2d');
     for(const {left,top,src} of pieces){
      const im=new Image();im.src=src;await im.decode();
      ctx.drawImage(im,1,1,2496,2400,left,top,2496,2400);
     }
     return canvas.toDataURL();
    },parts);
    fs.writeFileSync(output+'terrain-'+id+'-'+version+'.png',Buffer.from(url.split(',')[1],'base64'));
   }
  }
  await atlas.close();
  for(const [width,height] of [[1440,900],[1024,768],[390,844]]){
   const page=await browser.newPage({viewport:{width,height}});
   const errors=[];
   page.on('pageerror',e=>errors.push(e.message));
   page.on('response',r=>{if(!r.ok())errors.push(r.url())});
   await page.goto('http://127.0.0.1:8956/river38/');
   let pairs=0;
   for(const terrain of [true,false]){
    if(!terrain)await page.locator('#ground').click();
    for(const basin of await page.locator('#basin button').all()){
    await basin.click();
    for(const btn of await page.locator('#areas button').all()){
     await btn.click();
     await page.evaluate(()=>Promise.all([...document.images].map(i=>i.decode())));
     const [a,b]=await page.evaluate(()=>[...document.images].map(im=>[im.naturalWidth,im.naturalHeight,im.clientWidth,im.clientHeight]));
     assert.deepEqual(a,b);
     assert.ok(terrain?a[0]===784:a[0]>900);
     assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
     if(terrain&&await btn.textContent()==='子牙河')await page.screenshot({path:'build/m38/gallery-'+width+'.png',fullPage:true});
     pairs++;
    }
   }
   }
   assert.equal(pairs,20);
   await page.locator('#style button').last().click();
   const rect=await page.locator('#compare').boundingBox();
   await page.mouse.move(rect.x+rect.width*.4,rect.y+80);
   await page.mouse.down();await page.mouse.move(rect.x+rect.width*.63,rect.y+80,{steps:5});await page.mouse.up();
   assert.equal(await page.locator('#wiper').inputValue(),'63');
   await page.locator('#style button').first().click();
   assert.equal(await page.locator('#wiper').isVisible(),false);
   assert.deepEqual(errors,[]);
   console.log(width,pairs,'matched pairs loaded, slider, columns and width OK');
   await page.close();
  }
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
