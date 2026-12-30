'use strict';
// Use an isolated campaign and the same visible load button and controls as the player.
const {chromium}=require('node:module').createRequire(process.cwd()+'/tools/browser-tests/package.json')('playwright');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const {spawn,execFileSync}=require('node:child_process');
const prefix='build/m549/';
fs.mkdirSync(prefix,{recursive:true});
(async()=>{
 const survey=process.argv.includes('--survey');
 const fixture=JSON.parse(execFileSync('python3',['-B','tests/browser_siege_fixture.py',...(survey?['--survey']:[])],{maxBuffer:16*1024*1024}));
 const browser=await chromium.launch({channel:'chromium',headless:true,timeout:90000,args:['--num-raster-threads=1']});
 const page=await browser.newPage({viewport:{width:1410,height:920},locale:'zh-TW',reducedMotion:'reduce'});
 const get=s=>page.locator(s),errors=[];
 page.setDefaultTimeout(25000);
 page.on('pageerror',e=>{console.error(e.message);errors.push(e.message);});
 page.on('dialog',d=>d.accept());
 let server;
 try{
  server=spawn('python3',['-I','-S','-Bu','game/serve.py','--port','0'],{stdio:['ignore','pipe','inherit']});
  const url=await new Promise((resolve,reject)=>{
   server.once('error',reject);
   server.once('exit',code=>reject(Error('server exited '+code)));
   server.stdout.on('data',chunk=>{
    const match=String(chunk).match(/http:\/\/127\.0\.0\.1:\d+\//);
    if(match)resolve(match[0]);
   });
  });
  await page.goto(url);
  await get('#game-loading-start:enabled').click({timeout:120000});
  await get('#load').click();
  await get('#save-file').setInputFiles({name:'castle.json',mimeType:'application/json',buffer:Buffer.from(JSON.stringify(fixture.save))});
  const actor=get('[data-actor="'+fixture.actor+'"]');
  const target=get('[data-target="'+fixture.fort+'"]');
  await actor.click();
  await target.click();
  const stats=await actor.locator('.battle-command').innerText();
  assert.match(stats,/攻軍・攻城・防禦/);
  assert(await actor.locator('.battle-command').evaluate(el=>el.scrollWidth<=el.clientWidth));
  console.log('Tactical',stats);
  await page.screenshot({path:prefix+(survey?'gis-':'')+'tactical.jpg',quality:85});
  await get('#attack:enabled').click();
  const contact=get('.siege-command');
  await contact.first().waitFor();
  const details=await contact.allInnerTexts();
  assert.equal(details.length,2);
  assert(details[0].includes(stats.split(' ').at(-1)));
  assert.match(details[1],/太守.+反擊/);
  if(survey)assert.match(details[1],/城門耐久/);
  console.log('Committed',details);
  assert(await contact.evaluateAll(rows=>rows.every(el=>el.scrollWidth<=el.clientWidth)));
  await page.screenshot({path:prefix+(survey?'gis-':'')+'siege.jpg',quality:85});
  assert.deepEqual(errors,[]);
 }catch(e){
  console.log((await get('body').innerText()).slice(-470));
  await page.screenshot({path:prefix+'failed.jpg',quality:77});
  throw e;
 }finally{server?.kill();await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
