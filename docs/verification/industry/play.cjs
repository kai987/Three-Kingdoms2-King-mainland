const {chromium}=require('../../../tools/browser-tests/node_modules/playwright');
const assert=require('node:assert/strict');
(async()=>{
const browser=await chromium.launch({headless:true});
const page=await browser.newPage({viewport:{width:1400,height:940}});
const errors=[];page.on('pageerror',e=>errors.push(e.message)); page.on('dialog',d=>d.accept());
page.on('response',r=>{if(r.status()>=400)console.log(r.status(),r.url().slice(-90))});
page.setDefaultTimeout(12000);
const click=async k=>page.locator(k).click();
const shot=async k=>page.screenshot({path:'build/industry/'+k+'.png'});
try{
require('node:fs').mkdirSync('build/industry',{recursive:true});
await page.goto(process.env.ECON_URL||'http://127.0.0.1:8773/');
await page.locator('#game-loading-start').click({timeout:45000});
await page.locator('#scenario').selectOption('mainland208-10');
await page.locator('input[name=faction][value=shu]').check();
await page.locator('#farm-mode').evaluate(el=>{for(let p=el;p;p=p.parentElement)if(p.tagName==='DETAILS')p.open=true});
await page.locator('#farm-mode').selectOption('11');
await click('#begin');
await page.waitForFunction(()=>!!view.game?.extension?.agriculture?.freight);
console.log('started',await page.evaluate(()=>[view.game.player,view.game.phase,view.revision]));
await page.waitForTimeout(650);
for (let i=0;i<10;i++){
 const skip=page.locator('#event-dialog [data-event-skip]');
 if(await skip.isVisible())await skip.click(); else if(await page.locator('#event-dialog').isVisible())await page.keyboard.press('Escape');
 await page.waitForTimeout(100)
}
for(let i=0;i<6;i++){if(await page.locator('#dialog[open]').count())await page.keyboard.press('Escape');await page.waitForTimeout(90)}
await page.locator('#city-jump').selectOption('jiangxia');
await click('#strategy-open');
await click('[data-tab=industry]');
await shot('industry');
await click('[data-order=upgrade]');
await click('#order-confirm-accept');
await page.waitForFunction(()=>view.game.extension.strategy_council.industry.towns.jiangxia.level===1);
await click('[data-tab=exchange]');
await page.locator('#strategy [name=good]').selectOption('timber');
await click('[data-inquire]');
await page.locator('[data-terms]').waitFor();
console.log('quote',await page.locator('[data-terms]').innerText());
await shot('exchange');
await click('[data-order=shipOrder]');
console.log('confirm',await page.locator('#order-confirm-dialog').innerText());
await click('#order-confirm-accept');
await page.waitForFunction(()=>view.game.extension.strategy_council.industry.orders.length===1);
await click('[data-tab=navy]');
await shot('shipyards');
await page.locator('#dialog-language').selectOption('ja');
await page.setViewportSize({width:390,height:844});
for (const tab of ['exchange','industry','navy']){
 await click('[data-tab='+tab+']');
 const size=await page.locator('#strategy').evaluate(e=>[e.clientWidth,e.scrollWidth]);
 console.log(tab,size);
 await shot(tab+'-ja');
 assert.ok(size[1]<=size[0]+1);
}
assert.deepEqual(errors,[]);
}catch(e){
 console.log(errors,e,await page.locator('#dialog').innerText().catch(()=>''));await shot('error');process.exitCode=1;
}finally{await browser.close()}
})();
