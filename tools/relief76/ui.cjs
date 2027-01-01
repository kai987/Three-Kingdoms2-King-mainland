'use strict';
const {chromium}=require('../browser-tests/node_modules/playwright');
const fs=require('node:fs'),assert=require('node:assert/strict');
const [port,source,mode='normal',widthText='1440']=process.argv.slice(2);
const width=Number(widthText),height=width<650?844:960;
async function run(page){
 const errors=[];
 page.on('pageerror',e=>errors.push(e.message));
 page.setDefaultTimeout(18000);
 const el=q=>page.locator(q);
 await page.addInitScript(({mode,locale})=>{
  localStorage.setItem('three-kingdoms-language',locale);
  window.testAI={sent:0,failed:0};
  const fault=JSON.stringify({error:'AI test failure'});
  const isAI=m=>m?.path==='/api/command'&&JSON.parse(m.body).kind==='ai';
  window.Worker=class extends Worker{
   postMessage(m,...args){
    if(isAI(m)){
     if(mode==='before'&&!testAI.failed){
      testAI.failed++;queueMicrotask(()=>this.dispatchEvent(new MessageEvent('message',{data:{type:'response',status:500,id:m.id,body:fault}})));
      return;
     }
     testAI.sent++;
     if(mode==='after'&&!testAI.failed){
      const block=e=>{
       if(e.data?.type!=='response'||e.data.id!==m.id||e.data.status!==200)return;
       testAI.failed++;e.stopImmediatePropagation();this.removeEventListener('message',block,true);
       this.dispatchEvent(new MessageEvent('message',{data:{type:'response',status:500,id:m.id,body:fault}}));
      };
      this.addEventListener('message',block,true);
     }
    }
    return super.postMessage(m,...args);
   }
  };
  const original=window.fetch;
  window.fetch=async(path,s)=>{
   if(typeof GameBrowserEngine==='undefined'&&isAI({path,body:s?.body})){
    if(mode==='before'&&!testAI.failed){testAI.failed++;return new Response(fault,{status:500});}
    testAI.sent++;
    const r=await original(path,s);
    if(r.ok&&mode==='after'&&!testAI.failed){testAI.failed++;return new Response(fault,{status:500});}
    return r;
   }
   return original(path,s);
  };
 },{mode,locale:width<650?'zh-Hant':'ja'});
 await page.goto('http://127.0.0.1:'+port+'/#court');
 await el('#game-loading-start:enabled').click({timeout:90000});
 await el('#scenario').waitFor();
 if(await el('#cancel-setup').isVisible())await el('#cancel-setup').click();
 else await page.keyboard.press('Escape');
 assert(await page.evaluate(async raw=>{setupPreview=null;if(dialog.open)dialog.close();return loadSave(raw);},fs.readFileSync(source,'utf8')));
 const idle=async()=>page.waitForFunction(()=>!busy,null,{timeout:90000});
 const dismiss=async()=>{
  const events=el('#event-dialog');
  await events.waitFor({timeout:1600}).catch(()=>{});
  if(await events.isVisible()){
   const skip=events.locator('[data-event-skip]');
   await (await skip.count()?skip:events.locator('[data-event-next]')).click();
   await events.waitFor({state:'hidden'});
  }
 };
 const state=()=>page.evaluate(()=>[view.game.turn,view.game.phase,view.game.completed_ai_turns.filter(t=>t===55).length]);
 if(mode==='budget'){
  await el('#disaster-advice').click();
  const all=el('[data-advice-all]'),apply=el('[data-advice-apply]'),boxes=el('[data-advice-pick]');
  const rev=await page.evaluate(()=>view.revision);
  await all.click();
  assert.equal(await boxes.count(),6);
  assert(await apply.isDisabled());
  assert.match(await el('.advice-total').innerText(),/6\/4/);
  await all.click();
  assert.equal(await el('[data-advice-pick]:checked').count(),0);
  await boxes.nth(0).check();await boxes.nth(1).check();
  await apply.click();await el('#order-confirm-accept').click();await idle();
  assert.deepEqual(await page.evaluate(()=>[view.revision,GameCommandBooks.row(view).remaining]),[rev+1,2]);
  assert.deepEqual(errors,[]);
  console.log('6 proposals, 4 books: all blocked, clear, spend 2, revision +1');
  return;
 }
 if(mode!=='copy'){
  assert.deepEqual(await state(),[55,'ai',0]);
  await el('#run-ai').click();await idle();
  const r=await page.evaluate(()=>[typeof GameBrowserEngine!=='undefined',testAI.sent,testAI.failed]);
  assert.equal(r[1],1);assert.equal(r[2],mode==='normal'?0:1);
  console.log(r[0]?'Worker':'HTTP',mode,width,'AI executions',r[1],'errors injected',r[2]);
 }
 assert.deepEqual(await state(),[56,'arrivals',1]);
 await dismiss();await el('#process-arrivals').click();await idle();await dismiss();
 assert.deepEqual(await state(),[56,'city',1]);
 const budget=()=>page.evaluate(()=>[view.revision,GameCommandBooks.row(view).remaining]);
 const before=await budget();
 assert.equal(before[1],35);
 await el('#disaster-advice').click();
 const check=el('[data-advice-pick]'),all=el('[data-advice-all]'),apply=el('[data-advice-apply]');
 assert.equal(await check.count(),6);
 assert(await apply.isDisabled());
 await all.click();
 const count=()=>el('[data-advice-pick]:checked').count();
 assert.equal(await count(),6);
 assert.equal(await all.innerText(),width<650?'取消全選':'全解除');
 await all.click();assert.equal(await count(),0);
 await check.first().check();assert.equal(await count(),1);
 await all.click();assert.equal(await count(),6);
 assert(await page.evaluate(()=>{
  const rect=s=>document.querySelector(s).getBoundingClientRect(),d=document.querySelector('#dialog');
  const box=rect('[data-advice-pick]'),li=rect('.disaster-advice li'),footer=rect('[data-advice-all]');
  return d.scrollWidth<=d.clientWidth+1&&box.right<=li.right&&box.x>li.x+li.width*.75&&footer.bottom<=innerHeight;
 }));
 await el('#dialog-language').selectOption(width<650?'ja':'zh-Hant');
 assert.equal(await count(),6);
 assert.equal(await all.innerText(),width<650?'全解除':'取消全選');
 await el('#dialog-language').selectOption(width<650?'zh-Hant':'ja');
 await page.screenshot({path:'build/relief76/ui-'+port+'-'+mode+'.png'});
 await apply.click();
 const confirm=el('#order-confirm-dialog');
 await confirm.waitFor();
 assert.equal(await confirm.getAttribute('data-command-book-cost'),'6');
 await el('#order-confirm-cancel').click();assert.equal(await count(),6);
 assert.deepEqual(await budget(),before);
 const partial=width<650;
 if(partial)await check.first().uncheck();
 await apply.click();
 await el('#order-confirm-accept').click();await idle();
 assert.deepEqual(await budget(),[before[0]+1,partial?30:29]);
 await el('#dialog').waitFor({state:'hidden'});
 assert.deepEqual(errors,[]);
 console.log('turn 56: 6/6, clear, manual, switch language, cancel 0, batch spent',partial?5:6,'revision +1');
}
(async()=>{
 const b=await chromium.launch({args:['--enable-unsafe-swiftshader']});
 try{
  const p=await b.newPage({viewport:{width,height},hasTouch:width<650});
  try{await run(p);}catch(e){
   console.error(await p.evaluate(()=>[document.querySelector('#notice')?.innerText,Array.from(document.querySelectorAll('dialog[open]')).map(d=>d.id)]));
   await p.screenshot({path:'build/relief76/error-'+port+'.png'});
   throw e;
  }
 }finally{await b.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
