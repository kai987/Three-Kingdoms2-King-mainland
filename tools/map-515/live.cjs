'use strict';
const {run,assert,fs,frame}=require('../../docs/verification/map-400/browser.cjs');
const url='http://127.0.0.1:'+(process.env.PORT||8976)+'/Three-Kingdoms2-King-mainland/';
const out='docs/verification/map-515/';
const galleryUrl='http://127.0.0.1:8977/map515/';
const snapshot=()=> {
 const towns={},ports={},missing=[];
 for(const el of document.querySelectorAll('#world-map [data-city] use.fort-walls, #world-map use[data-landing]')){
  const id=el.closest('[data-city]')?.dataset.city,port=el.dataset.landing;
  const region=port?RegionalArt.port(port):RegionalArt.town(id);
  const ref=el.getAttribute('href');
  if(!region)continue;
  const box=el.getBBox();
  if(!document.getElementById(ref.slice(1))||!(box.width>0&&box.height>0)||!ref.startsWith((port?'#port-':'#town-')+region))missing.push([id||port,ref]);
  if(port)ports[port]=ref;
  else towns[id]=ref;
 }
 return {towns,ports,missing};
};
async function visit(browser,mobile){
 const tag=mobile?'touch':'desktop',errors=[],thumbs=[];
 const page=await browser.newPage({viewport:mobile?{width:880,height:430}:{width:1440,height:930},reducedMotion:'reduce',isMobile:mobile,hasTouch:mobile});
 page.on('pageerror',e=>{errors.push(e.message);console.error(e.stack?.slice(0,350))});
 page.on('request',r=>{if(r.url().includes('/thumb/'))thumbs.push(r.url())});
 page.on('response',r=>{if(r.status()>=400)errors.push(r.url())});
 await page.addInitScript(()=>localStorage.setItem('three-kingdoms-language','zh-Hant'));
 await page.goto(url+'?map5='+(mobile?'selenga':'kushan')+'&full=1#red-fleet');
 await page.locator('#game-loading-start').click({timeout:160000});
 await page.waitForSelector('#full-world',{state:'attached',timeout:25000});
 await page.waitForTimeout(850);
 const preview=await page.evaluate(snapshot);
 console.log(tag, Object.keys(preview.towns).length,Object.keys(preview.ports).length,preview.missing.slice(0,3),errors.slice(0,3));
 fs.writeFileSync(out+tag+'.json',JSON.stringify(preview,null,1)+'\n');
 await page.locator('#map-fullscreen').click();
 for(const id of mobile?['selenga','matsura']:['purusa','mathura','orkhon','yamatai','oceo']){
  await page.evaluate(key=>{
   const point=cityPoint(setupPreview.map_cities.find(c=>c.id===key));
   mapNavigation.focus(...point,24);
  },id);
  await page.evaluate(frame);await page.waitForTimeout(750);
  await page.screenshot({path:out+tag+'-'+id+'.jpg',quality:91});
 }
 await page.locator('[data-map-panel=exit]').evaluate(el=>el.click());
 const faction=mobile?'realm_selenga':'realm_taxila';
 await page.locator('input[name=faction][value="'+faction+'"]').evaluate(el=>el.click());
 await page.evaluate(()=>{document.querySelector('#seed').value='2026';document.querySelector('#begin').click()});
 await page.waitForFunction(()=>!!view.game&&!busy,null,{timeout:45000});
 await page.waitForTimeout(600);
 const playing=await page.evaluate(snapshot);
 console.log(tag,'live',Object.keys(playing.towns).length,Object.keys(playing.ports).length,playing.missing.slice(0,3),errors.slice(0,3));
 const art=await page.evaluate(async()=>{
  const host=document.createElement('div');
  document.body.appendChild(host);
  host.innerHTML=['san14-candidate-0521',Object.keys(OfficerPaintings)[30],'historical-ma-yong-longxi','world-selenga-guard'].map(id=>
   ['detail','roster','battle','library','duel'].map(size=>GamePortraits.html(id,id,{size})).join('')).join('');
  const images=[...host.querySelectorAll('img')];
  for(const el of images){el.loading='eager';await el.decode()}
  const report=[images.length,new Set(images.map(el=>el.currentSrc)).size,images.filter(el=>getComputedStyle(el).transform!=='none').length];
  host.remove();
  return report;
 });
 console.log(tag,'test images, URLs and head crops',art);
 assert.deepEqual(art,[20,4,12]);assert.deepEqual(errors,[]);assert.deepEqual(thumbs,[]);
 for(const state of [preview,playing]){
  assert(state.towns.purusa&&state.towns.selenga&&state.towns.guonei);
  assert.match(state.towns.mathura,/^#town-mathura-/);
  assert.match(state.towns.taxila,/^#town-taxila-/);
  assert.deepEqual(state.missing,[]);
  assert(Object.keys(state.towns).length===70);
  assert.equal(Object.keys(state.ports).length,26);
 }
 await page.close();
}
async function gallery(browser){
 const page=await browser.newPage({viewport:{width:1240,height:822}});
 const errors=[];
 page.on('response',r=>{if(r.status()>=400)errors.push(r.url())});
 page.on('pageerror',e=>errors.push(e.message));
 await page.goto(galleryUrl);
 for(const id of ['people','icons','reigns']){
  await page.locator('#'+id).click();
  await page.evaluate(async()=>{await Promise.all([...document.images].map(el=>{el.loading='eager';return el.decode()}))});
  await page.screenshot({path:out+'gallery-'+id+'.jpg',quality:91});
 }
 await page.locator('#people').click();
 await page.locator('input').fill('韩忠');
 const unique=await page.locator('article').count();
 console.log('韩忠',unique,errors.slice(0,3));
 assert(unique>=2);assert.deepEqual(errors,[]);
 await page.close();
}
run(async browser=>{await gallery(browser);for(const mobile of [false,true])await visit(browser,mobile)});
