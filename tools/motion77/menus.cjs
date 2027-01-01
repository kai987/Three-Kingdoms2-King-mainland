// Run against an isolated static game build. No private save or external login.
'use strict';
const {chromium}=require('../browser-tests/node_modules/playwright');
const fs=require('node:fs'),assert=require('node:assert/strict');
const [out,port]=process.argv.slice(2);
assert.match(port,/^\d+$/);
async function run(browser,mobile){
 const width=mobile?390:1440;
 const page=await browser.newPage({viewport:{width,height:mobile?844:920},deviceScaleFactor:mobile?2:1,
  hasTouch:mobile,isMobile:mobile,reducedMotion:'reduce'});
 const el=s=>page.locator(s),errors=[],result={width,errors};
 page.on('pageerror',e=>errors.push(e.message));
 page.setDefaultTimeout(25000);
 await page.addInitScript(l=>localStorage.setItem('three-kingdoms-language',l),mobile?'ja':'zh-Hant');
 try{
  await page.goto('http://127.0.0.1:'+port+'/#court');
  await el('#game-loading-start:enabled').click({timeout:90000});
  await el('#scenario').waitFor();
  if(await el('#cancel-setup').isVisible())await el('#cancel-setup').click();
  else await page.keyboard.press('Escape');
  result.cursors=await page.evaluate(async()=>{
   const cursor=el=>getComputedStyle(el).cursor;
   const stats={normal:cursor(document.body),action:cursor(document.querySelector('#scenario'))};
   if(matchMedia('(hover:hover) and (pointer:fine)').matches){
    const row=document.createElement('aside');
    row.id='cursor-review';
    row.style.cssText='position:fixed;top:0;left:0;z-index:50000;display:flex';
    for(const fill of ['#0b2924','#fbe8c1'])for(const style of Object.values(stats)){
     const image=new Image();
     image.src=style.match(/^url\("([^"]+)"\)/)?.[1]||'';
     image.style.cssText='padding:10px;background:'+fill;
     await image.decode();
     if(image.naturalWidth!==32||image.naturalHeight!==32)throw Error('Cursor dimensions');
     row.append(image);
    }
    document.body.append(row);
   }
   return Object.values(stats).map(x=>x.replace(/url\(.*\)/,'image'));
  });
  if(!mobile){
   assert.deepEqual(result.cursors,['image 2 2, auto','image 2 2, pointer']);
   await el('#cursor-review').screenshot({path:out+'/cursors.png'});
   await el('#cursor-review').evaluate(el=>el.remove());
  }else assert(!result.cursors.join().includes('image'));
  await page.addLocatorHandler(el('#event-dialog[open]'),async()=>{
   await page.evaluate(()=>(document.querySelector('#event-dialog [data-event-skip]')||document.querySelector('#event-dialog[open] [data-event-next]'))?.click());
  },{noWaitAfter:true});
  assert(await page.evaluate(async()=>command('new',{...newCampaignRules(true),scenario:'mainland208-10',faction:'wei',seed:2026})));
  await page.evaluate(()=>{setupPreview=null;if(dialog.open)dialog.close();selectedCity='xihe';render();});
  const ready=()=>el('#realm-office tbody tr').first().waitFor();
  const revision=()=>page.evaluate(()=>view.revision);
  await el('#realm-open').click();await ready();
  await el('#realm-office tr[data-city=jingzhao] [data-select]').first().click();
  await el('[data-go=move]').click();
  const before=await revision();
  await el('#confirm-transfer').click();
  await el('#order-confirm-cancel').click();
  await el('#confirm-transfer').waitFor();
  assert.equal(await revision(),before);
  await el('#confirm-transfer').click();
  await el('#order-confirm-accept').click();await ready();
  assert.equal(await revision(),before+1);
  result.selected=await el('#realm-office tr[aria-selected=true]').getAttribute('data-city');
  await el('#realm-office [data-table=candidates]').click();
  await el('[data-go=hire]').click();
  await el('#confirm-officer').click();
  await el('#order-confirm-accept').click();await ready();
  assert.equal(await revision(),before+2);
  assert.equal(await el('#realm-office [data-table=candidates]').getAttribute('aria-pressed'),'true');
  result.orders=2;
  await el('#dialog .dialog-actions [data-cancel]').click();
  await el('#strategy-open').click();
  await el('#strategy [data-group=history]').click();
  await el('#strategy [data-jump=diplomacy]').first().click();
  // Changing a target renders a new footer in this submenu.
  await el('#diplomacy-target').selectOption({index:1});
  await el('#dialog .dialog-actions [data-cancel]').click();
  await el('#strategy [data-group=history][aria-pressed=true]').waitFor();
  result.council=true;
  await el('#dialog .dialog-actions [data-cancel]').click();
  await el('#dialog').waitFor({state:'hidden'});
  assert.equal(await revision(),before+2);
  assert.deepEqual(errors,[]);
  console.log(JSON.stringify(result));return result;
 }catch(e){
  await page.screenshot({path:out+'/debug-'+width+'.png'});
  console.error(errors,await page.evaluate(()=>[document.querySelector('#notice')?.textContent,document.querySelector('#dialog-title')?.textContent]));
  throw e;
 }finally{await page.close();}
}
(async()=>{
 const browser=await chromium.launch({channel:'chromium'});
 try{fs.writeFileSync(out+'/menus.json',JSON.stringify([await run(browser,false),await run(browser,true)])+'\n');}
 finally{await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
