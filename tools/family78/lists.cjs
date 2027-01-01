// Run on isolated static builds. Every case starts an independent, disposable campaign.
'use strict';
const {chromium}=require('../browser-tests/node_modules/playwright');
const assert=require('node:assert/strict'),fs=require('node:fs');
const [dir,port,phase='after']=process.argv.slice(2);
const baseline=phase==='before';
assert.match(port,/^\d+$/);
async function run(browser,width,locale){
 const mobile=width<600,errors=[],result={width,locale,phase,errors};
 const page=await browser.newPage({viewport:{width,height:mobile?844:930},hasTouch:mobile,isMobile:mobile,
  deviceScaleFactor:mobile?2:1,reducedMotion:'reduce'});
 const q=s=>page.locator(s),field=k=>q('#strategy [name="'+k+'"]');
 const left=q('[data-match-list=first]'),right=q('[data-match-list=second]');
 const submit=q('[data-order=marry]');
 page.on('pageerror',e=>errors.push(e.message));
 page.setDefaultTimeout(20000);
 await page.addInitScript(language=>localStorage.setItem('three-kingdoms-language',language),locale);
 const shot=name=>dir+'/'+phase+'-'+width+'-'+name+'.png';
 const snapshot=()=>page.evaluate(()=>{
  const g=view.game,books=g.extension.command_books.factions[g.player];
  const lists=[...document.querySelectorAll('.match-picker')].map(box=>{
   const select=box.querySelector('select[name]'),pane=box.querySelector('.match-scroll');
   const ids=[...box.querySelectorAll('[data-pick]')].map(e=>e.dataset.pick);
   return {text:box.querySelector('input').value,sort:box.querySelector('select').value,top:pane.scrollTop,
    value:select.value,count:ids.length,synced:ids.join() === [...select.options].map(o=>o.value).join(),
    ordered:[...box.querySelectorAll('[data-pick]')].every((e,i,all)=>!i||
     Number(e.children[2+Number(box.querySelector('select').value)].textContent)<=
     Number(all[i-1].children[2+Number(box.querySelector('select').value)].textContent))};
  });
  return {lists,rev:view.revision,books:books.used,marriages:g.extension.households.couples.length,
   scroll:document.querySelector('.council-content').scrollTop,union:document.querySelector('[name=union]').value,
   method:document.querySelector('[name=method]').value};
 });
 try{
  await page.goto('http://127.0.0.1:'+port+'/#court');
  await q('#game-loading-start:enabled').click({timeout:90000});await q('#scenario').waitFor();
  if(await q('#cancel-setup').isVisible())await q('#cancel-setup').click();else await page.keyboard.press('Escape');
  await page.addLocatorHandler(q('#event-dialog[open]'),async()=>{
   await page.evaluate(()=>(document.querySelector('#event-dialog [data-event-skip]')||document.querySelector('#event-dialog[open] [data-event-next]'))?.click());
  },{noWaitAfter:true});
  assert(await page.evaluate(async()=>command('new',{...newCampaignRules(true),scenario:'mainland208-10',faction:'wei',seed:2026})));
  await page.evaluate(()=>{setupPreview=null;if(dialog.open)dialog.close();selectedCity='wei';render();openCouncilAt('wei','family');});
  await field('first').waitFor();
  await left.locator('input').fill('安');
  await left.locator('.match-bar select').selectOption('1');
  await field('first').selectOption('30');
  await right.locator('input').fill('子');
  await right.locator('.match-bar select').selectOption('2');
  await field('second').selectOption('clerk-000042');
  result.sizes=await page.evaluate(()=>{
   const preview=document.querySelector('[data-family-preview]');
   const officer=preview.querySelector('.officer-portrait').outerHTML;
   const clerk=preview.querySelector('.civil-staff-portrait').outerHTML;
   const data={},panel=document.createElement('div');
   panel.style.cssText='position:fixed;left:0;top:0;visibility:hidden';
   const measure=element=>[...element.querySelectorAll('.portrait-frame,.civil-staff-portrait,.event-staff-face,.dialogue-role,.kin-monogram')].map(e=>{
    const box=e.getBoundingClientRect();return [box.width,box.height];
   });
   data.marriage=measure(preview);
   // Exercise the actual portrait renderers together in their other production containers.
   document.body.append(panel);
   for(const compact of [false,true]){
    panel.innerHTML=GameDialogue.html([{personId:'san14-candidate-0031',name:'閻柔'},{portrait:'clerk-10',name:'呂廣蓮'},{role:'clerk',name:'文吏'}],{compact});
    data[compact?'compact':'dialogue']=measure(panel);
   }
   panel.innerHTML='<figure class="event-person">'+GamePortraits.html('san14-candidate-0031','閻柔',{size:'duel'})+
    '</figure><figure class="event-person">'+GamePortraits.civilHtml('clerk-10','呂廣蓮',{className:'event-staff-face'})+'</figure>';
   data.event=measure(panel);
   panel.innerHTML='<div id="kin-tree"><button aria-current="true" data-person-key="30">'+officer+
    '</button><button data-person-key="clerk-000042">'+clerk+'</button><span class="kin-monogram">甘</span></div>';
   data.lineage=measure(panel);
   panel.remove();return data;
  });
  await q('[data-family-preview]').screenshot({path:shot('portraits')});
  result.overflow=await q('.match-picker,.match-scroll,.match-line,.council-content,[data-family-preview]').evaluateAll(
   list=>list.filter(e=>e.scrollWidth>e.clientWidth+2).map(e=>e.className).slice(0,4));
  await submit.scrollIntoViewIfNeeded();
  await page.evaluate(()=>document.querySelectorAll('.match-scroll').forEach(s=>s.scrollTop=38));
  result.before=await snapshot();
  assert.equal(await submit.isDisabled(),false);
  await submit.click();await q('#order-confirm-cancel').click();
  result.cancelled=await snapshot();
  assert.equal(result.cancelled.rev,result.before.rev);
  assert.deepEqual(result.cancelled.lists,result.before.lists);
  await submit.click();await q('#order-confirm-accept').click();
  await page.waitForFunction(v=>!busy&&view.revision>v&&document.querySelector('[name=first]'),result.before.rev);
  await field('first').waitFor();
  result.after=await snapshot();
  const a=result.after,b=result.before;
  assert.equal(a.books,b.books+1);
  assert.equal(a.marriages,b.marriages+1);
  assert.equal(a.rev,b.rev+1);
  for(const id of ['30','clerk-000042'])assert.equal(await q('[data-pick="'+id+'"]').count(),0);
  if(!baseline){
   for(const [key,sizes] of Object.entries(result.sizes)){
    assert(sizes.length>=2&&sizes[0][0]>0&&sizes.every(([w,h])=>w===h&&w===sizes[0][0]),key+' '+JSON.stringify(sizes));
   }
   assert.deepEqual(result.overflow,[]);
   for(const [i,list] of a.lists.entries()){
    assert.equal(list.sort,b.lists[i].sort);
    assert.equal(list.text,b.lists[i].text);
    assert.equal(list.top,b.lists[i].top);
    assert(list.synced&&list.ordered&&list.count>0);
   }
   assert.equal(a.lists[0].count,b.lists[0].count-1);
   assert.equal(a.union,b.union);assert.equal(a.method,b.method);
   assert.equal(await q('[data-loss-windows] tbody tr').count(),12);
   await q('[name=bond-city]').selectOption({index:1});
   await q('[name=bond-filter]').selectOption({index:1});
   const seat=await field('bond-city').inputValue(),filter=await field('bond-filter').inputValue();
   await q('[data-order=bond_action][data-op=visit]').click();
   await q('#order-confirm-accept').click();
   await page.waitForFunction(v=>!busy&&view.revision>v&&document.querySelector('[name=bond-filter]'),a.rev);
   result.visit=await snapshot();
   assert.equal(await field('bond-filter').inputValue(),filter);
   assert.equal(await field('bond-city').inputValue(),seat);
   assert.deepEqual(result.visit.lists,a.lists);
   assert.equal(result.visit.books,a.books+1);
   await q('#dialog-language').selectOption(locale==='ja'?'zh-Hant':'ja');
   await page.waitForFunction(l=>document.querySelector('#strategy')?.dataset.l10nNative!==l,locale);
   assert.equal(await left.locator('.match-bar select').inputValue(),'1');
   assert.equal(await right.locator('.match-bar select').inputValue(),'2');
   assert.equal(await left.locator('input').inputValue(),'安');
   assert.equal(await right.locator('input').inputValue(),'子');
   result.localeChanged=true;
  }
  assert.deepEqual(errors,[]);
  console.log(phase,width,result.sizes,JSON.stringify([b.lists,a.lists]));
 }catch(error){
  result.failure=error.message;
  await page.screenshot({path:shot('error')});
  throw error;
 }finally{
  fs.writeFileSync(dir+'/'+phase+'-'+width+'.json',JSON.stringify(result,null,2)+'\n');
  await page.close();
 }
}
(async()=>{
 const browser=await chromium.launch({channel:'chromium'});
 try{for(const [w,l] of [[1440,'ja'],[390,'zh-Hant']])await run(browser,w,l);}
 finally{await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1});
