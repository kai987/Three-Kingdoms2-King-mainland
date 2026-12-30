'use strict';
const {run,assert,fs}=require('../../docs/verification/map-400/browser.cjs');
const z='build/m513/',url='http://127.0.0.1:8976/Three-Kingdoms2-King-mainland/';
const preview=process.argv.includes('--preview');
const gallery='http://127.0.0.1:8977/map513/';
const rows=require('../../docs/verification/map-513/baseline.json');
async function visit(browser,mobile){
 const device=mobile?'mobile':'desktop';
 const page=await browser.newPage({viewport:mobile?{width:390,height:844}:{width:1440,height:950},isMobile:mobile,hasTouch:mobile,reducedMotion:'reduce',locale:mobile?'ja-JP':'zh-TW'});
 const errors=[];
 page.on('pageerror',e=>errors.push(e.message));
 page.on('response',r=>{if(r.status()>=400)errors.push(r.status()+' '+r.url())});
 await page.goto(gallery);
 await page.waitForFunction(()=>document.querySelector('#after')?.naturalWidth===3840);
 assert.equal(await page.locator('#scene').inputValue(),'52');
 assert.match(await page.locator('#open').getAttribute('href'),/baima.webp$/);
 assert(await page.evaluate(()=>document.body.scrollWidth<=innerWidth));
 if(!preview)assert.equal(await page.locator('#scene option').count(),208);
 await page.screenshot({fullPage:true,path:z+device+'-gallery.png'});
 await page.locator('#zoom').click();
 assert(await page.locator('#canvas').evaluate(el=>el.classList.contains('zoom')));
 await page.locator('#whole').click();
 assert.equal(await page.locator('#compare').inputValue(),'0');
 await page.locator('#next').click();
 await page.waitForFunction(()=>document.querySelector('#scene').value==='53');
 await page.locator('#prev').click();
 await page.waitForFunction(()=>document.querySelector('#scene').value==='52');
 console.log(device,'gallery OK');
 await page.goto(url+'#red-fleet',{waitUntil:'domcontentloaded'});
 await page.locator('#game-loading-start').click({timeout:220000});
 await page.locator('#scenario').waitFor({state:'attached',timeout:50000});
 const select=async key=>{
  const id='mainland'+key;
  await page.locator('[data-chapter="'+id+'"]').evaluate(el=>el.click());
  await page.waitForFunction(id=>document.querySelector('#scenario').value===id,id);
 };
 for(const [key,faction,person,reign] of [
   ['208-10','wei','0521',false],['196-06','yuan_shu','0032',false],
   ['198-03','yuan_shu','0032',true],['219-07','shu','0952',false],
   ['221-07','shu','0952',true],['227-02','wu','0553',false],
   ['234-02','wu','0553',true],['235-01','wu','0553',true]
 ]){
  await select(key);
  await page.locator('input[name=faction][value="'+faction+'"]').evaluate(el=>el.click());
  const portrait=page.locator('.setup-ruler-portrait img');
  const info=await portrait.evaluate(async img=>{img.loading='eager';await img.decode();return [img.src,img.naturalWidth]});
  const path='/assets/court/rulers/'+(reign?'imperial/':'')+'san14-candidate-'+person+'.webp';
  console.log(device,key,faction,info[0].split('/rulers/')[1],info[1]);
  assert(info[0].endsWith(path));if(reign)assert.equal(info[1],1254);
  if(key==='221-07')await page.screenshot({path:z+device+'-liu.png'});
 }
 await select('200-01');
 await page.locator('[data-art="baima"]').evaluate(el=>el.click());
 const large=page.locator('.scenario-art-full');
 const detail=await large.evaluate(async el=>{await el.decode();return [el.naturalWidth,el.naturalHeight,el.src]});
 assert.deepEqual(detail.slice(0,2),[3840,2160]);assert(detail[2].endsWith('/history/4k/baima.webp'));
 await page.screenshot({path:z+device+'-baima.png'});
 await page.locator('#dialog [data-cancel]').first().evaluate(el=>el.click());
 const list=await page.evaluate(()=>GameLoadingCover.gallery(view.catalog.scenarios).map(row=>row.large.split('/').pop()));
 assert.deepEqual(list,rows.map(r=>r.id+'.webp'));
 console.log(device,list.length,'ordered cover entries');
 await select('221-07');
 await page.evaluate(()=>{
  document.querySelector('input[name=faction][value=shu]').click();
  document.querySelector('#seed').value='22107';document.querySelector('#begin').click();
 });
 await page.waitForFunction(()=>view.game?.year===221&&!document.body.classList.contains('busy'),null,{timeout:120000});
 const result=await page.evaluate(async()=>{
  const html=[portraitHtml(951),portraitHtml(951,'detail'),factionIdentityHtml('shu')];
  return Promise.all(html.map(async markup=>{
   const slot=document.createElement('div');slot.innerHTML=markup;
   const img=slot.querySelector('img');img.loading='eager';await img.decode();
   return [img.src.split('/rulers/')[1],img.naturalWidth];
  }));
 });
 console.log(device,'live',JSON.stringify(result));
 assert.deepEqual(result.map(el=>el[1]),[176,1254,1254]);
 assert(result.every(el=>el[0].startsWith('imperial/')));
 assert.deepEqual(errors,[]);
 await page.close();
}
run(async browser=>{await visit(browser,false);await visit(browser,true)}).catch(error=>{console.error(error);process.exitCode=1});
