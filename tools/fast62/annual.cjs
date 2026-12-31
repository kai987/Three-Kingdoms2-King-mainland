// Run from the repository root. Two independent Chromium processes each
// keep one focused campaign. Alternate order AB then BA. Never run in parallel.
const {chromium}=require('../browser-tests/node_modules/playwright'),fs=require('node:fs'),assert=require('node:assert/strict');
const path=require('node:path'),crypto=require('node:crypto');
const mode=process.argv[2],nodes=['control','candidate'];
assert.ok(['touch','desktop'].includes(mode));
const input=fs.readFileSync(process.argv[3]);
const record=path.join(process.argv[4],'paired-'+mode+'.json');
const data={mode,save:crypto.createHash('sha256').update(input).digest('hex'),rows:[]};
assert.equal(data.save,'636d081eae4520dfae70084e419ea99dd41508b27496c78f234daf4d6ddf198b');
data.options=mode==='touch'?{viewport:{width:390,height:844},isMobile:true,hasTouch:true,deviceScaleFactor:2}:{};
const write=()=>fs.writeFileSync(record,JSON.stringify(data,null,1)+'\n');
async function step(page){
 return page.evaluate(async()=>{
  const turn=view.game.turn;
  const t=performance.now();
  if(!await command('observe_turn')||view.game.turn!==turn+1)throw Error('Turn failed');
  const ms=performance.now()-t;
  const save=(await request('/api/save')).checksum;
  const sorted=JSON.stringify(view,(_,v)=>v&&typeof v==='object'&&!Array.isArray(v)?
   Object.fromEntries(Object.keys(v).sort().map(k=>[k,v[k]])):v);
  const bytes=await crypto.subtle.digest('SHA-256',new TextEncoder().encode(sorted));
  return {turn,ms,save,view:Array.from(new Uint8Array(bytes),n=>n.toString(16).padStart(2,'0')).join('')};
 });
}
(async()=>{
 const browsers=[],pages={};
 try{
  for(const name of nodes){
   const browser=await chromium.launch({channel:'chromium'});browsers.push(browser);
   data.browser??=browser.version();assert.equal(data.browser,browser.version());
   const page=await browser.newPage(data.options);pages[name]=page;
   page.setDefaultTimeout(150000);
   await page.goto('http://127.0.0.1:18963/'+(name==='candidate'?'new':name)+'/');
   await page.locator('#game-loading-start').click();
   await page.waitForFunction(()=>typeof view!=='undefined'&&view&&!busy);
   if(!await page.evaluate(save=>loadSave(save),input.toString('utf8')))throw Error('Save rejected');
   await page.locator('#observer-speed').selectOption('instant');
  }
  for(let i=0;i<36;i++){
   const row={index:i};
   data.rows.push(row);
   for(const name of i%2?nodes.slice().reverse():nodes){
    row[name]=await step(pages[name]);write();
   }
   for(const field of ['turn','save','view'])assert.equal(row.control[field],row.candidate[field],field);
   if(i%6===5)console.log(mode,i+1,...nodes.map(k=>Math.round(data.rows.reduce((a,v)=>a+v[k].ms,0)/data.rows.length)));
  }
 }finally{await Promise.all(browsers.map(b=>b.close()));}
})().catch(e=>{console.error(e);process.exitCode=1});
