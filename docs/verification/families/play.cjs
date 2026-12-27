const {chromium}=require('../../../tools/browser-tests/node_modules/playwright');
const assert=require('node:assert/strict');
(async()=>{
const browser=await chromium.launch({headless:true});
const page=await browser.newPage({viewport:{width:1400,height:940}});
page.on('pageerror',e=>console.error('pageerror',e.message)); page.on('dialog',d=>d.accept());
page.on('response',r=>{if(r.status()>=400)console.log(r.status(),r.url().slice(-90))});
page.setDefaultTimeout(30000);
const click=async k=>page.locator(k).click();
const shot=async k=>page.screenshot({path:'build/family/'+k+'.png'});
try{
require('node:fs').mkdirSync('build/family',{recursive:true});
await page.goto(process.env.FAMILY_URL||'http://127.0.0.1:8770/');
await page.locator('#game-loading-start').click({timeout:45000});
await page.locator('#scenario').selectOption('mainland208-10');
await page.locator('input[name=faction][value=shu]').check();
await page.locator('#family-mode').evaluate(el=>{for(let p=el;p;p=p.parentElement)if(p.tagName==='DETAILS')p.open=true});
await page.locator('#family-mode').selectOption('on');
await click('#begin');
await page.waitForFunction(()=>!!view.game?.extension?.households);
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
await click('[data-tab=family]');
console.log((await page.locator('#strategy').innerText()).slice(0,220));
await page.locator('[name=first]').selectOption('439');
await page.locator('[name=second]').selectOption('248');
await page.waitForTimeout(400);await shot('match');
await click('[data-order=marry]');
console.log('confirm',await page.locator('#order-confirm-dialog').innerText()); await click('#order-confirm-accept');
await page.waitForTimeout(900);console.log('check',await page.evaluate(()=>[view.revision,view.game.extension.households.couples.length,document.querySelector('dialog[open]')?.id,document.querySelector('#notice')?.innerText]));
await page.waitForFunction(()=>view.game.extension.households.couples.length===1);
await page.locator('#strategy details summary').first().waitFor();
console.log('married', await page.locator('#strategy details summary').first().innerText());
await click('[data-tab=delegate]');
await shot('delegate');
await click('[data-order=all]');
await page.waitForFunction(()=>view.game.extension.strategy_council?.development?.shu);
await page.waitForTimeout(350);
await click('[data-tab=family]');
await page.setViewportSize({width:390,height:844}); await page.waitForTimeout(300); await shot('small');
const rect=await page.locator('#strategy').evaluate(el=>[el.clientWidth,el.scrollWidth,el.innerText.slice(0,74)]);console.log('mobile',rect);assert(rect[1]<=rect[0]+2)
await page.setViewportSize({width:1400,height:940});await page.keyboard.press('Escape');
await click('#court-diplomacy');await click('#diplomacy-marriage');
await page.locator('[name=method]').waitFor();assert.equal(await page.locator('[name=method]').inputValue(),'treaty');
console.log('diplomacy ok');
await page.locator('#dialog-language').selectOption('ja');
await page.waitForTimeout(500);
console.log('ja', (await page.locator('#strategy').innerText()).slice(0,155));
await shot('ja');
for(let n=1;n<=96;n++){
 const key='kin-'+String(n).padStart(2,'0');
 const path=await page.evaluate(k=>window.GamePortraits.civilAsset(k).path,key);
 const res=await page.request.get(new URL(path,page.url()).href);
 assert.equal(res.status(),200);
 assert.equal(res.headers()['content-type'],'image/webp');
}
console.log('96 static portraits ok');
}catch(e){console.error(e.message.slice(0,380),await page.evaluate(()=>document.body.innerText.slice(-410)));await shot('error');process.exitCode=1}
finally{await browser.close()}
})()
