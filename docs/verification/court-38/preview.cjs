const assert=require('node:assert/strict');
const {chromium}=require('../../../tools/browser-tests/node_modules/playwright');
const url=process.env.TEST_URL||'http://127.0.0.1:8947/Three-Kingdoms2-King-mainland/';
const out='build/court38';
async function preview(browser,lang,touch){
 const p=await browser.newPage({viewport:{width:1672,height:941},hasTouch:touch,deviceScaleFactor:touch?2:1});
 const errors=[];
 p.on('pageerror',e=>errors.push(e.message));
 p.on('response',r=>{if(r.status()>=400)errors.push(r.url())});
 const el=s=>p.locator(s).first();
 await p.addInitScript(l=>localStorage.setItem('three-kingdoms-language',l),lang);
 await p.goto(url+'#red-fleet');
 await el('#game-loading-start').waitFor({timeout:150000});
 assert.deepEqual(await el('.cover-painting').evaluate(async n=>{await n.decode();return [n.naturalWidth,n.naturalHeight]}),touch?[3840,2160]:[1672,941]);
 await el('#game-loading-start').click();
 await el('#setup-summary').waitFor();
 await p.evaluate(()=>document.fonts.ready);
 assert.equal(await el('#scenario').inputValue(),'mainland208-10');
 const info=()=>el('.setup-summary-copy').innerText();
 const checked=()=>el('[name=faction]:checked').inputValue();
 async function verify(owner){
  assert.equal(await checked(),owner);
  const active=await p.evaluate(()=>[...document.querySelectorAll('[data-territory].selected-realm')].map(n=>n.dataset.faction));
  assert(active.length&&active.every(a=>a===owner),JSON.stringify(active));
  assert.equal(active.length,await p.locator('[data-territory][data-faction="'+owner+'"]').count());
  assert.equal(await el('.setup-summary-copy strong').innerText(),await el('.faction-choice:has(input:checked) .faction-choice-name').innerText());
  console.log(lang,owner,active.length,(await info()).replace(/\s+/g,' '));
 }
 await verify('wu');
 if(lang==='zh-Hant'){
  const text=await info();
  assert.match(text,/孫權/);assert.match(text,/根據地/);assert.match(text,/吳/);assert.match(text,/預備兵/);
  const chapters=await p.locator('.court-chapter').allInnerTexts();
  assert.equal(chapters.length,30);
  assert(chapters.some(s=>s.includes('關羽包圍網')));
  const unconverted=await p.evaluate(()=>[...document.querySelectorAll('.court-chapter,.setup-summary-copy,.faction-choice-heading,.realm-title,#map-names text')].map(n=>n.innerText??n.textContent).filter(t=>t!==GameI18n.traditional(t)));
  assert.deepEqual(unconverted,[]);
  const c=await p.context().newCDPSession(p);
  await c.send('DOM.enable');await c.send('CSS.enable');
  const {root}=await c.send('DOM.getDocument');
  for(const selector of ['[data-chapter="mainland219-07"]>span','.court-seat','.court-cities b','.court-resources [data-resource=troops]','.setup-summary-copy strong']){
   const {nodeId}=await c.send('DOM.querySelector',{nodeId:root.nodeId,selector});
   const {fonts}=await c.send('CSS.getPlatformFontsForNode',{nodeId});
   if(selector.includes('mainland219-07'))assert.deepEqual(fonts.map(f=>f.postScriptName),['CourtInscription-Regular']);
   console.log(selector,fonts.map(f=>f.postScriptName+' '+f.glyphCount).join(', '));
  }
  await c.detach();
  await el('#faction-search').fill('孙权');
  assert.equal(await p.locator('.faction-choice:not([hidden])').count(),1);
 }else assert.match(await info(),/本拠/);
 const svg=el('#world-map');
 const point=(owner,district=false)=>p.evaluate(({owner,district})=>{
  const map=document.querySelector('#world-map'),bounds=map.getBoundingClientRect();
  const ids=new Set([...map.querySelectorAll('[data-territory]')].filter(n=>n.dataset.faction===owner).map(n=>n.dataset.territory));
  for(let y=bounds.top+55;y<bounds.bottom-25;y+=7)for(let x=bounds.left+15;x<bounds.right-15;x+=7){
   const d=document.elementFromPoint(x,y)?.dataset;
   if(d&&ids.has(district?d.district:d.territory))return [x,y];
  }
  throw Error('No visible land for '+owner);
 },{owner,district});
 const click=async(...args)=>{
  const pos=await point(...args);
  if(touch)await p.touchscreen.tap(...pos);else await p.mouse.click(...pos);
 };
 const box=await svg.getAttribute('viewBox');
 const source=await point('wei');
 await p.mouse.move(...source);await p.mouse.down();await p.mouse.move(source[0]+20,source[1]+15,{steps:3});await p.mouse.up();
 assert.equal(await checked(),'wu');
 const moved=await svg.getAttribute('viewBox');assert.notEqual(moved,box);
 await click('wei');await verify('wei');
 assert.equal(await svg.getAttribute('viewBox'),moved);
 assert.equal(await el('#faction-search').inputValue(),'');
 assert.equal(await el('#dialog').isVisible(),false);
 await p.screenshot({path:out+'/map-'+lang+'.png',scale:'css'});
 await el('#map-districts').click();
 await click('wu',true);await verify('wu');
 assert.equal(await el('#map-districts').getAttribute('aria-pressed'),'true');
 assert(await el('#district-value').innerText());
 await el('#map-districts').click();
 await el('#full-world').check();
 await click('wei');await verify('wei');
 await el('#begin').click();
 await el('#district-layer').waitFor({state:'detached',timeout:60000});
 assert.equal(await p.locator('#world-map .selectable-realm,#world-map .selected-realm').count(),0);
 assert.deepEqual(errors,[]);
 await p.close();
}
(async()=>{
 const b=await chromium.launch({channel:'chromium'});
 try{await preview(b,'zh-Hant',false);await preview(b,'ja',true)}finally{await b.close()}
})()
