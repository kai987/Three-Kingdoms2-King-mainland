'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const {chromium} = require('../browser-tests/node_modules/playwright');
const dir = 'build/han-court/';
(async () => {
 const browser = await chromium.launch({channel:'chromium',headless:true,args:['--num-raster-threads=1']});
 const errors = [];
 try {
  for(const locale of ['zh-Hant','ja']){
   const page = await browser.newPage({viewport:{width:1366,height:900},reducedMotion:'reduce'});
   page.on('pageerror',e=>errors.push(e.message));
   page.on('response',r=>{if(r.status()>=400) errors.push([r.url(),r.status()]);});
   const el = q=>page.locator(q);
   const snapshot = async (key,locator)=>{
    await page.evaluate(()=>document.fonts.ready);
    await locator.screenshot({path:dir+key+'-'+locale+'.jpg',quality:88});
   };
   try {
    await page.addInitScript(lang=>localStorage.setItem('three-kingdoms-language',lang),locale);
    await page.goto('http://127.0.0.1:8796/');
    await el('#game-loading-start:enabled').click({timeout:90000});
    await page.waitForFunction(()=>!!setupPreview&&!busy,null,{timeout:50000});
    const opening = locale==='ja'?'mainland188-06':'mainland184-02';
    await el('#scenario').selectOption(opening,{force:true});
    await page.waitForFunction(id=>setupPreview?.id===id&&!busy,opening);
    assert(await page.evaluate(()=>setPreviewFaction('han','henan',true)));
    const summary = el('#setup-summary');
    await summary.locator('img').first().evaluate(img=>img.decode());
    assert.match(await summary.innerText(),/劉宏/);
    assert.equal(await summary.locator('.court-banner').getAttribute('data-mark'),'漢');
    await snapshot('opening',summary);
    for(const [month,id,portrait,expected] of [[3,1196,'ling','劉宏'],[4,1197,'shao',locale==='ja'?'劉弁':'劉辯'],[9,1198,'xian','劉協']]){
     const save = fs.readFileSync(dir+'han-'+month+'.json','utf8');
     assert(await page.evaluate(raw=>loadSave(raw),save));
     const pid = 'historical-han-'+portrait;
     assert.equal(await page.evaluate(()=>view.catalog.factions.find(r=>r.id==='han').ruler_person_id),pid);
     await page.evaluate(id=>showPerson(id),id);
     const person = el('dialog[open]').first();
     await person.locator('[data-biography-kind="historical"]').first().waitFor({state:'attached',timeout:12000});
     const face = person.locator('img[src*="'+pid+'.webp"]').first();
     await face.evaluate(img=>img.decode());
     assert.equal(await face.evaluate(img=>img.naturalWidth),622);
     assert((await person.innerText()).includes(expected));
     console.log(locale,portrait,(await person.innerText()).slice(0,45));
     await snapshot(portrait,person);
     await page.evaluate(()=>dialog.close());
    }
   } catch(e) {
    await page.screenshot({path:dir+'failed.jpg'});
    console.error(errors, (await el('body').innerText()).slice(-460));
    throw e;
   }
   await page.close();
  }
  assert.deepEqual(errors,[]);
 } finally { await browser.close(); }
})().catch(e=>{console.error(e);process.exitCode=1;});
