'use strict';
const {chromium}=require('../browser-tests/node_modules/playwright');
const assert=require('node:assert/strict');
const data=require('../../build/m421/public/national.json');
const root='http://127.0.0.1:'+(process.env.PORT||18981)+'/';
const dir='build/m421/';
const stamp=t=>Math.floor(t/100)+' 年 '+t%100+' 月';
const code=([y,m])=>y*100+m;
async function test(browser,touch){
 const page=await browser.newPage({viewport:touch?{width:390,height:844}:{width:1370,height:855},isMobile:touch,hasTouch:touch});
 const errors=[];
 page.on('pageerror',e=>errors.push(e.stack));
 page.on('response',r=>{if(r.status()>=400)errors.push(r.url())});
 page.on('console',m=>{if(m.type()==='error')errors.push(m.text())});
 await page.goto(root+'#national');
 await page.waitForSelector('#loading',{state:'hidden'});
 await page.waitForSelector('#guide strong');
 assert.equal(await page.locator('#tile option').count(),29);
 assert.equal(await page.locator('#epoch option').count(),30);
 assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
 await page.screenshot({path:dir+(touch?'phone':'world')+'.png'});
 const choose=async (sel,value)=>page.locator(sel).selectOption(String(value));
 const check=async s=>assert((await page.innerText('#record')).includes(s),s+' in '+(await page.innerText('#record')).slice(0,120));
 for(const e of data.epochs){
  await choose('#epoch',e.date);
  assert.equal(await page.innerText('#work-state'),stamp(e.date));
  assert((await page.innerText('#summary')).startsWith(Object.keys(e.active).length+' 城'));
 }
 await choose('#epoch',20810);
 for(const [k,c]of Object.entries(data.canals)){
  await choose('#item',k);
  await page.locator('#record [data-date]').first().click();
  await check('施工中');
  await page.locator('#record [data-date]').last().click();
  await check('已通航');
  assert.equal(await page.innerText('#work-state'),stamp(code(c.opens)));
 }
 await choose('#epoch',20906);
 await choose('#item','jiangxia');await check('石陽');
 await choose('#epoch',20810);await check('沙羨');
 await choose('#item','hanzhong');await check('南郑');
 await choose('#item','nanhai@737,796');await check('可接常规海路');
 await choose('#item','jincheng@292,278');await check('转运');
 await choose('#item','pearl');
 await page.waitForFunction(()=>document.querySelector('#guide').textContent.includes('精查格网'));
 await page.screenshot({path:dir+(touch?'bay-phone':'pearl')+'.png'});
 await choose('#tile','D2-2');
 for(const k of ['grade','relief','form','height'])await page.click('[data-base="'+k+'"]');
 await page.click('#show-grid');
 await page.click('#show-old');
 await page.waitForFunction(()=>document.querySelector('#guide').textContent.includes('精查格网'));
 await page.screenshot({path:dir+(touch?'d22-phone':'d22')+'.png'});
 await page.fill('#search','白马津');
 await page.click('#locate');
 await check('白马津');
 await page.click('#home');
 await page.click('nav a');
 await page.waitForSelector('#xinhe-link');
 await page.click('#national-link');
 await page.waitForSelector('#summary');
 await page.waitForSelector('#loading',{state:'hidden'});
 assert.deepEqual(errors,[]);
 console.log(touch?'mobile':'desktop','30 openings, 14 starts and completions, seats, harbour reachability, 4 layers, search and return OK');
 await page.close();
}
(async()=>{
 const browser=await chromium.launch();
 try{for(const touch of [false,true])await test(browser,touch)}finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
