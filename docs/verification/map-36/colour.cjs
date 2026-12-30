// Measure the two live levels at identical camera coordinates. No resizing of screenshots.
const {chromium}=require('../../../tools/browser-tests/node_modules/playwright');
const assert=require('node:assert/strict');
const baseline=process.argv.includes('--base');
async function measure(page,stage){
 const svg=page.locator('#world-map');
 const levels=[];
 for(const button of ['#all-map','#region','#map-closeup']){
  await page.click(button);
  await page.waitForTimeout(220);
  levels.push(await svg.evaluate(map=>{
   const style=q=>getComputedStyle(map.querySelector(q));
   const tint=style('.realm-tints');
   return {zoom:map.dataset.zoom,range:map.dataset.range,projection:map.dataset.projection,
    tint:tint.opacity,wash:tint.filter,base:style(':scope > image').filter,
    tile:map.querySelector('#map-detail image')?style('#map-detail image').filter:null};
  }));
 }
 const hidden=await page.addStyleTag({content:`
 #world-map > :not(defs,image,#map-detail) {visibility:hidden!important}
 #world-map[data-probe] #map-detail{visibility:hidden!important}
 .projection-tools,#map-dock,.map-bottom-bar,.map-zoom-controls{visibility:hidden!important}`});
 await svg.evaluate(async map=>{
  const pics=[map.querySelector(':scope > image'),...map.querySelectorAll('#map-detail image')];
  if(pics.length<2)throw Error('No detail available');
  await Promise.all(pics.map(el=>{const img=new Image();img.src=el.getAttribute('href');return img.decode()}));
 });
 await page.mouse.move(1,1);
 const images=[];
 for(const hide of [true,false]){
  await svg.evaluate((e,hide)=>e.toggleAttribute('data-probe',hide),hide);
  images.push((await svg.screenshot()).toString('base64'));
 }
 await hidden.evaluate(e=>e.remove());
 const means=await page.evaluate(async images=>Promise.all(images.map(async bytes=>{
  const im=new Image();im.src='data:image/png;base64,'+bytes;await im.decode();
  const canvas=document.createElement('canvas');canvas.width=im.width;canvas.height=im.height;
  const ctx=canvas.getContext('2d');ctx.drawImage(im,0,0);
  const rgb=ctx.getImageData(8,8,im.width-16,im.height-16).data,sums=[0,0,0];
  for(let i=0;i<rgb.length;i+=4)for(let k=0;k<3;k++)sums[k]+=rgb[i+k];
  return sums.map(s=>+(s*4/rgb.length).toFixed(3));
 })),images);
 const delta=means[0].map((v,i)=>+Math.abs(v-means[1][i]).toFixed(3));
 console.log(JSON.stringify({stage,levels,means,delta}));
 if(!baseline){
  assert(levels.every(s=>s.tint===levels[0].tint&&s.wash===levels[0].wash));
  assert.equal(levels[2].tile,levels[2].base);
  assert(Math.max(...delta)<=3);
 }
 await page.click('#all-map');
}
(async()=>{
 const browser=await chromium.launch({channel:'chromium'});
 try{
  const page=await browser.newPage({viewport:{width:1700,height:1100},reducedMotion:'reduce'});
  await page.goto('http://127.0.0.1:'+(baseline?8951:process.argv.includes('--tones')?8952:8947)+'/Three-Kingdoms2-King-mainland/#red-fleet');
  await page.click('#game-loading-start',{timeout:165000});
  await page.locator('input[name=faction][value=wei]').check();
  await measure(page,'opening');
  await page.click('#map-projection');
  await page.waitForSelector('#world-map[data-projection=laea]');
  await measure(page,'lambert');
  await page.click('#map-projection');
  await page.waitForSelector('#world-map[data-projection=eqc]');
  await page.click('#begin');
  await page.waitForFunction(()=>!!document.querySelector('#end-turn')&&!document.body.classList.contains('busy'));
  await page.waitForTimeout(1950);
  for(let i=0;i<20&&await page.locator('#event-dialog').isVisible();i++)await page.locator('#event-dialog :is([data-event-skip],[data-event-next])').first().click();
  await page.locator('#city-jump').selectOption('yingchuan');
  await measure(page,'campaign');
  for(const key of ['army','grain','people']){
   await page.click('#map-topics [data-topic="'+key+'"]');
   await measure(page,key);
  }
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
