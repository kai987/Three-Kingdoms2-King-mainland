'use strict';
const assert=require('node:assert/strict');
const {chromium}=require('../browser-tests/node_modules/playwright');
const out='build/kin53/';
async function run(browser,locale,skin,width,height){
 const page=await browser.newPage({viewport:{width:1440,height:900},reducedMotion:'reduce'});
 page.setDefaultTimeout(12000);
 const errors=[],el=s=>page.locator(s),name=skin+'-'+width;
 page.on('pageerror',e=>errors.push(e.message));
 await page.addInitScript(l=>localStorage.setItem('three-kingdoms-language',l),locale);
 try{
  await page.goto('http://127.0.0.1:'+process.argv[2]+'/#'+skin);
  await el('#game-loading-start:enabled').click({timeout:90000});
  await el('#scenario').waitFor({timeout:60000});
  if(await el('#cancel-setup').isVisible())await el('#cancel-setup').click();
  else await page.keyboard.press('Escape');
  await el('#load').click();
  await el('#save-file').setInputFiles(out+'spectator.tk2.json');
  await page.waitForFunction(()=>!busy&&view?.game?.player==='observer'&&!dialog.open);
  await el('#observer-status').waitFor();
  assert.equal(await el('#open-road-safety').count(),0);
  await page.setViewportSize({width,height});
  const baseline=await page.evaluate(()=>view.revision);
  // Open the real automatic presenter using a display-only copy of the observer view.
  const start=await page.evaluate(()=>{
   const item={id:1,kind:'historical_guandu',year:200,month:1,day:1,turn:1,person_ids:['san14-candidate-0521'],
    city_ids:['qiao'],factions:['wei','yuan_shao'],audience:'world',details:{}};
   const v=structuredClone(view);
   v.game.extension.events={items:[item],next_id:2};
   gameEvents.observe(v,{newGame:true});return performance.now();
  });
  const badge=el('[data-event-countdown]');
  await badge.waitFor({timeout:8000});
  const initial=await badge.innerText();
  assert.match(initial,/^10/);
  await page.locator('#event-dialog .event-panorama img').evaluate(img=>img.decode());
  await page.screenshot({path:out+name+'-timer.jpg',quality:86});
  await el('#event-dialog[open]').waitFor({state:'hidden',timeout:13500});
  const elapsed=Math.round(await page.evaluate(()=>performance.now())-start);
  assert(elapsed>=10000&&elapsed<12000,elapsed);
  assert.equal(await page.evaluate(()=>view.revision),baseline);
  // Simulated nine-child family, intentionally out of order in the source.
  await page.evaluate(()=>{
   const v={revision:1,game:{year:204,officers:{},extension:{households:{couples:[
    {parents:[951,162],start:2244,secondary:true},{parents:[951,791],start:2256}
   ],children:{}}}},catalog:{library:[]}};
   for(const id of [951,162,791])v.game.officers[id]={person_id:'san14-candidate-'+String(id+1).padStart(4,'0'),alive:true};
   const names=['劉成蓮','劉成妍','劉宏安','劉守綾','劉伯音','劉景雲','劉紹昭','劉宏瑤','劉俊良'];
   const people={};
   for(const i of [8,1,0,5,7,4,2,6,3]){
    const key='child-'+i;
    people[key]={name:names[i],portrait:'clerk-'+String([8,9,1,10,11,12,13,14,2][i]).padStart(2,'0'),gender:[2,8].includes(i)?'male':'female',alive:true};
    v.game.extension.households.children[key]={pair:i<5?1:0,birth:2371+i*9,birth_phase:1};
   }
   GameLineage.open({view:v,preview:null,dialog,openDialog,current:()=>v,key:'child-6',mode:'campaign',
    request:async()=>({revision:v.revision,people}),restore(){},profile(){},faction:()=>''});
  });
  const root=el('#kin-tree'),card=i=>el('.kin-canvas [data-person-key="child-'+i+'"]');
  await card(6).waitFor({timeout:10000});
  await page.evaluate(async()=>{
   await document.fonts.ready;
   const images=[...document.querySelectorAll('#kin-tree img')];
   for(const img of images)img.loading='eager';
   await Promise.all(images.map(img=>img.decode()));
  });
  const order=()=>el('.kin-canvas [data-person-key^="child-"]').evaluateAll(nodes=>
   nodes.sort((a,b)=>a.offsetLeft-b.offsetLeft).map(p=>p.dataset.personKey));
  assert.deepEqual(await order(),Array.from({length:9},(_,i)=>'child-'+i));
  assert.equal(await root.locator('.kin-sib-mother').count(),1);
  assert.match(await root.locator('.kin-sib-mother').innerText(),/糜氏/);
  assert.equal(await root.locator('[data-kin-group=siblings]').count(),8);
  const fits=await root.evaluate(r=>{
   const wrap=r.querySelector('.kin-paper').getBoundingClientRect();
   const visible=[...r.querySelectorAll('[data-kin-group=up],[aria-current]')];
   return visible.length===3&&visible.every(el=>{
    const rect=el.getBoundingClientRect();
    return rect.left>=wrap.left&&rect.right<=wrap.right&&rect.top>=wrap.top-1&&rect.bottom<=wrap.bottom+1;
   });
  });
  assert(fits,'Both parents and the selected child should be visible');
  await page.screenshot({path:out+name+'-tree.jpg',quality:92});
  for(const i of [0,8,3]){
   await card(i).click();
   assert.equal(await card(i).getAttribute('aria-current'),'true');
   assert.match(await root.locator('.kin-sib-mother').innerText(),i<5?/甘氏/:/糜氏/);
   assert.deepEqual(await order(),Array.from({length:9},(_,n)=>'child-'+n));
  }
  await root.locator('.kin-sib-mother').click();
  assert.equal(await root.locator('[aria-current]').getAttribute('data-person-key'),'san14-candidate-0163');
  assert.equal(await page.evaluate(()=>view.revision),baseline);
  assert.deepEqual(errors,[]);
  console.log(JSON.stringify({name,locale,initial,elapsed,order:'0-8',siblings:8,duplicateLabels:0,errors}));
 }catch(err){await page.screenshot({path:out+name+'-error.jpg'}).catch(()=>{});console.error(name,errors);throw err;}
 finally{await page.close();}
}
(async()=>{
 const browser=await chromium.launch({channel:'chromium',headless:true});
 try{
  if(process.argv[3]==='court')await run(browser,'ja','court',1440,900);
  else await run(browser,'zh-Hant','oil',390,844);
 }finally{await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
