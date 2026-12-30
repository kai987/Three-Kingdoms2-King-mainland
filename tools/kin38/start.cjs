'use strict';
const {chromium}=require('../browser-tests/node_modules/playwright');
const assert=require('node:assert/strict');
const addr=process.argv[2]||'http://127.0.0.1:18938/';
const out=process.env.SHOTS||'build/kin38/';
assert.equal(new URL(addr).hostname,'127.0.0.1');
(async()=>{
 const browser=await chromium.launch({channel:'chromium',headless:true});
 try{
  for(const full of [false,true]){
   const page=await browser.newPage({viewport:{width:full?390:1410,height:full?844:900},reducedMotion:'reduce'});
   const el=q=>page.locator(q);
   page.setDefaultTimeout(105000);
   const errors=[];
   page.on('pageerror',e=>errors.push(e.message));
   page.on('response',r=>{if(r.status()>=400)errors.push([r.status(),r.url()]);});
   await page.addInitScript(()=>localStorage.setItem('three-kingdoms-language','zh-Hant'));
   await page.goto(addr+(full?'#court':'#oil'));
   try{
    await el('#game-loading-start:enabled').click();
    await el('#scenario').waitFor();
    await el('#scenario').selectOption('mainland208-10');
    await el('input[name=faction][value=wei]').check();
    await el('#difficulty').selectOption('hard');
    await el('#lifespan').selectOption('none');
    await el('#full-world').setChecked(full);
    assert.equal(await el('#lifespan').inputValue(),'none');
    assert.equal(await el('#difficulty').inputValue(),'hard');
    await el('.setup-fields').evaluate(e=>e.scrollIntoView({block:'center'}));
    await page.waitForTimeout(500);
    await page.screenshot({path:out+(full?'mobile':'desktop')+'-options.jpg',quality:92});
    assert.equal(await el('.setup-fields').evaluate(e=>e.scrollWidth>e.clientWidth+2),false);
    await el('#begin').click();
    await page.waitForFunction(()=>view?.game?.player==='wei'&&!busy);
    const data=await page.evaluate(()=>{
     const x=view.game.extension;
     return {player:view.game.player,full:!!view.catalog.full_world,difficulty:x.difficulty,lifespan:x.lifespan,
      battle:x.battle_rules_version,farmland:x.farmland,han:!!x.han_autonomy,
      households:x.households?.version,bonds:!!x.households?.social,agriculture:x.agriculture?.mode,
      industry:x.strategy_council?.industry?.stage,budget:x.civic_affairs?.version,rotation:x.public_granary?.rotation?.version,
      operations:x.operational_rules?.stage,history:view.catalog.library.some(p=>p.person_id==='historical-lady-ding')};
    });
    console.log(data);
    assert.deepEqual(data,{player:'wei',full,difficulty:'hard',lifespan:'none',battle:536,farmland:true,han:true,
     households:2,bonds:true,agriculture:5,industry:8,budget:4,rotation:1,operations:24,history:true});
    assert.deepEqual(errors,[]);
   }catch(e){
    console.error(errors,await el('#notice').textContent({timeout:500}).catch(()=>null));
    await page.screenshot({path:out+'start-fail.jpg'});throw e;
   }finally{await page.close();}
  }
 }finally{await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
