const {chromium}=require('../../../tools/browser-tests/node_modules/playwright');
const assert=require('node:assert/strict');
(async()=>{
const browser=await chromium.launch({headless:true});
const page=await browser.newPage({viewport:{width:1400,height:940}});
const errors=[];page.on('pageerror',e=>errors.push(e.message)); page.on('dialog',d=>d.accept());
page.on('response',r=>{if(r.status()>=400)console.log(r.status(),r.url().slice(-90))});
page.setDefaultTimeout(30000);
const click=async k=>page.locator(k).click();
const shot=async k=>page.screenshot({path:'build/econ/'+k+'.png'});
try{
require('node:fs').mkdirSync('build/econ',{recursive:true});
await page.goto(process.env.ECON_URL||'http://127.0.0.1:8772/');
await page.locator('#game-loading-start').click({timeout:45000});
await page.locator('#scenario').selectOption('mainland208-10');
await page.locator('input[name=faction][value=shu]').check();
await page.locator('#farm-mode').evaluate(el=>{for(let p=el;p;p=p.parentElement)if(p.tagName==='DETAILS')p.open=true});
await page.locator('#farm-mode').selectOption('6');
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
await click('[data-tab=specialists]');
await click('[data-order=recommend]');
await shot('offices');
console.log('recommend',await page.locator('[data-suggestion]').innerText());
await click('[data-order=save]');
await page.waitForFunction(()=>view.game.extension.domestic.factions.shu.specialists?.farm!=null);
await page.locator('[data-tab=specialists]').waitFor();
await page.keyboard.press('Escape');
await click('#city-command-tab-city');
await click('#city-development');
await click('#cattle-market summary');
await page.locator('#cattle-sort').selectOption('fast');
await page.locator('#cattle-sort').selectOption('cheap');
await page.locator('#cattle-buy').scrollIntoViewIfNeeded();
console.log('quote',await page.locator('#cattle-route').innerText());
assert.match(await page.locator('#cattle-route').innerText(),/23 日.*37/);
await click('#cattle-excluded summary');
assert.match(await page.locator('#cattle-excluded').innerText(),/南郡.*未獲通行許可/);
console.log('blocked',await page.locator('#cattle-excluded').innerText());
await shot('quote');
await click('#cattle-buy');
console.log('confirmation',await page.locator('#order-confirm-dialog').innerText());
await click('#order-confirm-accept');
await page.waitForFunction(()=>view.game.extension.agriculture.freight.contracts.length===1);
await page.waitForTimeout(500);
for(let i=0;i<4;i++){if(await page.locator('#dialog[open]').count())await page.keyboard.press('Escape');await page.waitForTimeout(150)}
await click('#strategy-open');
await click('[data-tab=freight]');
console.log('ledger',await page.locator('#strategy section').innerText());
assert.match(await page.locator('#strategy section').innerText(),/在途.*3 旬/);
await shot('ledger');
await page.locator('#dialog-language').selectOption('ja');
await page.setViewportSize({width:390,height:844});
await page.waitForTimeout(300);
for (const tab of ['freight','specialists']){
 await click('[data-tab='+tab+']');
 const size=await page.locator('#strategy').evaluate(e=>[e.clientWidth,e.scrollWidth]);
 console.log(tab,size);
 await shot(tab+'-ja');
 assert(size[1]<=size[0]+1);
}
assert.deepEqual(errors,[]);console.log('ok');
}catch(e){console.error(e.message.slice(0,350),await page.evaluate(()=>document.body.innerText.slice(-250)));await shot('error');process.exitCode=1}
finally{await browser.close()}
})();
