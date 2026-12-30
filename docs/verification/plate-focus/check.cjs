// Run against the local static build before and after the plate style change.
const assert=require('node:assert/strict');
const {chromium}=require('../../../tools/browser-tests/node_modules/playwright');
const before=process.argv.includes('--before');
const out='build/plate-focus/'+(before?'before':'after');
(async()=>{
 const b=await chromium.launch({channel:'chromium'});
 try{
 for(const [width,height,lang] of [[1672,941,'zh-Hant'],[390,844,'ja']]){
  const p=await b.newPage({viewport:{width,height},deviceScaleFactor:2,hasTouch:width<500});
  if(before){
   const css=require('node:child_process').execFileSync('git',['show','a0460da2e97eca2db5f47f1f6ce3ce6ed1de7d7d:game/court.css']);
   await p.route('**/court.css*',r=>r.fulfill({contentType:'text/css',body:css}));
  }
  await p.addInitScript(lang=>localStorage.setItem('three-kingdoms-language',lang),lang);
  await p.goto('http://127.0.0.1:8947/Three-Kingdoms2-King-mainland/#red-fleet');
  const start=p.locator('#game-loading-start');
  await start.waitFor({timeout:150000});
  await p.evaluate(()=>document.fonts.ready);
  async function inspect(button){
   await button.focus();
   const row=await button.evaluate(n=>{
    const s=getComputedStyle(n);
    return [n.id,n.matches(':focus-visible'),s.outlineWidth,s.outlineColor,s.filter,s.backgroundImage.match(/controls\/(\w+-selected).svg/)?.[1],s.outlineStyle];
   });
   console.log(lang,...row);
   assert(row[1]);assert(row[5]);
   if(!before){assert.equal(row[2],"0px");assert.equal(row[6],"none");}
  }
  await inspect(start);
  console.log(lang,'divider',await p.locator('#title-actions button').first().evaluate(n=>{
   const s=getComputedStyle(n,'::after');
   return [s.width,s.height,s.backgroundImage.includes('finial.webp')].join(' ');
  }));
  await start.screenshot({path:out+'-'+lang+'.png'});
  for(const button of await p.locator('#title-actions button:enabled').all())await inspect(button);
  await start.focus();await p.keyboard.press('Enter');
  await p.locator('#scenario').waitFor({state:'attached'});
  await inspect(p.locator('#begin'));
  await p.close();
 }
 }finally{await b.close()}
})()
