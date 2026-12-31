// Read the supplied save on a dedicated local test server. Do not place any order.
'use strict';
const {chromium}=require('../browser-tests/node_modules/playwright');
const assert=require('node:assert/strict'),fs=require('node:fs'),crypto=require('node:crypto');
const [file,port='18945']=process.argv.slice(2);
const plan=require('../../docs/verification/kin44/sun-plan.json');
assert.equal(crypto.createHash('sha256').update(fs.readFileSync(file)).digest('hex'),plan.save.sha256);
(async()=>{
 const browser=await chromium.launch({channel:'chromium',headless:true});
 try{
  const page=await browser.newPage({viewport:{width:1440,height:900},reducedMotion:'reduce'});
  const errors=[];
  page.on('pageerror',e=>errors.push(e.message));
  const el=s=>page.locator(s);
  await page.addInitScript(()=>localStorage.setItem('three-kingdoms-language','ja'));
  await page.goto('http://127.0.0.1:'+port+'/#court');
  await el('#game-loading-start:enabled').click({timeout:90000});
  await el('#scenario').waitFor({timeout:65000});
  if(await el('#cancel-setup').isVisible())await el('#cancel-setup').click();
  else await page.keyboard.press('Escape');
  await el('#load').click();
  await el('#save-file').setInputFiles(file);
  await page.waitForFunction(()=>!busy&&view?.game?.turn===237&&!dialog.open);
  await page.evaluate(()=>openCouncilAt('qiao','family',true));
  await el('.family-arrange').waitFor();
  const field=n=>el('.family-arrange [name='+n+']');
  for(const [name,value] of Object.entries({union:'secondary',method:'treaty',first:'951',second:'564','offer-direction':'receive'})){
   await field(name).selectOption(value);
  }
  const selected=n=>field(n).evaluate(s=>s.selectedOptions[0].textContent);
  const result={first:await selected('first'),second:await selected('second'),
   mode:await selected('offer-direction'),score:await el('.family-arrange [data-score]').innerText(),
   enabled:await el('.family-arrange [data-order=marry]').isEnabled(),errors};
  assert.match(result.first,/劉備/);
  assert.match(result.second,/孫尚香/);
  assert.match(result.score,/100%/);
  assert.ok(result.enabled);
  await page.evaluate(()=>document.querySelector('#dialog').close());
  await page.evaluate(()=>diplomacyInterface().open());
  await el('#diplomacy-target').selectOption('wu');
  await el('#diplomacy-city').selectOption('qiao');
  await el('#diplomacy-action').selectOption('bargain');
  await el('#deal-pact').selectOption('marriage');
  await el('#deal-first').selectOption('951');
  await el('#deal-second').selectOption('564');
  result.exchange=await el('#deal-second').evaluate(s=>s.selectedOptions[0].textContent);
  assert.match(result.exchange,/孫尚香/);
  assert.deepEqual(errors,[]);
  console.log(JSON.stringify(result,null,2));
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
