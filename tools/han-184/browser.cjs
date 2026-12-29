'use strict';
const {chromium}=require('../browser-tests/node_modules/playwright');
const assert=require('node:assert/strict');
const dir='build/han184/';
(async()=>{
 const browser=await chromium.launch({channel:'chromium',headless:true,args:['--num-raster-threads=1']});
 const errors=[];
 try{
  for(const locale of ['zh-Hant','ja']){
   const page=await browser.newPage({viewport:{width:1440,height:930},reducedMotion:'reduce'});
   const el=q=>page.locator(q);
   page.on('pageerror',e=>{errors.push(e.message);console.error(e.message);});
   page.on('response',r=>{if(r.status()>=400)errors.push([r.url(),r.status()]);});
   await page.addInitScript(lang=>localStorage.setItem('three-kingdoms-language',lang),locale);
   const inspect=async stage=>{
    const result=await page.evaluate(()=>{
     const rows=[...document.querySelectorAll('[data-realm-title]')];
     const title=id=>rows.find(n=>n.dataset.realmTitle===id)?.textContent;
     const cities=[...document.querySelectorAll('#world-map .city-hit')];
     const tip=id=>cities.find(n=>n.dataset.city===id)?.querySelector('title')?.textContent;
     return {goguryeo:title('goguryeo'),mokji:title('realm_mokji'),court:title('han'),
      arsacid:title('realm_arsacid'),titles:rows.length,ends:rows.map(n=>n.textContent).filter(t=>/[國国]$/.test(t)),
      local:rows.filter(n=>n.dataset.realmTitle.startsWith('district:')).length,
      guonei:tip('guonei'),shu:tip('shujun'),luoyang:tip('henan'),ganling:tip('qinghe'),
      guangyang:tip('yan'),zhuo:tip('fanyang'),blank:cities.filter(n=>n.classList.contains('unowned')).map(n=>n.dataset.city)};
    });
    console.log(locale,stage,JSON.stringify(result));
    assert.equal(result.goguryeo,'高句麗');assert.deepEqual(result.ends,[]);
    assert.match(result.guonei,/高句麗/);assert(!/男武/.test(result.guonei));
    assert.match(result.shu,/益州/);assert.match(result.luoyang,/朝廷直轄/);
    assert.match(result.ganling,/[黃黄]巾/);assert.match(result.zhuo,/義/);
    assert.deepEqual(result.blank,['luzon']);assert(result.local>0);
    if(stage!=='core'){
     assert.equal(result.mokji,'目支');assert.equal(result.arsacid,'安息');
    }
   };
   try{
    await page.goto(process.env.HAN_URL||'http://127.0.0.1:8971/');
    await el('#game-loading-start:enabled').click({timeout:125000});
    await page.waitForFunction(()=>!!setupPreview&&!busy,null,{timeout:70000});
    await el('#scenario').selectOption('mainland184-02');
    await el('#full-world').setChecked(false);
    await inspect('core');
    await el('#full-world').setChecked(true);
    await el('input[name=faction][value=goguryeo]').check();
    assert.equal(await page.evaluate(()=>setupPreview.factions.find(f=>f.id==='goguryeo').captain),'男武');
    await inspect('full');
    await el('#seed').evaluate(node=>{node.value='18402';});
    await el('#begin').click();
    await el('#map-topics').waitFor({timeout:70000});
    const modal=el('#event-dialog');
    for(let i=0;i<8&&await modal.isVisible();i++){
     for(const key of ['history-back','history-close','skip','next']){
      const b=modal.locator('[data-event-'+key+']');
      if(await b.isVisible()){await b.click();break;}
     }
    }
    await modal.waitFor({state:'hidden',timeout:6000});
    await el('#map-topics [data-topic=realm]').click();
    await inspect('live');
    const snapshot=()=>page.evaluate(()=>JSON.stringify(view.game));
    const before=await snapshot();
    await el('#topic-index').click();
    const dialog=el('#map-topic-list');
    assert.equal(await dialog.locator('[data-kind]').count(),5);
    const counts={};
    for(const kind of ['court','official','volunteer','tribe','yellow']){
     await dialog.locator('[data-kind="'+kind+'"]').click();
     const selected=dialog.locator('button[data-locate]:visible');
     const ids=await selected.evaluateAll(nodes=>nodes.map(n=>n.dataset.authority));
     assert(ids.length&&ids.every(v=>v===kind));counts[kind]=ids.length;
    }
    console.log(locale,JSON.stringify(counts));
    assert.deepEqual([counts.court,counts.volunteer,counts.yellow],[7,2,8]);
    assert.equal(Object.values(counts).reduce((a,b)=>a+b),206);
    assert.equal(before,await snapshot());
    await dialog.screenshot({path:dir+'filter-'+locale+'.jpg',quality:86});
    await page.setViewportSize({width:430,height:830});
    await dialog.locator('[data-kind="official"]').click();
    assert(await dialog.evaluate(m=>m.scrollWidth<=m.clientWidth+1));
    await dialog.screenshot({path:dir+'narrow-'+locale+'.jpg',quality:84});
   }catch(e){
    await page.screenshot({path:dir+'failed.jpg'});
    console.error((await el('body').innerText()).slice(-360));
    throw e;
   }finally{await page.close();}
  }
  assert.deepEqual(errors,[]);
 }finally{await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
