// Run from the repository root with tools/browser-tests installed.
'use strict';
const assert=require('node:assert/strict');
const {spawn}=require('node:child_process');
const {chromium}=require(process.cwd()+'/tools/browser-tests/node_modules/playwright');

async function inspect(browser,touch){
 const server=spawn('python3',['-I','-S','-B','game/serve.py','--port','0'],{stdio:['ignore','pipe','inherit']});
 const errors=[];
 let page;
 try{
  const url=await new Promise((resolve,reject)=>{
   server.once('error',reject);
   server.once('exit',code=>reject(Error('server closed '+code)));
   server.stdout.on('data',bytes=>{
    const match=String(bytes).match(/http:\/\/127\.0\.0\.1:\d+\//);
    if(match)resolve(match[0]);
   });
  });
  const viewport=touch?{width:390,height:844}:{width:1420,height:920};
  page=await browser.newPage({viewport,locale:'zh-TW',hasTouch:touch,isMobile:touch});
  page.on('pageerror',e=>errors.push(e.message));
  const click=sel=>touch?page.locator(sel).tap():page.locator(sel).click();
  async function sample(key){
   return page.evaluate(async key=>{
    const attr='data-'+key,rows=[...document.querySelectorAll('path['+attr+']')];
    const result=await Promise.all(rows.map(async path=>{
     const digest=await crypto.subtle.digest('SHA-256',new TextEncoder().encode(path.getAttribute('d')));
     return [path.getAttribute(attr),{hash:Array.from(new Uint8Array(digest)).join('.'),
      area:path.dataset.area,fill:path.getAttribute('fill')}];
    }));
    return Object.fromEntries(result);
   },key);
  }
  function match(a,b,fields){
   for(const [id,row] of Object.entries(a)){
    assert.ok(b[id],id);
    for(const field of fields)assert.equal(row[field],b[id][field],id+' '+field);
   }
  }
  await page.goto(url);
  await click('#game-loading-start');
  await page.locator('#scenario').selectOption('mainland208-10');
  await page.waitForFunction(()=>document.querySelector('#scenario')?.value==='mainland208-10'&&
   document.querySelector('input[name=faction][value=shu]')&&!document.querySelector('#begin').disabled);
  async function preview(full){
   await page.locator('#full-world').setChecked(full);
   if(await page.locator('#map-districts').getAttribute('aria-pressed')!=='true')await click('#map-districts');
   const rows=await sample('district');
   assert.equal(Object.keys(rows).length,full?210:142);
   const owners=await sample('territory');
   match(rows,owners,['hash']);
   await page.locator('#city-jump').selectOption('dunhuang');
   assert.equal(await page.locator('#district-value').textContent(),'133,720');
   const hits=await page.evaluate(()=>['dunhuang','jiangxia'].map(id=>{
    const path=document.querySelector('[data-district="'+id+'"]');
    const point=GameMapRegistration.position({id});
    return path.isPointInFill(new DOMPoint(...point));
   }));
   assert.deepEqual(hits,[true,true]);
   return rows;
  }
  const full=await preview(true),main=await preview(false);
  match(main,full,['hash','area','fill']);
  if(!touch){
   await click('#map-projection');
   match(main,await sample('district'),['area']);
   await click('#map-projection');
   await page.locator('#world-map[data-gis="426"]').waitFor();
   match(main,await sample('district'),['hash','area']);
  }
  const expected=touch?await preview(true):main;
  await click('#map-districts');
  await page.locator('input[name=faction][value=shu]').check({force:true});
  await click('#begin');
  await page.locator('#strategy-open').waitFor({state:'attached'});
  await page.waitForFunction(()=>!busy);
  const modal=page.locator('#event-dialog');
  await modal.waitFor({state:'visible'});
  for(let i=0;i<8&&await modal.isVisible();i++){
   await click(await modal.locator('[data-event-skip]').count()?'#event-dialog [data-event-skip]':'#event-dialog [data-event-next]');
  }
  const realms=await sample('territory');
  assert.equal(Object.keys(realms).length,Object.keys(expected).length);
  match(expected,realms,['hash']);
  await click('#map-closeup');
  match(expected,await sample('territory'),['hash']);
  await click('#all-map');
  match(expected,await sample('territory'),['hash']);
  await click('#map-topics [data-topic=people]');
  const population=await sample('people-district');
  match(expected,population,['hash','area']);
  assert.deepEqual(errors,[]);
  console.log(JSON.stringify({viewport,touch,opening:'208-10',common:Object.keys(main).length,
   campaign:touch?'full':'mainland',territories:Object.keys(realms).length,
   population:Object.keys(population).length,dunhuang:main.dunhuang.area,jiangxia:main.jiangxia.area,errors}));
 }catch(error){console.error(errors);throw error;}
 finally{
  await page?.close();
  server.kill();
 }
}
(async()=>{
 const browser=await chromium.launch({channel:'chromium',headless:true});
 try{for(const touch of [false,true])await inspect(browser,touch);}
 finally{await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
