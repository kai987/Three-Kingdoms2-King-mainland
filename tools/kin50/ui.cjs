// Only run on an isolated local server. This starts disposable campaigns.
'use strict';
const {chromium}=require('../browser-tests/node_modules/playwright');
const assert=require('node:assert/strict');
const port=process.argv[2]||'18947';
const dir='build/kin50/';
async function run(browser,locale,skin,width,height){
 const page=await browser.newPage({viewport:{width,height},reducedMotion:'reduce'});
 const el=s=>page.locator(s),errors=[],result={locale,skin,width,height,errors};
 page.on('pageerror',e=>{errors.push(e.message);console.error(e.message);});
 page.setDefaultTimeout(30000);
 await page.addInitScript(l=>localStorage.setItem('three-kingdoms-language',l),locale);
 try{
 // Instrument only local function entry, leaving application state and outputs untouched.
 await page.route('**/strategy.js*',async route=>{
  const response=await route.fetch();
  const body=(await response.text()).replace('function historicalPartners(data){',
   'function historicalPartners(data){globalThis.indexCount=(globalThis.indexCount||0)+1;')
   .replace('function expectedTalent(x,y){',
    'function expectedTalent(x,y){globalThis.statCount=(globalThis.statCount||0)+1;');
  await route.fulfill({response,body});
 });
 await page.goto('http://127.0.0.1:'+port+'/#'+skin);
 await el('#game-loading-start:enabled').click({timeout:90000});
 await el('#scenario').waitFor({timeout:65000});
 const selected=el('#inspector button.court-chapter[aria-pressed=true]').first();
 await selected.waitFor();
 const weight=node=>[node.querySelector('span'),node.querySelector('b')].map(n=>getComputedStyle(n).fontWeight);
 result.scenario=await selected.evaluate(weight);
 assert.deepEqual(result.scenario,['400','400']);
 assert.deepEqual(result.scenario,await el('#inspector button.court-chapter[aria-pressed=false]').first().evaluate(weight));
 assert.match(await selected.evaluate(n=>getComputedStyle(n,'::before').content),/✓/);
 await selected.scrollIntoViewIfNeeded();
 await page.screenshot({path:dir+'chapter-'+locale+'.png'});
 if(await el('#cancel-setup').isVisible())await el('#cancel-setup').click();
 else await page.keyboard.press('Escape');
 const init=await page.evaluate(async()=>{const opts=newCampaignRules(true);delete opts.opening_marriages;return command("new",{...opts,scenario:"mainland208-10",faction:"shu",seed:2026});});
 assert(init);
 await page.addLocatorHandler(el('#event-dialog[open]'),async()=>{
  await page.evaluate(()=>(document.querySelector('#event-dialog [data-event-skip]')||document.querySelector('#event-dialog[open] [data-event-next]'))?.click());
 },{noWaitAfter:true});
 const origin=await page.evaluate(()=>{setupPreview=null;if(dialog.open)dialog.close();selectedCity='jiangxia';render();return selectedCity;});
 const posts=[];
 page.on('request',r=>{if(r.url().includes('/api/command'))posts.push(r.postDataJSON());});
 await page.evaluate(()=>openCouncilAt('jiangxia','family'));
 const field=k=>el('#strategy [name="'+k+'"]');
 await field('method').waitFor();
 const left=el('[data-match-list=first]'),right=el('[data-match-list=second]');
 const sort=right.locator('.match-bar select'),search=right.locator('input');
 const counters=()=>page.evaluate(()=>[globalThis.indexCount,globalThis.statCount]);
 async function pick(box,id){
  const row=box.locator('[data-pick="'+id+'"]');
  if(!await row.count())throw Error('Missing candidate '+id+': '+await box.locator('[data-pick]').evaluateAll(a=>a.map(r=>[r.dataset.pick,r.querySelector('b').textContent])));
  await row.click({timeout:6000});
 }
 const rows=()=>right.locator('[data-pick]').evaluateAll(list=>list.map(row=>({
  id:row.dataset.pick,hist:!!row.querySelector('[data-historical]'),
  forecast:row.querySelector('.match-forecast').textContent,
  martial:Number(row.children[3].textContent),selected:row.getAttribute('aria-pressed')==='true'
 })));
 async function check(id){
  const data=await rows();
  assert(data.length);
  const keys=await field('second').locator('option').evaluateAll(opts=>opts.map(o=>o.value));
  assert.deepEqual(keys,data.map(r=>r.id));
  if(id)assert.equal(keys[0],id);
  if(id)assert(data[0].hist);
  assert.equal(await field('second').inputValue(),keys[0]);
  assert(data[0].selected);
  const score=r=>Number(r.forecast.match(/[\d.]+$/)[0]);
  for(let i=1;i<data.length;i++){
   const a=data[i-1],b=data[i];
   if(a.hist&&b.hist){
    const year=row=>Number(row.forecast.match(/[0-9]{3}/)[0]);
    assert(year(a)<=year(b));
   }else assert(a.hist||!b.hist&&score(a)>=score(b));
  }
  assert((await el('.child-forecast').innerText()).includes(score(data[0]).toFixed(1)));
  assert.equal(await right.locator('.match-scroll').evaluate(e=>e.scrollTop),0);
  return {count:data.length,first:keys[0],label:data[0].forecast};
 }
 if(await field('first').inputValue()==='248')await pick(left,'439');
 const before=await counters();
 await pick(left,'248');
 result.huang=await check('439');
 assert.equal(result.huang.count,50);
 const top=(await rows()).slice(0,3);
 result.next=top.slice(1).map(({id,forecast})=>({id,forecast}));
 assert.match(top[0].forecast,/387\.0$/);
 assert.match(top[1].forecast,/402\.3$/);
 assert(!top[1].hist);
 const after=await counters();
 assert.equal(after[0],1);
 result.counts={indices:after[0],statCalls:after[1]-before[1]};
 assert.equal(result.counts.statCalls,result.huang.count*5);
 const alt=(await rows()).at(-1);
 await pick(right,alt.id);
 await sort.selectOption('1');
 const manual=await rows();
 assert(manual.every((r,i)=>!i||r.martial<=manual[i-1].martial));
 assert.equal(await field('second').inputValue(),alt.id);
 await search.fill('___absent___');
 assert.equal((await rows()).length,0);
 assert.equal(await el('.child-forecast').count(),0);
 await search.fill('');
 assert.deepEqual(await counters(),after);
 await pick(left,'439');
 assert.equal(await sort.inputValue(),'');
 result.zhuge=await check('248');
 assert.equal(result.zhuge.count,4);
 assert.equal(await counters().then(v=>v[0]),1);
 await pick(left,'999');
 const other=(await rows()).find(r=>r.id!=='248');
 assert(other);
 await pick(right,other.id);
 await sort.selectOption('age');
 await search.fill(await right.locator('[data-pick="'+other.id+'"] b').textContent());
 await pick(left,'439');
 assert.equal(await search.inputValue(),'');
 assert.deepEqual(await check('248'),result.zhuge);
 await pick(left,'248');
 result.overflow=await right.evaluate(box=>['.match-scroll','.match-bar'].map(k=>{
  const el=box.querySelector(k);return el.scrollWidth-el.clientWidth;
 }));
 await right.scrollIntoViewIfNeeded();
 const hover=right.locator('[data-pick="146"]');
 await hover.hover();
 result.hover=await hover.evaluate(node=>{
  const style=getComputedStyle(node);
  return [style.color,style.filter];
 });
 assert.deepEqual(result.hover,['rgb(48, 38, 22)','none']);
 await page.mouse.move(0,0);
 await page.screenshot({path:dir+locale+'.png'});
 const picked=right.locator('button.match-line[aria-pressed=true]');
 result.weights=await picked.evaluate(node=>[node,...node.querySelectorAll('span,b,small')].map(n=>getComputedStyle(n).fontWeight));
 assert(result.weights.every(w=>w==='400'),result.weights.join(','));
 const client=await page.context().newCDPSession(page);
 await client.send('DOM.enable');await client.send('CSS.enable');
 await picked.evaluate(async node=>{
  const sample=document.createElement('b');sample.id='audit-font';
  sample.style.cssText='position:absolute;left:0;top:0;white-space:nowrap';
  sample.textContent='顧俊璇沈承芳龔明韻沈明綾';
  node.append(sample);sample.getBoundingClientRect();await document.fonts.ready;
 });
 const {root}=await client.send('DOM.getDocument');
 const {nodeId}=await client.send('DOM.querySelector',{nodeId:root.nodeId,selector:'#audit-font'});
 const {fonts}=await client.send('CSS.getPlatformFontsForNode',{nodeId});
 result.screenshotNames=fonts;
 assert(fonts.every(f=>f.isCustomFont),JSON.stringify(fonts));
 assert.equal(fonts.reduce((a,b)=>a+b.glyphCount,0),12);
 await el('#audit-font').evaluate(e=>e.remove());
 const strong=el('.bond-list li strong').first();
 await strong.scrollIntoViewIfNeeded();
 result.relationship=await strong.evaluate(node=>[node,node.nextElementSibling].map(n=>getComputedStyle(n).color));
 assert.deepEqual(result.relationship,['rgb(99, 52, 25)','rgb(73, 54, 33)']);
 await page.screenshot({path:dir+'bond-'+locale+'.png'});
 assert(result.overflow.every(n=>n<=1));
 await el('#dialog-language').selectOption(locale==='ja'?'zh-Hant':'ja');
 const switched=await check('439');
 assert.notEqual(switched.label,result.huang.label);
 assert.equal(await field('first').inputValue(),'248');
 for(const box of [left,right]){
  assert(await box.locator('.match-scroll').isVisible());
  assert(await box.locator('.match-bar').isVisible());
 }
 await pick(left,'951');
 const history=(await rows()).filter(r=>r.hist);
 assert.deepEqual(history.map(r=>r.id),['162','791']);
 result.multiple=await check('162');
 await field('method').selectOption('treaty');
 result.diplomatic=await check('564');
 await pick(left,'146');
 result.sworn=await check();
 assert(!result.sworn.label.includes('配偶'));
 assert.match(await el('[data-negotiation]').innerText(),/君主結義|君主の義兄弟/);
 await field('method').selectOption('seek');
 assert(await right.isHidden());
 assert.equal(await el('.child-forecast').count(),0);
 assert.equal(posts.length,0);
 result.orders=posts.length;
 // A normal campaign with the current register, including an ended historical marriage.
 const ready=await page.evaluate(async()=>{
  if(dialog.open)dialog.close();
  const ok=await command('new',{...newCampaignRules(true),scenario:'mainland202-06',faction:'wei',seed:2026});
  if(!ok)return false;
  setupPreview=null;if(dialog.open)dialog.close();selectedCity='yingchuan';render();
  await openCouncilAt('yingchuan','family');
  return true;
 });
 assert(ready);
 await field('bond-filter').selectOption('520');
 const visible=el('.bond-list li:not([hidden])');
 await visible.first().scrollIntoViewIfNeeded();
 result.wei=await visible.evaluateAll(rows=>rows.map(r=>[r.dataset.bondA,r.dataset.bondB,r.querySelector('strong').textContent]));
 const checkWei=(id,value)=>assert(result.wei.some(([a,b,text])=>[a,b].includes(id)&&text.includes(value)),JSON.stringify(result.wei));
 checkWei('525','95');
 checkWei('815','80');
 checkWei('163','80');
 checkWei('1254','5');
 assert(result.wei.some(([a,b,text])=>/前配偶|元配偶者/.test(text)&&text.includes('5')));
 await page.screenshot({path:dir+'wei-'+locale+'.png'});
 result.contrast=[];
 for(const selector of ['strong','small']){
  const text=visible.first().locator(selector);
  const ink=await text.evaluate(n=>getComputedStyle(n).color);
  await text.scrollIntoViewIfNeeded();
  const clip=await text.boundingBox();
  await text.evaluate(n=>n.style.setProperty('visibility','hidden','important'));
  const input=await page.screenshot({clip});
  await text.evaluate(n=>n.style.removeProperty('visibility'));
  const measured=JSON.parse(require('node:child_process').execFileSync('python3',['tools/kin50/contrast.py',ink],{input}));
  result.contrast.push({selector,ink,...measured});
  assert(measured.minimum>=4.5,JSON.stringify(result.contrast));
 }
 assert.deepEqual(errors,[]);
 console.log(JSON.stringify(result));
 }catch(e){
  await page.screenshot({path:dir+'error.png'});
  console.error(await page.evaluate(()=>[document.querySelector('dialog[open]')?.innerText?.slice(-360),document.querySelector('#notice')?.textContent,view?.game?.phase,view?.catalog?.scenario_id]));
  throw e;
 }finally{await page.close();}
}
(async()=>{
 const browser=await chromium.launch({channel:'chromium',headless:true});
 try{
  await run(browser,'ja','court',1440,900);
  await run(browser,'zh-Hant','oil',390,844);
 }finally{await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
