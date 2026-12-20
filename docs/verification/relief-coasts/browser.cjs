const {chromium,expect}=require('@playwright/test'),fs=require('node:fs'),assert=require('node:assert/strict');
(async()=>{
 const b=await chromium.launch();
 try{
 const page=await b.newPage({viewport:{width:1360,height:880},serviceWorkers:'block'});
 const base='http://127.0.0.1:8899', errors=[];
 page.on('pageerror',e=>{errors.push(e.message);console.log('page error',e.message.slice(0,240));});
 await page.route('**/*',r=>new URL(r.request().url()).origin===base?r.continue():r.abort());
 await page.goto(base+'/Three-Kingdoms2-King-mainland/');
 await expect(page.locator('#game-loading-start')).toBeEnabled({timeout:85000});
 await page.locator('#game-loading-start').click();
 await expect(page.locator('#begin')).toBeEnabled({timeout:25000});
 console.log('start OK');
 await page.locator('#load').click();
 await page.locator('#save-file').setInputFiles('build/relief-smoke/sim.json');
 await expect(page.locator('#dialog')).toBeHidden({timeout:45000});
 const idle=()=>expect(page.locator('body')).not.toHaveClass(/\bbusy\b/,{timeout:120000});
 await idle();
 await expect(page.locator('#observer-status')).toHaveAttribute('data-observer-state','paused',{timeout:25000});
 console.log('loaded OK');
 for(let turn=2;turn<=4;turn++){
  for(let i=0;i<18&&await page.locator('#event-dialog').isVisible();i++){
   const t=page.locator('#event-dialog [data-event-skip]');
   await(await t.count()?t:page.locator('#event-dialog [data-event-next]')).click();
  }
  await page.locator('#observer-step').click();
  await idle();await page.waitForTimeout(450);await idle();
  const save=await page.evaluate(async()=>await(await fetch('/api/save?compact=1')).json());
  const ref=JSON.parse(fs.readFileSync('build/relief-smoke/turn'+turn+'.json'));
  console.log('turn',save.state?.turn,'checksum',save.checksum,'matches',save.checksum===ref.checksum);
  fs.writeFileSync('build/relief-smoke/browser'+turn+'.json',JSON.stringify(save));
  assert.equal(save.state?.turn,turn);
  assert.equal(save.checksum,ref.checksum);
 }
 assert.deepEqual(errors,[]);
 }finally{await b.close()}
})().catch(e=>{console.error(e.message.slice(0,700));process.exitCode=1});
