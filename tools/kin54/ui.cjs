'use strict';
const assert=require('node:assert/strict');
const {chromium}=require('../browser-tests/node_modules/playwright');
async function main(){
 const browser=await chromium.launch({channel:'chromium',headless:true});
 try{
  const page=await browser.newPage({viewport:{width:1440,height:900},reducedMotion:'reduce'});
  const errors=[];
  page.on('pageerror',e=>errors.push(e.message));
  await page.addInitScript(()=>localStorage.setItem('three-kingdoms-language','zh-Hant'));
  await page.goto('http://127.0.0.1:'+process.argv[2]+'/#court');
  await page.locator('#game-loading-start:enabled').click({timeout:90000});
  await page.locator('#scenario').waitFor({timeout:60000});
  page.setDefaultTimeout(12000);
  const father='san14-candidate-0147',daughter='san14-candidate-0157';
  await page.evaluate(key=>GameLineage.open({view,preview:setupPreview,dialog,openDialog,current:()=>view,
   key,mode:'history',restore(){},profile(){},faction:()=>''}),father);
  const card=id=>page.locator('.kin-canvas [data-person-key="'+id+'"]');
  for(const [locale,down,up] of [['zh-Hant','女兒','父親'],['ja','娘','父']]){
   if(locale==='ja')await page.locator('#dialog-language').selectOption(locale);
   for(const [id,label,group] of [[daughter,down,'down'],[father,up,'up']]){
    const target=card(id);
    await target.waitFor();
    assert.equal(await target.getAttribute('data-kin-group'),group);
    const text=(await target.innerText()).replace(/\s+/g,' ');
    assert(text.includes(label),text);
    console.log(locale,group,text);
    await page.evaluate(async()=>{await document.fonts.ready;await Promise.all([...document.querySelectorAll('.kin-canvas img')].map(im=>im.decode()));});
    await page.locator('#kin-tree').screenshot({path:'build/kin54/'+locale+'-'+group+'.png'});
    await target.click();
    await page.locator('.kin-canvas [data-kin-group="center"][data-person-key="'+id+'"]').waitFor();
   }
  }
  assert.deepEqual(errors,[]);
 }finally{await browser.close();}
}
main().catch(e=>{console.error(e);process.exitCode=1;});
