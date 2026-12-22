// Paired EQC views. Match the span of the supplied canal crop (651 physical pixels).
const {chromium}=require('../../../tools/browser-tests/node_modules/playwright');
const assert=require('node:assert/strict'),fs=require('node:fs');
const base=process.argv.includes('--base'),dir='build/m361/',side=base?'old':'new';
(async()=>{
 const browser=await chromium.launch({channel:'chromium'});
 try{
  const page=await browser.newPage({viewport:{width:1720,height:1180},deviceScaleFactor:2,reducedMotion:'reduce'});
  await page.addInitScript(()=>localStorage.setItem('three-kingdoms-language','zh-Hant'));
  await page.goto('http://127.0.0.1:'+(base?8951:8947)+'/Three-Kingdoms2-King-mainland/#red-fleet');
  await page.locator('#game-loading-start').click({timeout:165000});
  await page.locator('input[name=faction][value=wei]').check();
  await page.locator('#full-world').check();
  await page.locator('#begin').click();
  await page.waitForFunction(()=>!!document.querySelector('#end-turn')&&!document.body.classList.contains('busy'));
  await page.waitForTimeout(1700);
  for(let i=0;i<20&&await page.locator('#event-dialog').isVisible();i++)await page.locator('#event-dialog :is([data-event-skip],[data-event-next])').first().click();
  const map=page.locator('#world-map');
  if(await page.locator('#map-realm-colour').getAttribute('aria-pressed')==='true')await page.click('#map-realm-colour');
  const result={};
  for(const [view,id,x,y] of [['xin','youbeiping',1200.4,304.8],['west','liucheng',1220,255.2]]){
   await page.selectOption('#city-jump',id);
   await page.mouse.move(1,1);
   await page.evaluate(([x,y])=>{document.activeElement.blur();mapNavigation.focus(x,y,19)},[x,y]);
   await page.waitForTimeout(350);
   const zoom=await map.evaluate(svg=>+svg.dataset.zoom*651/(39.52*svg.getScreenCTM().a*devicePixelRatio));
   await page.evaluate(([x,y,z])=>mapNavigation.focus(x,y,z),[x,y,zoom]);
   await page.waitForTimeout(480);
   const entry=await map.evaluate(async(svg,id)=>{
    const find=q=>svg.querySelector(q);
    const tile=find('#map-detail image'),wall=find('.city-hit[data-city="'+id+'"] .fort-walls');
    const channel=find('[data-work-channel=historical_canal_xin]');
    const sprite=find(wall.getAttribute('href')+' image.fort-art');
    async function pixels(el){
     const image=new Image();image.src=el.getAttribute('href');await image.decode();
     return image.naturalWidth;
    }
    const unit=svg.getScreenCTM().a*devicePixelRatio;
    const density=(await pixels(tile))/tile.width.baseVal.value;
    const cityWidth=sprite.width.baseVal.value*wall.getScreenCTM().a*devicePixelRatio;
    const round=n=>+n.toFixed(3);
    const mask=find('.city-hit[data-city="'+id+'"] .city-hit-area');
    return {box:svg.getAttribute('viewBox'),id,marker:wall.getAttribute('href'),hit:mask.getAttribute('d')||mask.getBoundingClientRect().toJSON(),
     channel:[channel?.getAttribute('d'),channel?.querySelector('title')?.textContent],
     step:round(unit),density,terrainScale:round(unit/density),cityWidth:round(cityWidth),cityPixels:await pixels(sprite),
     tile:tile.dataset.tile,ground:svg.querySelectorAll('.fort-ground').length,
     shadow:svg.querySelectorAll('defs > g[id^="fort-"] ellipse').length};
   },id);
   console.log(view,JSON.stringify(entry));
   const box=await map.boundingBox();
   await page.screenshot({path:dir+view+'-'+side+'.png',clip:{x:box.x+box.width/2-344,y:box.y+box.height/2-133,width:688,height:266}});
   result[view]=entry;
  }
  fs.writeFileSync(dir+side+'.json',JSON.stringify(result,null,2)+'\n');
  if(!base){
   const old=JSON.parse(fs.readFileSync(dir+'old.json'));
   for(const [key,row] of Object.entries(result)){
    assert.deepEqual(row,{...old[key],ground:0,shadow:0});
    assert.equal(row.channel[1],'新河');
    assert.equal(row.density,8);
   }
  }
 }finally{await browser.close()}
})().catch(err=>{console.error(err);process.exitCode=1});
