'use strict';
const assert=require('node:assert/strict');
const {chromium}=require('../browser-tests/node_modules/playwright');
const dir='docs/verification/youzhou-kin/';
(async()=>{
 const browser=await chromium.launch({channel:'chromium',headless:true,args:['--num-raster-threads=1']});
 const page=await browser.newPage({viewport:{width:1440,height:960},reducedMotion:'reduce',locale:'zh-TW'});
 const el=q=>page.locator(q), errors=[];
 page.setDefaultTimeout(15000);
 page.on('pageerror',e=>errors.push(e.message));
 page.on('response',r=>{if(r.status()>=400)errors.push([r.url(),r.status()]);});
 const shot=async file=>{
  await page.evaluate(()=>document.fonts.ready);
  await page.waitForTimeout(450);
  await page.screenshot({path:dir+file+'.jpg',quality:91});
 };
 try{
  await page.addInitScript(()=>localStorage.setItem('three-kingdoms-language','zh-Hant'));
  await page.goto('http://127.0.0.1:8776/');
  await el('#game-loading-start:enabled').click({timeout:90000});
  await el('#world-map').waitFor({timeout:30000});
  await page.waitForFunction(()=>!!setupPreview&&!busy);
  assert.equal(await page.evaluate(()=>setupPreview.map_cities.find(c=>c.id==='yan').name),'廣陽郡');
  const note=el('.setup-options .scenario-notes').first();
  assert.match(await note.textContent(), /劉備在涿郡募義/);
  await el('.setup-options > summary').first().click();
  await note.locator('summary').first().click();
  await note.scrollIntoViewIfNeeded();
  await shot('opening');
  await el('.setup-options > summary').first().click();
  assert(await page.evaluate(()=>setPreviewFaction('shu','fanyang',true)));
  console.log('preview', await page.evaluate(()=>[setupPreview.id,setupPreview.map_names.yan,setupPreview.faction,setupPreview.initial_owners.fanyang]));
  await el('#seed').fill('18402',{force:true});
  await el('#begin').click();
  await page.waitForFunction(()=>!busy&&!setupPreview&&view.game?.player==='shu');
  await el('[data-event-skip],[data-event-next]').first().click();
  await page.waitForFunction(()=>!document.querySelector('dialog[open]'));
  await page.evaluate(()=>showCityInformation('yan'));
  await el('[data-city-administration]').waitFor();
  console.log('district',await el('[data-city-administration]').innerText());
  await el('.city-history > summary').click();
  assert.match(await el('[data-city-governor]').innerText(),/守將/);
  await shot('guangyang');
  await el('dialog[open] [data-cancel]').last().click();
  await page.evaluate(()=>showHistoryChoices());
  await el('[data-story][data-path=record]').first().click();
  await el('[data-event-scene=historical-arc-zhuo]').waitFor();
  await shot('zhuo');
  const revision=await page.evaluate(()=>view.revision);
  await el('[data-event-next]').click();
  await el('#utility-menu > summary').click();
  await el('#event-history').click();
  await el('[data-event-history-entry]').filter({hasText:'涿郡募義'}).first().click();
  await el('[data-event-root] [data-language-picker]').selectOption('ja');
  await page.setViewportSize({width:390,height:844});
  await el('#event-title').filter({hasText:'涿郡の義勇兵'}).waitFor();
  await shot('zhuo-ja');
  assert.equal(await page.evaluate(()=>view.revision),revision);
  await page.setViewportSize({width:1440,height:960});
  await el('[data-event-root] [data-language-picker]').selectOption('zh-Hant');
  const count=await page.evaluate(async()=>{
   const ids=Array.from({length:264},(_,i)=>'kin-'+(i+97));
   for(const key of ids){
    const entry=GamePortraits.civilEntry(key);
    if(!entry)throw Error(key);
    const img=new Image();img.src=entry.path;await img.decode();
    if(img.naturalWidth!==224||img.naturalHeight!==224)throw Error(entry.path);
   }
   return ids.length;
  });
  const examples=require('../../'+dir+'verified.json').examples;
  const gallery=await page.evaluate(items=>{
   const labels={plain:'中原',steppe:'草原',tarim:'西域',persia:'波斯',india:'天竺',funan:'扶南',wa:'倭'};
   const panel=document.createElement('section');
   panel.id='kin-proof';
   const grid=document.createElement('div');
   panel.style.cssText='width:1376px;position:fixed;left:0;top:0;z-index:9000;box-sizing:border-box;padding:30px;background:#092622;color:#fff1cd;font:20px "Songti TC",serif;';
   panel.innerHTML='<h1>家族圖鑑　成年子女肖像選例</h1>';
   panel.firstChild.style.cssText='margin:0 0 20px;font-size:30px;letter-spacing:4px;color:#f2cb83;font-weight:600';
   grid.style.cssText='display:grid;grid-template-columns:repeat(5,1fr);gap:18px 14px';
   for(const sample of items){
    const cell=document.createElement('section');
    const names=Object.entries(sample.origin).map(([k,v])=>labels[k]+' '+(v/1024*100)+'%');
    cell.innerHTML='<h2>'+sample.title+'</h2>'+sample.faces.map(f=>GamePortraits.civilHtml(f,sample.title)).join('')+
        '<p>'+names.slice(0,2).join(' · ')+'<br>'+names.slice(2).join(' · ')+'</p>';
    cell.style.cssText='border-top:1px solid #ae8c53;text-align:center';
    cell.firstChild.style.cssText='font:22px "Songti TC",serif;color:#f6da9f;margin:9px auto 6px';
    cell.lastChild.style.cssText='margin:4px 0;font:16px "Songti TC",serif;line-height:1.35;color:#f1e7d6';
    for(const img of cell.querySelectorAll('img')){
     img.style.cssText='width:119px;height:119px;border:1px solid #ad8d5f;display:inline-block;margin:0 2px;object-fit:cover';
    }
    grid.append(cell);
   }
   panel.append(grid);
   document.querySelector('dialog[open]').close();
   document.body.append(panel);
   return Promise.all([...panel.querySelectorAll('img')].map(i=>i.decode())).then(()=>panel.querySelectorAll('img').length);
  },examples);
  assert.equal(gallery,20);
  const size=await el('#kin-proof').boundingBox();
  assert(size.width===1376&&size.height<800&&size.height>470,JSON.stringify(size));
  await el('#kin-proof').screenshot({path:dir+'lineages.jpg',quality:95});
  assert.equal(count,264);assert.deepEqual(errors,[]);
  console.log('decoded',count,'errors',errors);
 }catch(e){
  console.log(errors.slice(0,6));
  await page.screenshot({path:'build/youzhou-art/debug.jpg',quality:78});
  throw e;
 }finally{await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
