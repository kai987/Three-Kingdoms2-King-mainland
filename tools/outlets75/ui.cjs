'use strict';
const {chromium}=require('../browser-tests/node_modules/playwright');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const port=process.argv[2],out='build/outlets75';
async function run(browser,lang,width,height){
 const page=await browser.newPage({viewport:{width,height},hasTouch:width<800});
 const errors=[];
 page.setDefaultTimeout(13000);
 page.on('pageerror',e=>errors.push(e.message));
 const el=k=>page.locator(k);
 try{
  await page.addInitScript(l=>localStorage.setItem('three-kingdoms-language',l),lang);
  await page.goto('http://127.0.0.1:'+port+'/#court');
  await el('#game-loading-start:enabled').click({timeout:60000});
  await el('#scenario').waitFor();
  if(await el('#cancel-setup').isVisible())await el('#cancel-setup').click();
  else await page.keyboard.press('Escape');
  await page.evaluate(async()=>{
   if(!await command('new',{...newCampaignRules(true),scenario:'mainland200-01',faction:'observer',seed:75}))throw Error('new');
   setObserverPlaying(false);setupPreview=null;if(dialog.open)dialog.close();render();
  });
  const picker=el('#observer-faction');
  await picker.waitFor({state:'attached'});
  await picker.selectOption('wei',{force:true});
  const before=await page.evaluate(()=>view.revision);
  const hit=await page.evaluate(()=>{
   const map=document.querySelector('#world-map'),r=map.getBoundingClientRect();
   for(let y=Math.ceil(Math.max(0,r.top))+10;y<Math.min(innerHeight,r.bottom);y+=4){
    for(let x=Math.ceil(Math.max(0,r.left))+10;x<Math.min(innerWidth,r.right);x+=4){
     const el=document.elementFromPoint(x,y);
     const id=el?.dataset.realmHit||el?.dataset.territory;
     if(id&&view.game.cities[id]?.owner==='wu')return {x,y,id};
    }
   }
   return {count:document.querySelectorAll('[data-realm-hit]').length,rect:[r.left,r.top,r.width,r.height],topic:document.querySelector('#stage').dataset.topic};
  });
  console.error(lang,'hit',hit);
  assert(hit.id);
  if(width<800)await page.touchscreen.tap(hit.x,hit.y);else await page.mouse.click(hit.x,hit.y);
  assert.equal(await picker.inputValue(),'wu');
  assert.equal(await page.evaluate(()=>view.game.player),'observer');
  await page.evaluate(()=>renderObserver());
  assert.equal(await picker.inputValue(),'wu');
  assert.equal(before,await page.evaluate(()=>view.revision));
  await page.evaluate(()=>document.querySelector('#observer-enter').click());
  await page.waitForFunction(()=>!busy&&view.game.player==='wu',null,{timeout:60000});
  const revision=await page.evaluate(()=>view.revision);
  assert(await page.evaluate(()=>diplomacyInterface().open()));
  const action=el('#diplomacy-action'),chance=el('#diplomacy-chance');
  await action.selectOption('surrender');
  await el('#diplomacy-target').selectOption('wei');
  const color=()=>chance.locator('strong').evaluate(n=>getComputedStyle(n).color);
  const colors=[await color()];
  const refusal=await chance.innerText();
  assert.match(refusal,/\b0%/);
  await chance.scrollIntoViewIfNeeded();
  await el('[data-diplomacy-dialog]').screenshot({path:out+'/'+lang+'-surrender.png'});
  const ally=await page.evaluate(()=>view.catalog.diplomacy.targets.find(r=>r.actions.alliance)?.id);
  assert(ally);
  await el('#diplomacy-target').selectOption(ally);
  await action.selectOption('alliance');
  const city=await page.evaluate(()=>[...view.catalog.diplomacy.cities].sort((a,b)=>b.envoys.length-a.envoys.length)[0].id);
  await el('#diplomacy-city').selectOption(city);
  const rates=[];
  const ids=await el('#diplomacy-envoy').evaluate(s=>Array.from(s.options,o=>o.value));
  for(const id of [ids[0],ids.at(-1)]){
   await el('#diplomacy-envoy').selectOption(id);
   const rate=await page.evaluate(()=>{
    const get=k=>document.querySelector('#diplomacy-'+k).value;
    const data=view.catalog.diplomacy,city=data.cities.find(c=>c.id===get('city'));
    const score=data.targets.find(t=>t.id===get('target')).score;
    return city.envoys.find(o=>String(o.id)===get('envoy')).chances[score].alliance;
   });
   assert((await chance.innerText()).includes(rate+'%'));rates.push(rate);colors.push(await color());
  }
  assert(new Set(rates).size>1);
  await el('[data-diplomacy-dialog]').screenshot({path:out+'/'+lang+'-chance.png'});
  const rgb=colors.map(x=>x.match(/\d+/g).map(Number));
  assert(rgb[0][0]>rgb[0][1]&&rgb[0][0]<rgb[2][0]);
  assert(rgb[1][1]>rgb[1][0]&&rgb[2][0]>rgb[2][1]);
  const gifts={};
  await action.selectOption('goodwill');
  for(const key of ['gold','grain','treasure']){
   await el('#diplomacy-resource').selectOption(key);
   const info=await el('#diplomacy-city').evaluate((s,k)=>{
    const list=view.catalog.diplomacy.cities;
    return Array.from(s.options,o=>{
     const row=list.find(c=>c.id===o.value);
     const amount=row.available[k];
     if(k!=='treasure'&&amount!==view.game.cities[o.value][k])throw Error('stock');
     return [o.value,o.textContent,amount,row.limits[k]];
    });
   },key);
   assert(info.length>1);
   assert.equal(await el('#diplomacy-city').inputValue(),info[0][0]);
   for(const [i,[id,name,n,cap]] of info.entries()){
    assert(i===0||n<=info[i-1][2]);
    assert(name.endsWith(n.toLocaleString(lang)),name);
    if(i===0||i===info.length-1){
     await el('#diplomacy-city').selectOption(id);
     assert.equal(Number(await el('#diplomacy-amount').getAttribute('max')),cap);
     assert((await chance.innerText()).includes('%'));
    }
   }
   gifts[key]=info;
   if(key==='grain'){
    await el('#diplomacy-city').selectOption(info[0][0]);
    await chance.scrollIntoViewIfNeeded();
    await el('[data-diplomacy-dialog]').screenshot({path:out+'/'+lang+'-goodwill.png'});
   }
  }
  await action.selectOption('bargain');
  if(await el('#exchange-rate').count()){
   assert.match(await el('#exchange-rate').innerText(),/0%/);
   assert.equal(await el('#exchange-rate').evaluate(n=>getComputedStyle(n).backgroundColor),colors[0]);
  }
  await page.evaluate(()=>{dialog.close();openCouncilAt('danyang','family');});
  const field=k=>el('#strategy .family-arrange [name="'+k+'"]');
  await field('method').waitFor({timeout:30000});
  await field('union').selectOption('secondary');
  await field('method').selectOption('treaty');
  const sun=await field('first').evaluate(s=>Array.from(s.options).find(o=>o.textContent.includes('孫策'))?.value);
  assert(sun);
  await field('first').selectOption(sun);
  const candidate=el('[data-match-list="second"] [data-pick]').filter({hasText:/邪馬/}).first();
  await candidate.waitFor();
  await candidate.click();
  assert.doesNotMatch(await candidate.innerText(),/50\*/);
  const number=await candidate.locator('span').nth(2).innerText();
  assert.equal(number,'50');
  assert.doesNotMatch(await el('[data-family-preview]').first().innerText(), /50\*|統率未記載|統率の記録がない/);
  assert.doesNotMatch(await el('[data-match-list="second"]').innerText(), /—/);
  const wedding=el('#strategy .family-arrange [data-score]');
  const weddingRate=await wedding.evaluate(n=>{
   const rate=Number(n.textContent.match(/(\d+)%/)[1]);
   if(n.style.backgroundColor!==GameExchange.rateColor(rate))throw Error('wedding color');
   return rate;
  });
  await el('[data-match-list="second"]').screenshot({path:out+'/'+lang+'-match.png'});
  assert.equal(revision,await page.evaluate(()=>view.revision));
  assert.deepEqual(errors,[]);
  console.log(JSON.stringify({lang,width,height,hit,refusal,ally,rates,colors,gifts,number,weddingRate,errors}));
 }catch(e){
  console.error(errors.slice(0,2),await page.evaluate(()=>[document.querySelector('#dialog')?.innerText.slice(-230),document.querySelector('#observer-faction')?.value]));
  await page.screenshot({path:out+'/error.png'});throw e;
 }finally{await page.close();}
}
(async()=>{
 const browser=await chromium.launch({args:['--enable-unsafe-swiftshader']});
 try{
  if(!process.env.ONLY_MOBILE)await run(browser,'ja',1500,940);
  await run(browser,'zh-Hant',390,844);
 }finally{await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
