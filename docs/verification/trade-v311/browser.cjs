// Run from the repository root against a Pages build. All saves stay in memory.
const {chromium,expect}=require(require('node:path').resolve('tools/browser-tests/node_modules/@playwright/test'));
const {inflateSync}=require('node:zlib');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const site=process.argv[2];
(async()=>{
 const browser=await chromium.launch({channel:'chromium',headless:true});
 const page=await browser.newPage({viewport:{width:1400,height:930},locale:'zh-TW',serviceWorkers:'block',acceptDownloads:true,reducedMotion:'reduce'});
 const errors=[];
 const loc=s=>page.locator(s);
 const wait=()=>expect(loc('body')).not.toHaveClass(/\bbusy\b/,{timeout:120000});
 const save=async()=>{
  const downloaded=page.waitForEvent('download',{timeout:45000});
  await loc('#save').click();
  const file=await downloaded,buf=fs.readFileSync(await file.path());
  await file.delete();
  return {buf,state:JSON.parse(inflateSync(Buffer.from(JSON.parse(buf).deflate,'base64')))};
 };
 const restore=async buf=>{
  await loc('#load').click();
  await loc('#save-file').setInputFiles({name:'trade.tk2.json',mimeType:'application/json',buffer:buf});
  await expect(loc('#dialog')).toBeHidden({timeout:60000});
  await wait();
 };
 page.on('pageerror',e=>errors.push(e.message));
 page.on('response',r=>{if(r.status()>=400)errors.push([r.status(),new URL(r.url()).pathname]);});
 try{
  await page.goto(site,{waitUntil:'domcontentloaded',timeout:90000});
  await expect(loc('#begin')).toBeEnabled({timeout:180000});
  await loc('#game-loading-start').click();
  await loc('#scenario').selectOption('mainland208-10');
  await loc('#full-world').check();
  await expect(loc('#world-map .city-hit')).toHaveCount(189);
  await loc('#faction-search').fill('xyznoresult');
  await expect(loc('#faction-empty')).toBeVisible();
  await loc('#faction-search').press('Escape');
  await expect(loc('#faction-empty')).toBeHidden();
  await loc('input[name=faction][value=shu]').check();
  await loc('#begin').click();
  await expect(loc('#allocate')).toBeEnabled({timeout:90000});
  await wait();
  for(let i=0;i<20&&await loc('#event-dialog').isVisible();i++){
   const skip=loc('#event-dialog [data-event-skip]');
   await (await skip.count()?skip:loc('#event-dialog [data-event-next]')).click();
  }
  const initial=await save();
  assert.equal(initial.state.player,'shu');
  for(const item of ['grain','treasure']){
   await loc('#city-jump').selectOption('jiangxia');
   if(item==='grain'){
    await loc('#city-command-tab-warehouse').click();
    await loc('#city-trade').click();
   }else{
    await loc('#utility-menu > summary').click();
    await loc('#faction-diplomacy').click();
    await loc('#diplomacy-action').selectOption('trade');
   }
   await expect(loc('#diplomacy-target')).toHaveValue('wu');
   await loc('#diplomacy-deal').selectOption('buy-'+item);
   await loc('#dialog-language').selectOption(item==='grain'?'zh-Hant':'ja');
   await loc('#diplomacy-market').selectOption('chaisang');
   const lots=loc('#diplomacy-lots'),submit=loc('#diplomacy-submit');
   await lots.fill('0');
   await expect(submit).toBeDisabled();
   await lots.fill('1');
   await expect(submit).toBeEnabled();
   const quote=await loc('#trade-total').innerText();
   const price=quote.split('／').at(-1).trim();
   const cost=Number(price.replace(/[^0-9]/g,''));
   assert.ok(cost>0,quote);
   if(item==='treasure'){
    await page.setViewportSize({width:390,height:844});
    assert.ok(await loc('#dialog').evaluate(el=>el.scrollWidth<=el.clientWidth+1));
   }
   if(process.env.TRADE_SHOT)await loc('#dialog').screenshot({path:process.env.TRADE_SHOT+'-'+item+'.png'});
   await submit.click();
   await expect(loc('#order-confirm-message')).toContainText(String(cost));
   await loc('#order-confirm-cancel').click();
   await expect(submit).toBeEnabled();
   await submit.click();
   await loc('#order-confirm-accept').click();
   await expect(loc('[data-diplomacy-dialog] [role=status]').filter({hasText:/成交|成立/})).toBeVisible({timeout:60000});
   await wait();
   await page.keyboard.press('Escape');
   await page.setViewportSize({width:1400,height:930});
   const result=await save();
   const stock=(s,id)=>item==='grain'?s.cities[id].grain:s.extension.treasury.cities[id].treasure;
   const change=item==='grain'?1000:1;
   for(const [id,sign] of [['jiangxia',1],['chaisang',-1]]){
    assert.equal(result.state.cities[id].gold,initial.state.cities[id].gold-sign*cost);
    assert.equal(stock(result.state,id),stock(initial.state,id)+sign*change);
   }
   assert.equal(result.state.extension.command_books.factions.shu.used-initial.state.extension.command_books.factions.shu.used,1);
   await restore(result.buf);
   assert.equal(stock((await save()).state,'jiangxia'),stock(result.state,'jiangxia'));
   console.log(JSON.stringify({item,quote,cost,change,cancelThenConfirm:true,reload:true}));
   if(item==='grain'){
    await restore(initial.buf);
    await expect(loc('#city-jump')).toBeVisible();
   }
  }
  assert.deepEqual(errors,[]);
 }catch(e){
  console.error(errors,await loc('#notice').textContent(),(await loc('#dialog').innerText({timeout:2000}).catch(()=>'' )).slice(0,220));
  if(process.env.TRADE_SHOT)await page.screenshot({path:process.env.TRADE_SHOT+'-error.png'});
  throw e;
 }finally{await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1});
