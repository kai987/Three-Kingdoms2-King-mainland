'use strict';
const {chromium}=require('../browser-tests/node_modules/playwright');
const {pathToFileURL}=require('node:url');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const path=require('node:path');
const dir=path.resolve(process.argv[2]);
const read=name=>JSON.parse(fs.readFileSync(path.join(dir,'report',name+'.json'),'utf8'));
const cases=read('cases').full,report=read('summary');
(async()=>{
 const browser=await chromium.launch({channel:'chromium',headless:true});
 try{
  const page=await browser.newPage();
  const errors=[];
  page.on('pageerror',e=>errors.push(e.message));
  await page.goto(pathToFileURL(path.join(dir,'index.html')).href);
  const n=Object.keys(report.bySeed).length;
  assert.equal(await page.locator('#seed option').count(),n);
  assert.equal(await page.locator('#key option').count(),cases.length/n);
  assert.equal(await page.locator('#all tr').count(),cases.length/n);
  for(const width of [1250,390]){
   await page.setViewportSize({width,height:880});
   assert(await page.evaluate(()=>document.body.scrollWidth<=innerWidth));
   const count=await page.evaluate(cases=>{
    const set=(id,value)=>{document.getElementById(id).value=value};
    let checked=0;
    for(const c of cases){
     set('seed',c.seed);set('key',c.key);set('turn',180);
     for(const field of c.shu?[1,2,3,5,6,7,8,10,16,17,18]:[1,2,3,5,6]){
      set('metric',field);render();
      const values=['va','vb'].map(id=>Number(document.getElementById(id).textContent.replace(/[,%]/g,'')));
      const expected=field>=16?[c.before,c.flow].map(r=>r[['balance','borrowed','repaid'][field-16]]||0):field===10?[c.base.winterHungry,c.trial.winterHungry]:field===8?[c.base.shortage,c.trial.shortage]:
        field===7?[c.shu.left.officerTurns,c.shu.right.officerTurns]:field===6?c.rates.smallLoss:field===5?c.rates.arrears:[c.end.base[field],c.end.trial[field]];
      if(!values.every((v,i)=>Number.isFinite(v)&&Math.abs(v-expected[i])<=.00501))throw Error(c.key+' metric '+field);
      const f=c.flow;
      const ledger=[f.processed,f.smallSold,(f.internalDelivered||0)+(f.externalDelivered||0),
       (f.internalReturned||0)+(f.externalReturned||0),(f.internalPending||0)+(f.externalPending||0),f.balance];
      const cells=[...document.querySelectorAll('#flow td')].map(n=>Number(n.textContent.replace(/[^0-9]/g,'')));
      if(cells.length!==6||cells.some((v,i)=>v!==ledger[i]))throw Error(c.key+' shipments');
      checked++;
     }
    }
    return checked;
   },cases);
   assert.equal(count,cases.length*(cases[0].shu?11:5));
   await page.locator('#seed').selectOption(String(cases[0].seed));
   await page.locator('#metric').selectOption('4');
   await page.locator('#all button').first().click();
   await page.locator('#turn').fill('36');
   assert.match(await page.locator('#stamp').innerText(),/36/);
   assert.equal(await page.locator('#chart polyline').count(),2);
   assert.equal(await page.locator('#key').inputValue(),cases[0].key);
   assert(await page.evaluate(()=>document.body.scrollWidth<=innerWidth));
   console.log({width,count,turn:36,errors});
  }
  assert.deepEqual(errors,[]);
 }finally{await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
