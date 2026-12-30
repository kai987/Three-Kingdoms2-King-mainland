'use strict';
const {chromium}=require('../browser-tests/node_modules/playwright');
const assert=require('node:assert/strict');
const out=process.env.SHOTS||'build/kin42/native/';
const addr=process.argv[2]||'http://127.0.0.1:18938/';
assert.equal(new URL(addr).hostname,'127.0.0.1');
(async()=>{
 const browser=await chromium.launch({channel:'chromium',headless:true});
 const errors=[];
 try{
  for(const mode of ['oil','court']){
   const mobile=mode==='court';
   const page=await browser.newPage({viewport:mobile?{width:390,height:844}:{width:1410,height:900},reducedMotion:'reduce',hasTouch:mobile});
   const el=q=>page.locator(q);

   page.setDefaultTimeout(75000);
   page.on('pageerror',e=>errors.push(e.message));

   page.on('response',r=>{if(r.status()>=400)console.log(r.url(),r.status()),r.text().then(b=>console.log(b.slice(0,100))),errors.push([r.status(),r.url()]);});
   page.on('console',e=>{if(e.type()==='error')errors.push(e.text().slice(0,150));});
   async function shot(id){
    await page.evaluate(()=>document.fonts.ready);
    await page.waitForTimeout(420);
    await page.screenshot({path:out+mode+'-'+id+'.jpg',quality:92});
   }
   try{
    await page.addInitScript(()=>localStorage.setItem('three-kingdoms-language','zh-Hant'));
    await page.goto(addr+(mobile?'#court':'#oil'));
    await el('#game-loading-start:enabled').click({timeout:105000});
    await el('#scenario').waitFor({timeout:65000});
    const tab=mode=>el('[data-kin-mode="'+mode+'"]');
    await el('#scenario').selectOption('mainland208-10');
    await el('input[name=faction][value=wei]').check();
    await el('#full-world').setChecked(mobile);
    await el('#begin').click();
    await page.waitForFunction(()=>view?.game?.player==='wei'&&!busy);
    await page.addLocatorHandler(el('#event-dialog[open]'),async()=>{
     const skip=el('#event-dialog [data-event-skip]');
     await (await skip.count()?skip:el('#event-dialog [data-event-next]')).click();
    },{noWaitAfter:true});
    const book=()=>page.evaluate(()=>JSON.stringify(view.game.extension.households));
    const before=await book();
    assert.equal(JSON.parse(before).opening_version,1);
    assert.equal(JSON.parse(before).couples.length,16);
    await el('#city-jump').selectOption('wei');
    await el('.city-roster-summary summary').click();
    await el('#city-roster-520').click();
    await el('[data-lineage-open]').click();
    const kin=key=>el('.kin-canvas [data-person-key="san14-candidate-'+key+'"]');
    const role=key=>kin(key).locator('small').innerText();
    async function center(id){
     await el('[data-kin-group=center][data-person-key="san14-candidate-'+id+'"]').waitFor();
    }
    async function huan(){
     const branch=el('[data-kin-branch]').filter({hasText:'環氏'});
     if(await branch.count())await branch.click();
     else await kin('0164').scrollIntoViewIfNeeded();
    }
    await center('0521');
    assert.equal(await tab('campaign').getAttribute('aria-pressed'),'true');
    assert.equal(await el('[data-person-key^="@"]').count(),0);
    for(const key of ['0816','0164','0750'])assert.equal(await role(key),key==='0816'?'正妻':'側室');
    assert.equal(await el('[data-kin-group=mates]').count(),3);
    assert.match(await el('.kin-record').innerText(),/開局已有/);
    await shot('tree');
    await huan();
    await shot('branch');
    await kin('0164').click();
    await center('0164');
    assert.equal(await role('0521'),'丈夫');
    await shot('mother');
    await el('[data-kin=back]').click();
    await center('0521');
    await tab('history').click();
    await el('.kin-canvas [data-person-key="@曹嵩"]').waitFor();
    assert.equal(await role('0164'),'側室');
    assert.equal(await role('0816'),'正妻');
    assert.match(await el('.kin-record').textContent(),/側室轉正妻/);
    await huan();
    await shot('history');
    await kin('0526').click();
    await center('0526');
    assert.equal(await role('0459'),'正妻');
    assert.equal(await role('0101'),'正妻');
    await shot('son');
    await tab('campaign').click();
    await center('0526');
    assert.equal(await kin('0101').count(),0);
    assert.equal(await role('0459'),'正妻');
    await shot('live-son');
    assert.equal(before,await book());
    assert.deepEqual(errors,[]);
    console.log(mode,'208-10',mobile?'full':'core','16 opening marriages, ranks, Huan, both trees, switching and unchanged campaign verified');
   }catch(e){
    console.error(errors,await el('#notice').textContent({timeout:600}).catch(()=>null));
    await shot('fail');throw e;
   }finally{await page.close();}
  }
 }finally{await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
