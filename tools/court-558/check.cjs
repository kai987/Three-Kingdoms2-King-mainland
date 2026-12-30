'use strict';
const {chromium}=require('../browser-tests/node_modules/playwright');
const {mkdirSync}=require('node:fs');
const assert=require('node:assert/strict');
const out=process.argv[3]||'build/m559';
mkdirSync(out,{recursive:true});
(async()=>{
 const browser=await chromium.launch({channel:'chromium',headless:true,args:['--num-raster-threads=1']});
 const page=await browser.newPage({viewport:{width:1920,height:1020},locale:'ja-JP',reducedMotion:'reduce'});
 const errors=[],old=[],q=s=>page.locator(s);
 page.on('pageerror',e=>errors.push(e.message));
 page.on('response',r=>{if(r.status()>=400)errors.push([r.url(),r.status()]);});
 page.on('request',r=>{if(/\/assets\/(portraits|civil-staff)\//.test(r.url()))old.push(r.url());});
 async function shot(id,target){
  const item=target?q(target):page;
  await item.screenshot({path:out+'/'+id+'.jpg',quality:88,timeout:8000});
 }
 try{
  page.setDefaultTimeout(20000);
  await page.goto(process.argv[2]);
  await q('#game-loading-start:enabled').click({timeout:105000});
  await q('#begin:enabled').waitFor();
  await page.evaluate(()=>GameI18n.setLocale('ja'));
  await q('#scenario').selectOption('mainland227-02');
  await q('input[name=faction][value=shu]').check();
  await q('#begin').click();
  await q('#event-dialog[open]').waitFor({timeout:55000});
  const skip=q('[data-event-skip]');
  await (await skip.count()?skip:q('[data-event-next]')).click();
  await q('#event-dialog[open]').waitFor({state:'hidden'});
  await q('#inspector>.court-city').waitFor();
  const wharves=await page.evaluate(()=>[...document.querySelectorAll('[data-map-wharf]')].map(el=>{
   const c=el.querySelector('circle'),p=c.getCTM(),v=el.ownerSVGElement.getScreenCTM();
   return [el.dataset.mapWharf,Number((2*c.r.baseVal.value*p.a/v.a).toFixed(3)),c.getAttribute('pointer-events')];
  }));
  console.log('wharves',wharves);
  assert.equal(wharves.length,6);
  assert(wharves.every(([,d,p])=>d>0&&d<=3.6&&p==='fill'));
  await q('[data-map-wharf="wharf-fuling"]').press('Enter');
  await q('#dialog [data-infrastructure]').waitFor();
  await page.keyboard.press('Escape');
  await q('#dialog[open]').waitFor({state:'hidden'});
  // Only replace the presentation of the meter, using a copy of its ledger.
  for(const [width,height,language] of [[1920,1020,'ja'],[1500,820,'zh-Hant'],[1536,900,'ja'],[1280,800,'ja'],[390,844,'ja'],[390,844,'zh-Hant']]){
   await page.setViewportSize({width,height});
   await page.evaluate(language=>GameI18n.setLocale(language),language);
   await page.evaluate(()=>document.fonts.ready);
   const id=width+'-'+language;
   for(const zero of [false,true]){
    await page.evaluate(({zero,language})=>{
     const owner=view.game.player,books=view.catalog.command_books,row=books.factions[owner];
     const copy={game:view.game,catalog:{command_books:{...books,factions:{[owner]:zero?{...row,used:row.total,remaining:0}:row}}}};
     document.querySelector('#inspector>.command-books').outerHTML=GameCommandBooks.html(copy,{locale:language});
    },{zero,language});
    await page.waitForTimeout(220);
    const box=await page.evaluate(()=>{
     const one=s=>document.querySelector(s),meter=one('#inspector>.command-books'),resources=one('#inspector>.resources');
     const all=[...resources.querySelectorAll('dt'),meter],pseudo=all.map(el=>getComputedStyle(el,'::before'));
     const r=el=>el.getBoundingClientRect(),last=one('.command-books [data-locale-only]:not([hidden]) .command-ended');
     const bar=r(one('.topbar-heading')),words=r(meter.querySelector('span:not([hidden])'));
     return {anchored:getComputedStyle(meter).position==='fixed',icons:pseudo.filter(s=>s.display!=='none'&&s.backgroundImage!=='none').length,
      gap:pseudo.map(s=>s.marginRight),spill:Math.max(0,meter.scrollWidth-meter.clientWidth,resources.scrollWidth-resources.clientWidth),
      over:Math.round(Math.max(0,(last?r(last):words).bottom-bar.bottom)),date:Math.round(r(one('#date')).bottom-r(meter).top)};
    });
    console.log(id,zero?'spent':'open',JSON.stringify(box));
    if(zero&&width>=1500)await shot(id+'-spent','.topbar-heading');
    if(!zero&&width===1920)await shot(id+'-normal','.topbar-heading');
    assert.equal(box.icons,4);
    assert(box.spill<3);
    assert.equal(new Set(box.gap).size,1);
    if(box.anchored)assert(box.over<=1&&box.date<=1);
   }
   await page.evaluate(lang=>GameCanals.open((a,b)=>lang==='ja'?b:a,{year:184,month:2,day:1}),language);
   await q('#canal-book[open]').waitFor();
   const bad=await q('#canal-book [data-work]').evaluateAll(els=>els.filter(b=>b.scrollHeight>b.clientHeight+1||b.scrollWidth>b.clientWidth+1).map(b=>b.textContent));
   console.log('canals',id,await q('#canal-book [data-work]').count(),bad);
   if(width===1920||width===390)await shot(id+'-canal','#canal-book');
   assert.equal(await q('#canal-book [data-work]').count(),14);
   assert.deepEqual(bad,[]);
   await page.keyboard.press('Escape');
   await q('#canal-book').waitFor({state:'detached'});
  }
  await page.setViewportSize({width:1150,height:790});
  await page.evaluate(()=>{
   const dialog=document.querySelector('#event-dialog');
   const lines=[{role:'clerk',personId:'clerk-000001',portrait:'clerk-01',name:'邵永恭',text:'この都市で任務にあたります。'},
    {role:'clerk',name:'書記',text:'候補者として記録しました。'},{role:'messenger',name:'伝令',text:'出陣の準備が整いました。'}];
   dialog.innerHTML='<section class="event-overlay">'+GameDialogue.html(lines,{language:'ja'})+'</section>';
   dialog.showModal();
  });
  await page.waitForFunction(()=>document.querySelector('#event-dialog img')?.naturalWidth>0);
  const art=await q('.dialogue-exchange .dialogue-role').evaluateAll(els=>els.map(e=>[e.textContent,getComputedStyle(e).backgroundImage]));
  console.log(art);assert(art.length>=2&&art.every(([txt,url])=>!txt&&url.includes('/court/people/')));
  await shot('dialogue','#event-dialog .dialogue-exchange');
  console.log('archive requests',old,'errors',errors);
  assert.deepEqual(old,[]);assert.deepEqual(errors,[]);
 }catch(e){await shot('failed').catch(()=>{});throw e;}
 finally{await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
