'use strict';
// Run against an isolated test server with the generated kin38 family only.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const {chromium} = require('../browser-tests/node_modules/playwright');
const phase = process.argv[2] || 'after';
assert(['before','after','wasm'].includes(phase));
const out = 'build/kin39/'+phase;
fs.mkdirSync(out,{recursive:true});
const errors = [];
const evidence = [];
async function inspect(browser, mobile) {
 const skin = mobile?'court':'oil';
 const page = await browser.newPage({viewport:mobile?{width:390,height:844}:{width:1410,height:900},hasTouch:mobile,reducedMotion:'reduce'});
 page.on('pageerror',e=>errors.push(e.message));
 page.on('console',e=>{if(e.type()==='error')errors.push(e.text());});
 const el = sel=>page.locator(sel);
 const card = id=>el('.kin-canvas [data-person-key="'+id+'"]');
 const shot = async id=>{
  await page.evaluate(()=>document.fonts.ready);
  await page.screenshot({path:out+'/'+skin+'-'+id+'.jpg',quality:95});
 };
 async function measure(stage) {
  await page.evaluate(()=>document.fonts.ready);
  const rows = await el('[data-kin-group]').evaluateAll(cards=>cards.map(button=>{
   const image=button.querySelector('.portrait-frame,.civil-staff-portrait,.kin-monogram');
   const rect=button.getBoundingClientRect(),face=image.getBoundingClientRect();
   return {id:button.dataset.personKey,name:button.querySelector('strong').innerText,type:image.className,
    dx:Math.abs((face.left+face.right-rect.left-rect.right)/2),
    text:image.matches('.kin-monogram')?image.textContent:null,
    overflow:image.matches('.kin-monogram')&&(image.scrollHeight>image.clientHeight+1||image.scrollWidth>image.clientWidth+1)};
  }));
  evidence.push({skin,stage,rows});
  console.log(skin,stage,rows.length,Math.max(...rows.map(x=>x.dx)),rows.filter(x=>x.id.endsWith('公主')).map(x=>x.text));
 }
 if(phase==='before'){
  const {base}=require('../../docs/verification/kin39/plan.json');
  for(const [file,contentType] of [['lineage.js','text/javascript'],['lineage.css','text/css']]){
   const body=require('node:child_process').execFileSync('git',['show',base+':game/'+file]);
   await page.route(url=>url.pathname==='/'+file,route=>route.fulfill({body,contentType}));
  }
 }
 await page.addInitScript(()=>localStorage.setItem('three-kingdoms-language','zh-Hant'));
 await page.goto('http://127.0.0.1:'+(phase==='wasm'?'18939':'18938')+'/#'+skin);
 await el('#game-loading-start:enabled').click({timeout:105000});
 await el('#scenario').waitFor({timeout:65000});
 if(await el('#cancel-setup').isVisible())await el('#cancel-setup').click();
 else await page.keyboard.press('Escape');
 await el('#load').click();
 await el('#save-file').setInputFiles('build/kin38/family.json');
 await el('#save-file').waitFor({state:'hidden',timeout:65000});
 await el('#city-jump').selectOption('wei');
 await el('.city-roster-summary summary').click();
 await el('#city-roster-520').click();
 await el('[data-lineage-open]').click();
 const child=el('[data-kin-group=down]').filter({hasText:'曹昌嘉'});
 await child.waitFor();
 await measure('father');
 await child.click();
 await el('[data-kin-group=center]').filter({hasText:'曹昌嘉'}).waitFor();
 await measure('child');
 await shot('child');
 await el('[data-kin=back]').click();
 await el('[data-kin-mode=history]').click();
 const jin=card('@金鄉公主');
 await jin.waitFor();
 for(let i=0;i<4;i++)await el('[data-kin=plus]').click();
 await jin.evaluate(node=>node.scrollIntoView({block:'center',inline:'center'}));
 await measure('history');
 await shot('princess');
 await jin.click();
 await el('[data-kin-group=center][data-person-key="@金鄉公主"]').waitFor();
 await measure('focus');
 await shot('focus');
 await el('#dialog-language').selectOption('ja');
 await el('#dialog-title').filter({hasText:'家系図'}).waitFor();
 await measure('ja');
 await page.close();
}
(async()=>{
 const browser=await chromium.launch({channel:'chromium'});
 try{
  for(const mobile of [false,true])await inspect(browser,mobile);
 }finally{
  fs.writeFileSync(out+'/metrics.json',JSON.stringify({errors,evidence},null,2)+'\n');
  await browser.close();
 }
 assert.deepEqual(errors,[]);
 assert.equal(evidence.length,10);
 if(phase==='before')return;
 for(const {stage,rows} of evidence){
  for(const row of rows){
   assert(row.dx<=0.5&&!row.overflow,JSON.stringify(row));
   if(row.id.endsWith('公主')&&row.text!==null)assert.equal(row.text,[...row.name].slice(0,2).join(''));
  }
  if(stage==='history'||stage==='focus'){
   const jin=rows.find(row=>row.id==='@金鄉公主');
   assert.equal(jin.text,'金鄉');
   assert.equal(jin.name,'金鄉公主');
  }
 }
})().catch(error=>{console.error(error);process.exitCode=1;});
