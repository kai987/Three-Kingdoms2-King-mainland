'use strict';
const revealCouncilTab=require('../../tests/council_navigation.cjs');
const {chromium}=require('../browser-tests/node_modules/playwright');
const fs=require('node:fs'),assert=require('node:assert/strict');
const root='build/ages25',child=fs.readFileSync(root+'/child.txt','utf8');
const plan=JSON.parse(fs.readFileSync('docs/verification/family-ages/plan.json'));
async function test(browser,locale){
 const page=await browser.newPage({viewport:{width:1280,height:860},reducedMotion:'reduce'});
 const el=s=>page.locator(s),result={locale,errors:[]};
 page.setDefaultTimeout(20000);
 page.on('pageerror',e=>result.errors.push(e.message));
 try{
  await page.addInitScript(l=>localStorage.setItem('three-kingdoms-language',l),locale);
  await page.goto('http://127.0.0.1:8976/');
  await el('#game-loading-start:enabled').click({timeout:135000});
  await el('#scenario').waitFor({timeout:70000});
  if(await el('#cancel-setup').isVisible())await el('#cancel-setup').click();
  else await page.keyboard.press('Escape');
  await el('#load').click();
  await el('#save-file').setInputFiles(root+'/family.json');
  await el('#save-file').waitFor({state:'hidden',timeout:50000});
  await el('#city-jump').selectOption('wei');
  await el('.city-roster-summary summary').click();
  result.ruler=await el('#city-roster-520 [data-person-age]').innerText();
  assert.equal(result.ruler,locale==='ja'?'53歳':'53歲');
  await el('#city-roster-520').click();
  assert.equal(await el('[data-officer-profile] [data-person-age]').innerText(),result.ruler);
  assert.doesNotMatch(await el('#dialog').innerText(),/220年|壽命|寿命/);
  await page.keyboard.press('Escape');
  await el('#strategy-open').click();
  await revealCouncilTab(el('#strategy [data-tab=family]'));
  await el('#strategy [data-tab=family]').click();
  const field=k=>el('#strategy [name='+k+']');
  await field('union').waitFor();
  result.families=await el('[data-family]').allInnerTexts();
  assert.match(result.families[0],/13(歳|歲)/);
  assert.equal(result.families[0].match(/2(胞胎|つ子)/g)?.length,2);
  assert.doesNotMatch(result.families[0],/\/4/);
  await field('union').selectOption('secondary');
  await field('first').selectOption('520');
  assert.equal(await field('second').locator('option[value="'+child+'"]').count(),0);
  result.role=await field('first').locator('option:checked').innerText();
  assert.match(result.role,/0\/8/);
  await field('union').selectOption('primary');
  await field('first').selectOption(child);
  await field('method').selectOption('seek');
  result.preview=await el('[data-family-preview]').innerText();
  assert.match(result.preview,/13(歳|歲)/);
  assert.equal(await el('[data-family-preview] img').count(),1);
  await el('[data-order=marry]').click();
  result.confirm=await el('#order-confirm-message').innerText();
  assert.doesNotMatch(result.confirm,/clerk-/);
  assert.match(result.confirm,/120/);
  assert.ok(result.confirm.includes(result.preview.split(' · ')[0]));
  await el('#order-confirm-accept').click();
  await el('[data-family]').nth(1).waitFor({timeout:45000});
  await field('union').selectOption('secondary');
  await field('first').selectOption('520');
  await field('method').selectOption('internal');
  await field('second').selectOption('321');
  await el('[data-order=marry]').click();
  result.secondary=await el('#order-confirm-message').innerText();
  assert.match(result.secondary,/納妾|側室/);
  assert.match(result.secondary,/40/);
  await el('#order-confirm-accept').click();
  await el('[data-family]').nth(2).waitFor({timeout:45000});
  result.after=await el('[data-family] summary').allInnerTexts();
  assert.match(result.after[2],/側室/);
  await page.setViewportSize({width:1024,height:720});
  result.overflow=await el('#dialog').evaluate(e=>e.scrollWidth-e.clientWidth);
  assert.ok(result.overflow<=1);
  await page.keyboard.press('Escape');
  await el('#city-jump').selectOption('shanyang');
  await el('#city-command-tab-city').click();
  await el('#civil-staff').click();
  result.clerk=await el('.civil-staff-card [data-person-age]').first().innerText();
  assert.ok(parseInt(result.clerk)>=15&&parseInt(result.clerk)<=20);
  await page.keyboard.press('Escape');
  if(!await el('#library').isVisible())await el('#utility-menu summary').click();
  await el('#library').click();
  await el('#library-search').fill('曹操');
  const row=el('[data-person="520"]').locator('xpath=ancestor::tr');
  result.library=await row.innerText();
  assert.match(result.library,/155.*220/s);
  assert.deepEqual(result.errors,[]);
  console.log(locale,'ok');
 }catch(e){
  result.failure=e.message;console.error(locale,e.stack,await el('dialog[open]').allInnerTexts().then(s=>s.join(' ').slice(-240)));
  process.exitCode=1;await page.screenshot({path:root+'/'+locale+'-failure.jpg'});
 }finally{
  fs.writeFileSync(root+'/'+locale+'.json',JSON.stringify(result,null,2)+'\n');await page.close();
 }
}
(async()=>{
 const browser=await chromium.launch({channel:'chromium',headless:true});
 try{for(const locale of plan.languages)await test(browser,locale);}
 finally{await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1});
