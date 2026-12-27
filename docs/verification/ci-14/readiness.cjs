/* Run from repository root with the pinned browser tools installed. */
const assert=require('node:assert/strict');
const path=require('node:path');
const {pathToFileURL}=require('node:url');
const {chromium}=require(path.resolve('tools/browser-tests/node_modules/@playwright/test'));
const helper=file=>import(pathToFileURL(path.resolve('tests',file)));
(async()=>{
 const {waitIdle,waitForEnabled}=await helper('browser_readiness.mjs');
 const {approveVisibleOrders}=await helper('browser_order_confirm.mjs');
 const browser=await chromium.launch({channel:'chromium',headless:true});
 try{
  const page=await browser.newPage();
  await page.setContent('<body><button disabled id="begin">Start</button><dialog id="order-confirm-dialog" data-command-book-cost="1" data-command-book-kind="recruit"><p id="order-confirm-message">命令書1枚</p><button id="order-confirm-accept">OK</button></dialog>');
  await assert.rejects(waitForEnabled(page,'#begin',150),/Timeout/);
  await page.evaluate(()=>{document.querySelector('#begin').disabled=false;});
  await waitForEnabled(page,'#begin',1200);
  await approveVisibleOrders(page);
  await page.evaluate(()=>{
   const d=document.querySelector('dialog');
   d.querySelector('button').onclick=()=>{
    d.close(); document.body.classList.add('busy');
    setTimeout(()=>{window.paid=true;document.body.classList.remove('busy')},150);
   };
   d.showModal();
  });
  await waitIdle(page);
  assert.equal(await page.evaluate(()=>window.paid),true);
  await page.clock.install({time:new Date('2026-01-01T00:00:00Z')});
  await page.clock.pauseAt(new Date('2026-01-01T00:01:00Z'));
  await page.evaluate(()=>document.body.classList.add('busy'));
  const slow=waitIdle(page);
  await new Promise(resolve=>setTimeout(resolve,200));
  await page.evaluate(()=>document.body.classList.remove('busy'));
  await slow;
  console.log('disabled timeout, enabled control, real order modal, delayed idle and paused page clock passed');
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1;});
