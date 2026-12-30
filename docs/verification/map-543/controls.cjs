'use strict';
const {chromium}=require(process.cwd()+'/tools/browser-tests/node_modules/playwright');
const assert=require('node:assert/strict');
const url=process.argv[2]||'http://127.0.0.1:8602/';
(async()=>{
 const browser=await chromium.launch({channel:'chromium',headless:true,timeout:120000});
 try{
  for(const mobile of [false,true]){
   const page=await browser.newPage({viewport:mobile?{width:390,height:844}:{width:1240,height:830},hasTouch:mobile,isMobile:mobile,reducedMotion:'reduce'});
   const issues=[];
   page.setDefaultTimeout(90000);
   page.on('pageerror',e=>issues.push(String(e)));
   page.on('request',r=>{if(r.method()!=='GET')issues.push(r.method());});
   await page.goto(url+'battle-preview.html',{timeout:90000});
   await page.locator('#play:enabled').waitFor();
   for(const id of ['danyang','hanzhong']){
    if(id==='hanzhong')await page.locator('nav [href="#hanzhong"]').click();
    await page.waitForFunction(id=>document.querySelector('canvas').dataset.scene===id,id);
    if(id==='danyang'){
     await page.locator('#range').click();
     assert.match(await page.locator('[role=status]').innerText(),/駐射五格/);
    }
    await page.locator('#toggle').click();
    await page.locator('#toggle').click();
    assert(await page.evaluate(()=>document.body.scrollWidth<=innerWidth));
    await page.screenshot({path:'build/m543/'+id+(mobile?'-touch':'')+'.png'});
   }
   for(const name of ['battle-view','battle-scene','siege-ui'])await page.addScriptTag({url:url+name+'.js'});
   await page.evaluate(async()=>{
    document.body.innerHTML='<main id="scene"></main><div id="commands"></div>';
    const stage=document.querySelector('#scene'),panel=document.querySelector('#commands');
    const unit=(id,kind,x,y)=>({id,side:id[0]==='a'?'attackers':'defenders',kind,x,y,withdrawn:false,health:80,troops:kind==='general'?0:80});
    const row={schema:'tk2-siege-v1',mode:'field',round:1,stage:'orders',actor:1,target:2,fort:null,map_id:'gis-221',cell:{x:15,y:9},
     units:[unit('a0','general',1,4),unit('a1','archer',3,4),unit('a2','infantry',4,3),unit('a3','cavalry',4,6),unit('d0','general',14,4),unit('d1','archer',8,4)],
     orders:{attackers:{infantry:'advance',archer:'advance',cavalry:'advance',general:'wait'}},piece_orders:{attackers:{a0:'wait',a1:'advance',a2:'advance',a3:'advance'}},
     ground:{attackers:[2,false],defenders:[4,false]},events:[]};
    const battle={id:'test',round:1,attackers:[{id:1,troops:240}],defenders:[{id:2,troops:80}],attacker:'shu',defender:'wei',log:[],
     extended:{support:{1:{health:80},2:{health:80}},siege:row}};
    const view={game:{battle,phase:'battle',player:'shu',officers:{1:{profile:{}},2:{profile:{}}},extension:{battle_rules_version:536}},catalog:{}};
    const sent=[];
    const ui=GameSiegeUI.create({getView:()=>view,refresh:mount,command:async(k,p)=>{sent.push([k,p]);return true;}});
    const renderer=GameBattleScene.create({name:String,onPiece:id=>ui.pick(id)});
    stage.innerHTML=renderer.html();
    const host=stage.firstElementChild;
    host.querySelector('canvas').style.cssText='width:100%;height:auto';
    function mount(){
     const draft=ui.state();
     renderer.mount(host,view,{actor:1,target:2,siegeSelectedPiece:draft.selectedPiece,siegeOrders:draft.pieceOrders});
     panel.innerHTML=ui.controls();
     ui.bind(panel);
     const bar=host.querySelector('[data-company-bar]');
     bar.innerHTML=ui.quick();ui.bindQuick(bar);
    }
    mount();
    window.check={sent,ui,view,frozen:JSON.stringify(view),toSiege(){
     ui.reset();row.mode='siege';row.fort=2;row.works={grade:2,gate:12,capacity:12,moat:true,fort:'defenders',engine:'stone',opened:false};
     this.frozen=JSON.stringify(view);mount();
    }};
   });
   await page.waitForFunction(()=>document.querySelector('[data-battle-scene]').dataset.warfield==='encounter');
   const canvas=page.locator('canvas');
   await canvas.scrollIntoViewIfNeeded();
   const box=await canvas.boundingBox();
   const position={x:box.width*(33+3*25.4+5*5.4)/496,y:box.height*(42+4*25-4*1.25-6)/366};
   if(mobile)await canvas.tap({position});else await canvas.click({position});
   await page.locator('[data-company-command]').selectOption('volley');
   assert.equal(await page.locator('[data-siege-piece-order="a1"]').inputValue(),'volley');
   assert(await page.evaluate(()=>check.frozen===JSON.stringify(check.view)&&!check.sent.length));
   await page.locator('[data-company-step]').click();
   await page.waitForFunction(()=>check.sent.length===2);
   assert.equal(await page.evaluate(()=>check.sent[0][1].piece_orders.a1),'volley');
   await page.evaluate(()=>check.toSiege());
   await page.locator('[data-company-plan="gate"]').click();
   assert.equal(await page.evaluate(()=>Object.values(check.ui.state().pieceOrders).filter(x=>x==='engineer').length),2);
   assert(await page.evaluate(()=>check.frozen===JSON.stringify(check.view)));
   assert.deepEqual(issues,[]);
   console.log(mobile?'touch':'desktop','archer selected, volley sent once, gate plan with two crews, no game writes');
   await page.close();
  }
 }finally{await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
