'use strict';
// Drive both plans through the real form, server and save API on a private port.
const assert=require('node:assert/strict');
const {spawn}=require('node:child_process');
const {chromium}=require(process.cwd()+'/tools/browser-tests/node_modules/playwright');

async function commandChecks(page,url){
 const errors=[],sent=[],get=selector=>page.locator(selector);
 page.on('request',request=>{
  if(request.method()==='POST'&&new URL(request.url()).pathname==='/api/command'){
   sent.push(request.postDataJSON().kind);
  }
 });
 page.on('pageerror',err=>errors.push(err.message));
 page.on('dialog',dialog=>dialog.accept());
 page.setDefaultTimeout(60000);
 const idle=()=>page.waitForFunction(()=>!document.body.classList.contains('busy'));
 const read=()=>page.evaluate(async()=>{
  const response=await fetch('/api/save');
  if(!response.ok)throw Error('Unable to verify saved orders');
  return (await response.json()).state.battle.extended.siege;
 });
 await page.goto(url+'#battle=543');
 await get('#game-loading-start:enabled').click({timeout:180000});
 for(const mode of ['field','siege']){
  const field=mode==='field';
  await get('#load').click();
  await get('#save-file').setInputFiles('build/m543/'+mode+'.json');
  await get('#dialog').waitFor({state:'hidden'});
  await idle();
  assert.equal((await read()).mode,mode);
  if(!field)await get('#assault-order').selectOption('stone');
  await get('[data-siege-formation="2"]').click();
  await get('#siege-form').click();
  await get('#siege-step:enabled').waitFor();
  await idle();
  let row=await read();
  assert.equal(row.stage,'orders');
  assert.equal(row.round,1);
  await get('[data-battle-scene][data-warfield="encounter"]').waitFor();
  const label=get('[data-battlefield-label]');
  assert.equal(await label.textContent(),field?'地形野戰':'城門爭奪');
  assert.doesNotMatch(await label.getAttribute('title'),/Nestopia|原始像素/);
  assert.doesNotMatch(await get('[data-battle-scene-title]').textContent(),/原版/);
  const plan=field?'line':'gate';
  sent.length=0;
  await get('[data-company-plan="'+plan+'"]').click();
  assert.deepEqual(await read(),row,'draft must not change the save');
  assert.deepEqual(sent,[]);
  await get('[data-battle-scene]').screenshot({path:'build/m543/'+mode+'-orders.png'});
  const paints=await get('[data-battle-canvas]').evaluate(async canvas=>{
   const ctx=canvas.getContext('2d'),original=ctx.drawImage;
   let n=0;
   ctx.drawImage=function(...args){n++;return original.apply(this,args);};
   try{await new Promise(resolve=>setTimeout(resolve,260));return n;}
   finally{ctx.drawImage=original;}
  });
  console.log(mode,'label',await label.textContent(),'idle paints',paints);
  assert.equal(paints,0);
  const step=async()=>{
   const round=row.round;
   await get('#siege-step:enabled').click();
   await page.waitForFunction(n=>document.querySelector('.arena-heading')?.innerText.includes('第'+n+'巡'),round+1);
   await idle();
   row=await read();
   assert.equal(row.round,round+1);
   assert.deepEqual(sent.splice(0),['siege_orders','siege_step']);
  };
  if(field){
   await step();
   const expected={infantry:'brace',archer:'volley',cavalry:'pursue',general:'wait'};
   for(const p of row.units.filter(p=>p.side==='attackers')){
    assert.equal(row.piece_orders.attackers[p.id],expected[p.kind]);
   }
   assert.equal(await get('[data-company-plan="gate"]').count(),0);
   console.log('field: draft isolated, line orders saved, round',row.round);
  }else{
   const gates=[row.works.gate];
   assert.equal(row.works.engine,'stone');
   const crews=await page.locator('[data-siege-piece-order]').evaluateAll(list=>list.filter(e=>e.value==='engineer').map(e=>e.dataset.siegePieceOrder));
   assert.equal(crews.length,2);
   while(!row.works.opened){
    await step();
    assert.equal(row.works.gate,Math.max(0,gates.at(-1)-5));
    gates.push(row.works.gate);
    assert(!row.events.some(e=>crews.includes(e.actor)));
    for(const id of crews)assert.equal(row.piece_orders.attackers[id],row.works.opened?'advance':'engineer');
   }
   assert.equal(await get('[data-company-plan="gate"]').count(),0);
   for(const id of crews)assert.equal(await get('[data-siege-piece-order="'+id+'"]').inputValue(),'advance');
   await step();
   assert.equal(row.works.gate,0);
   console.log('siege: stone + two crews, gate',gates.join(' -> '),', resumed advance, round',row.round);
  }
  assert.deepEqual(errors,[]);
 }
}

(async()=>{
 const server=spawn('python3',['-I','-S','-B','game/serve.py','--port','0'],{stdio:['ignore','pipe','inherit']});
 let browser,page;
 try{
  const url=await new Promise((resolve,reject)=>{
   server.once('error',reject);
   server.once('exit',code=>reject(Error('server exited '+code)));
   server.stdout.on('data',bytes=>{
    const match=String(bytes).match(/http:\/\/127\.0\.0\.1:\d+\//);
    if(match)resolve(match[0]);
   });
  });
  browser=await chromium.launch({channel:'chromium',headless:true,timeout:120000,args:['--num-raster-threads=1']});
  page=await browser.newPage({viewport:{width:1420,height:920},locale:'zh-TW',reducedMotion:'reduce'});
  await commandChecks(page,url);
 }catch(error){
  if(page){
   console.error(await page.evaluate(()=>[document.querySelector('#notice')?.textContent,document.querySelector('.arena-heading')?.innerText]));
   await page.screenshot({path:'build/m543/commands-failure.png'});
  }
  throw error;
 }finally{
  server.kill();
  await browser?.close();
 }
})().catch(error=>{console.error(error);process.exitCode=1;});
