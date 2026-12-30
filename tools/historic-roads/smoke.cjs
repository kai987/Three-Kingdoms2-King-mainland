'use strict';
const {chromium}=require('../browser-tests/node_modules/playwright');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const out=process.argv[3]||'build/road-network';
const url=new URL(process.argv[2]||'http://127.0.0.1:18830/');
assert.equal(url.hostname,'127.0.0.1');
fs.mkdirSync(out,{recursive:true});
async function inspect(browser,width,full,year='234-02'){
 const page=await browser.newPage({viewport:{width,height:900},reducedMotion:'reduce',hasTouch:width<500});
 const el=s=>page.locator(s),errors=[];
 page.setDefaultTimeout(10000);
 page.on('pageerror',e=>{errors.push(e.message);console.log(e.message)});
 page.on('response',r=>{if(r.status()>=400)errors.push(r.status()+' '+r.url())});
 page.on('console',m=>{if(m.type()==='error')console.log(m.text().slice(0,150))});
 try{
  await page.addInitScript(()=>localStorage.setItem('three-kingdoms-language','zh-Hant'));
  await page.goto(url.href+'#roads');
  await el('#game-loading-start:enabled').click({timeout:90000});
  await el('#scenario').selectOption('mainland'+year);
  await el('#full-world').setChecked(full);
  await el('input[name=faction][value=shu]').check();
  await el('#campaign-rules').click();
  await el('[data-rules-preset=custom]').click();
  assert.equal(await el('#historic-roads').inputValue(),'on');
  await el('#rule-picker footer button').click();
  await el('#rule-picker').waitFor({state:'detached'});
  await el('#begin').click();
  await el('#map-topics').waitFor({timeout:35000});
  const modal=el('#event-dialog');
  await page.waitForTimeout(550);
  for(let i=0;i<12&&await modal.isVisible();i++){
   for(const key of ['history-back','history-close','skip','next']){
    const next=modal.locator('[data-event-'+key+']');
    if(await next.isVisible()){await next.click();break;}
   }
  }
  await el('#map-roads').click();
  const opts=await el('#historic-select option').evaluateAll(nodes=>nodes.map(n=>n.value).filter(Boolean));
  console.log(year,width,opts.length,opts.join(' '));
  assert.equal(opts.length,(full?43:40)-(year==='234-02'?1:0));
  const dryRuns=await page.evaluate(()=>{
   const rows=Object.entries(globalThis.HistoricSurvey.roads);
   const gis=globalThis.GameMapRegistration.gis;
   return rows.every(([id,[a,b,parts]])=>[[a,b],[b,a]].every(([from,to])=>{
    const d=gis.journey(id,from,to)[0].d;
    return (d.match(/M/g)||[]).length===parts.filter(([w])=>!w).length;
   }));
  });
  assert.ok(dryRuns,'march and closure overlays must skip bridge and ferry gaps in both directions');
  for(const name of opts){
   await el('#historic-select').selectOption(name);
   assert.equal(await el('#shu-roads .traced[data-shu-road]').count(),1);
   assert.ok(await el('#historic-posts circle').count());
   assert.equal(await el('[data-water-trace].traced').count(),Number(name==='ruxu'));
   assert.ok(await el('#historic-itinerary').innerText());
   if(['wuguan','qishan','tangluo','ruxu','xindao','maoniu'].includes(name)){
    await page.waitForTimeout(180);
    await page.screenshot({path:out+'/'+width+'-'+name+'.jpg',quality:86});
   }
  }
  await el('#map-roads').click();
  assert.equal(await el('#shu-roads .traced,#historic-posts').count(),0);
  if(width===1440){
   await el('#city-jump').selectOption('hanzhong');
   await el('#strategy-open').click();
   await el('#strategy [data-tab=posts]').click({timeout:20000});
   const guard=el('[data-order="tangluo-2:guard"]');
   await guard.scrollIntoViewIfNeeded();
   await page.screenshot({path:out+'/posts.jpg',quality:86});
   await guard.click();
   await page.getByRole("button",{name:"確定執行",exact:true}).click();
   await el('#strategy [data-order="tangluo-2:cut"]').click({timeout:18000});
   await page.getByRole("button",{name:"確定執行",exact:true}).click();
   await el('#strategy [data-order="tangluo-2:repair"]').waitFor({timeout:18000});
   await page.keyboard.press('Escape');
   await el('#map-roads').click();
   await el('[data-road-condition="hanzhong:jingzhao:tangluo"]').first().waitFor({state:'attached'});
  }
  assert.deepEqual(errors,[]);
  fs.writeFileSync(out+'/'+width+'-map.json',JSON.stringify({width,full,year,opts,errors},null,2)+'\n');
 }catch(e){
  await page.screenshot({path:out+'/error.jpg'});
  console.log(await el('body').innerText().then(t=>t.slice(-200)));
  throw e;
 }finally{await page.close()}
}
(async()=>{
 const browser=await chromium.launch();
 try{await inspect(browser,1440,true);await inspect(browser,390,false);await inspect(browser,1280,true,'263-05')}
 finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
