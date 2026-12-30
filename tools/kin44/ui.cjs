// Local-only regression with a caller-supplied save. Never publish the save.
'use strict';
const fs=require('node:fs'),assert=require('node:assert/strict'),crypto=require('node:crypto');
const {chromium}=require('../browser-tests/node_modules/playwright');
const [save,phase='after',port='18944']=process.argv.slice(2);
const plan=require('../../docs/verification/kin44/plan.json');
assert.equal(crypto.createHash('sha256').update(fs.readFileSync(save)).digest('hex'),plan.save.sha256);
const out='build/kin44/'+phase;
fs.mkdirSync(out,{recursive:true});
const results=[];
async function run(browser,skin,width,height){
 const page=await browser.newPage({viewport:{width,height},reducedMotion:'reduce'});
 const errors=[];
 page.setDefaultTimeout(25000);
 page.on('pageerror',e=>errors.push(e.message));
 const el=s=>page.locator(s);
 const shot=id=>page.screenshot({path:out+'/'+skin+'-'+id+'.jpg',quality:92});
 const close=async()=>{await page.evaluate(()=>document.querySelector('#dialog').close());};
 const report={skin,width,errors};
 results.push(report);
 try{
  if(phase==='before'){
   for(const file of ['app.js','style.css','i18n.js','strategy.js','portraits.js','lineage.js']){
    const body=require('node:child_process').execFileSync('git',['show',plan.base+':game/'+file],{maxBuffer:4*1024*1024});
    await page.route(url=>url.pathname==='/'+file,r=>r.fulfill({body,contentType:file.endsWith('.css')?'text/css':'text/javascript'}));
   }
  }
  await page.addInitScript(()=>localStorage.setItem('three-kingdoms-language','ja'));
  await page.goto('http://127.0.0.1:'+port+'/#'+skin);
  await el('#game-loading-start:enabled').click({timeout:90000});
  await el('#scenario').waitFor({timeout:65000});
  if(await el('#cancel-setup').isVisible())await el('#cancel-setup').click();
  else await page.keyboard.press('Escape');
  await el('#load').click();
  await el('#save-file').setInputFiles(save);
  await el('#save-file').waitFor({state:'hidden',timeout:65000});
  await el('#city-jump').waitFor();
  await page.waitForFunction(()=>!busy&&view?.game?.turn===159&&!dialog.open);
  await page.evaluate(()=>showCityInformation('fufeng'));
  const list=el('#dialog .roster-scroll');
  await list.waitFor();await list.scrollIntoViewIfNeeded();
  report.roster=await list.evaluate(async node=>{
   await document.fonts.ready;
   const h=node.querySelector('th'),b=node.querySelector('.city-information-officer');
   node.scrollTop=Math.floor(b.offsetHeight*.68);
   await new Promise(requestAnimationFrame);
   const a=h.getBoundingClientRect(),c=b.getBoundingClientRect();
   const x=Math.max(c.left,a.left)+12,y=Math.max(c.top,a.top)+10;
   return {scroll:node.scrollTop,overlap:y<Math.min(a.bottom,c.bottom),top:document.elementFromPoint(x,y)?.closest('button,th')?.tagName};
  });
  await shot('roster');await close();
  await page.evaluate(()=>showLibrary({filter:'uncommissioned'}));
  await el('#library-results [data-library-sort=status]').click();
  const status=()=>el('#library-results tbody tr td:last-child').allTextContents();
  const statusReport=async()=>{const rows=await status();return {rows:rows.length,literal:rows.filter(x=>x.includes('<')).length,first:rows[0]?.slice(0,35)}};
  report.ja=await statusReport();
  await shot('status');
  await el('#dialog-language').selectOption('zh-Hant');
  report.zh=await statusReport();
  await el('#dialog-language').selectOption('ja');
  await close();
  await page.evaluate(()=>showPerson(951));
  await el('[data-lineage-open]').click();
  const names=()=>page.evaluate(()=>['clerk-000394','clerk-000490'].map(k=>document.querySelector('.kin-canvas [data-person-key="'+k+'"] strong')?.textContent));
  await el('.kin-canvas [data-person-key="clerk-000394"]').waitFor();
  report.namesJa=await names();await shot('lineage');
  await el('#dialog-language').selectOption('zh-Hant');
  report.namesZh=await names();
  await el('#dialog-language').selectOption('ja');
  await el('.kin-canvas [data-person-key="clerk-000394"]').click();
  report.focus=await el('#dialog-title').innerText();
  await el('[data-kin-info]').click();
  report.detail=await el('#dialog-title').innerText();
  await el('#dialog-language').selectOption('zh-Hant');
  report.detailZh=await el('#dialog-title').innerText();
  await el('#dialog-language').selectOption('ja');
  await close();
  await page.evaluate(()=>openCouncilAt('fufeng','family',true));
  await el('.family-arrange').waitFor();
  report.escort=await el('[data-family-away]').allTextContents();
  report.first=await el('.family-arrange [name=first]').evaluate(s=>[...s.options].some(o=>o.value==='765'));
  if(phase!=='before'){
   assert.ok(report.roster.scroll>0&&report.roster.overlap&&report.roster.top==='TH');
   for(const r of [report.ja,report.zh])assert.ok(r.rows&&r.literal===0);
   assert.match(report.ja.first,/未仕官/);assert.match(report.zh.first,/未入仕/);
   assert.deepEqual(report.namesJa,['劉徳英','劉建恭']);assert.deepEqual(report.namesZh,['劉德英','劉建恭']);
   assert.match(report.focus,/劉徳英/);assert.match(report.detail,/劉徳英/);assert.match(report.detailZh,/劉德英/);
   assert.match(report.escort.join(''),/馬岱/);assert.equal(report.first,false);
   assert.deepEqual(errors,[]);
  }
 } catch(e){await shot('fail');throw e}
 finally{console.log(JSON.stringify(report));await page.close()}
}
(async()=>{
 const browser=await chromium.launch({channel:'chromium',headless:true});
 try{await run(browser,'court',1440,900);await run(browser,'oil',390,844)}
 finally{fs.writeFileSync(out+'/report.json',JSON.stringify(results,null,2)+'\n');await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
