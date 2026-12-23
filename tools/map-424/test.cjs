'use strict';
const {chromium}=require('../browser-tests/node_modules/playwright');
const assert=require('node:assert/strict');
const data=require('../../build/m424/public/national.json');
const root='http://127.0.0.1:'+(process.env.PORT||18987)+'/';
async function test(browser,mobile){
 const p=await browser.newPage({viewport:mobile?{width:390,height:844}:{width:1360,height:830},isMobile:mobile,hasTouch:mobile});
 p.setDefaultTimeout(13000);
 const errors=[];
 p.on('pageerror',e=>errors.push(e.message));
 p.on('response',r=>{if(r.status()>=400)errors.push(r.url())});
 await p.goto(root+'#national/20810/20810/baima');
 const shot=async n=>{
  await p.waitForFunction(()=>document.querySelector('#guide').textContent.includes('精查格网'));
  await p.evaluate(()=>new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(()=>resolve()))));
  assert(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
  await p.screenshot({path:'build/m424/'+n+(mobile?'-phone':'')+'.png'});
 };
 await p.waitForSelector('#quick423');
 await shot('baima');
 const pixels=()=>p.evaluate(()=>{
  const canvas=document.querySelector('canvas'),ctx=canvas.getContext('2d');
  const a=ctx.getImageData(0,0,canvas.width,canvas.height).data;
  let n=0;
  for(let i=0;i<a.length;i+=4)if(a[i]===119&&a[i+1]===214&&a[i+2]===205)n++;
  return n;
 });
 assert.equal(await pixels(),0);
 await p.check('#show-delta');
 await shot('added');
 assert((await pixels())>100);
 for(const k of ['xuantu@1205,23','jiangxia@817,527','luzon@1134,925']){
  await p.selectOption('#item',k);
  const t=await p.innerText('#record');
  assert(t.includes('扩宽前港址')&&t.includes('靠船点')&&t.includes('接港路'));
 }
 for(const k of Object.keys(data.channels)){
  await p.selectOption('#item','bank-'+k);
  assert.equal((await p.innerText('#record')).split('×3').length,4);
 }
 await p.selectOption('#item','bank-hun');
 await p.click('#record a[href="#hydro/hun"]');
 await p.waitForSelector('#layer-width');
 assert((await p.innerText('#record')).includes('通航图宽 ×3'));
 await p.click('#examples [data-site="zhang"]');
 assert((await p.innerText('#record')).includes('63 m'));
 await p.selectOption('#item','song');
 assert(!(await p.innerText('#record')).includes('通航图宽 ×3'));
 await p.selectOption('#item','jiang');
 await p.click('#record a[href*="bank-jiang"]');
 await p.waitForSelector('#quick423');
 assert.equal(await p.inputValue('#item'),'bank-jiang');
 assert.deepEqual(errors,[]);
 console.log(mobile?'mobile':'desktop','bank comparison, ports, all channel records, hydro round trip and measured widths OK');
 await p.close();
}
(async()=>{const b=await chromium.launch();try{for(const m of [false,true])await test(b,m)}finally{await b.close()}})().catch(e=>{console.error(e);process.exitCode=1});
