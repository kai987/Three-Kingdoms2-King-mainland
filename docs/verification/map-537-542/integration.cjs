'use strict';
const {chromium}=require(process.cwd()+'/tools/browser-tests/node_modules/playwright');
const assert=require('node:assert/strict');
const url=process.argv[2]||'http://127.0.0.1:8602/';
(async()=>{
 const browser=await chromium.launch({channel:'chromium',headless:true});
 try{
  const page=await browser.newPage({viewport:{width:1000,height:800}});
  const errors=[];
  page.on('pageerror',e=>errors.push(String(e)));
  const writes=[];
  page.on('request',r=>{if(r.method()!=='GET')writes.push(r.url());});
  await page.goto(url+'battle-preview.html');
  await page.locator('#play:enabled').waitFor();
  await page.evaluate(()=>{
   document.querySelector('#play').click();
   document.body.innerHTML='<section id="test"></section>';
  });
  for(const path of ['battle-scene.js','strategy.js'])await page.addScriptTag({url:url+path});
  const result=await page.evaluate(async()=>{
   const doc=document.querySelector('#test'),hits=[],ui=GameBattleScene.create({onCell:p=>hits.push(p),name:id=>id===1?'劉備':'曹操'});
   const row={schema:'tk2-siege-v1',mode:'field',actor:1,target:2,fort:null,map_id:'original-09',cell:{x:8,y:9},stage:'combat',round:1,events:[],units:[]};
   const support={},officers={};
   const battle={id:'test',round:1,attacker:'shu',defender:'wei',extended:{support,siege:row}};
   for(const id of [1,2]){
    const side=id===1?'attackers':'defenders';
    battle[side]=[{id,troops:300}];
    support[id]={health:85,energy:18,guard:0,stunned:0};
    officers[id]={profile:{terrain_affinity:1,martial_strength:75}};
    for(const [i,kind] of ['general','cavalry','archer','infantry'].entries()){
     row.units.push({side,kind,id:side[0]+i,x:id===1?3:13,y:2+i*2,withdrawn:false,troops:i?100:0,health:i?100:85});
    }
   }
   const game={phase:'battle',player:'shu',battle,officers,extension:{battle_rules_version:536}};
   const view={game,catalog:{names:{1:'劉備',2:'曹操'}}};
   const delay=ms=>new Promise(resolve=>setTimeout(resolve,ms));
   doc.innerHTML=ui.html();
   const host=doc.firstElementChild;
   const log=[];
   for(const mode of ['field','siege']){
    row.mode=mode;
    if(mode==='siege'){
     row.fort=2;row.works={grade:3,moat:true,engine:'ram',opened:false,fort:'defenders'};
    }
    if(!GameBattleScene.validSoldiers(row))throw Error('fixture');
    const frozen=JSON.stringify(view);
    ui.mount(host,view,{siegeSelectedPiece:'a2'});
    await ui.load();
    await GameBattleLand.load(['works','basin','terrain','valley','companies']);
    const nextFrame=()=>new Promise(resolve=>requestAnimationFrame(resolve));
    await nextFrame();await nextFrame();await nextFrame();
    if(host.dataset.warfield!=='encounter')throw Error('legacy '+mode);
    const c=host.querySelector('canvas');
    if(c.width!==1984||c.height!==1464)throw Error('backing');
    const toggle=host.querySelector('[data-soldier-label-toggle]');
    toggle.click();toggle.click();
    if(JSON.stringify(view)!==frozen)throw Error('changed view');
    await nextFrame();await nextFrame();
    let paints=0;
    const ctx=c.getContext('2d'),original=ctx.drawImage;
    ctx.drawImage=function(...a){paints++;return original.apply(this,a);};
    await delay(260);
    ctx.drawImage=original;
    if(paints!==0)throw Error('idle repaint '+paints);
    log.push([mode,host.dataset.battleSceneMode,'idle paints',paints]);
   }
   // Attach a real 31x19 map surface and drive the same click handler as the player.
   battle.extended.siege=null;
   const map_id='gis-221',side='attackers';
   battle.extended.tactical={schema:'tk2-battle-tactical-v1',positions:{1:{x:15,y:9},2:{x:19,y:6}},map_id,side};
   view.catalog.battle_tactical={schema:'tk2-battle-tactical-view-v1',map_id,battle_id:battle.id,
    round:battle.round,side,actors:{},grid:{columns:31,rows:19,tile_size:16},survey:{climate:'central',tiles:'2'.repeat(589),roads:[],crossings:[]},
    camp:{x:15,y:9},facilities:[]};
   ui.mount(host,view,{actor:1,target:2});
   await GameBattleLand.load(['terrain','ground']);
   await new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve)));
   const board=host.querySelector('canvas'),button=host.querySelector('[data-field-lens]');
   if(host.dataset.warfield!=='companies'||button.hidden)throw Error('tactical fallback');
   for(const scale of [1,1.8,3]){
    const rect=board.getBoundingClientRect();
    board.dispatchEvent(new MouseEvent('click',{clientX:rect.left+(248+16*scale)/496*rect.width,
     clientY:rect.top+(152+16*scale)/366*rect.height}));
    button.click();
   }
   if(hits.length!==3||hits.some(p=>p.x!==16||p.y!==10)||host.dataset.terrainBuilds!=='1')throw Error(JSON.stringify(hits));
   log.push(['tactical picks',hits]);
   ui.dispose();
   const record={turn:3,owner:'shu',enemy:'wei',source:'abc',target:'xyz',weather:{storm:0,wind:1,flow:1},
    formation:'wedge',order:'fire',stages:[3,-2,1],taken:12,dealt:14,won:true};
   game.extension.strategy_council={fleets:{},water_battles:[record]};
   game.cities={abc:{}};
   const ctx={game,id:'abc',t:x=>x,city:x=>x,catalog:{council:{hulls:{},ports:{}}}};
   const panel=GameStrategy.panels.navy,val=JSON.stringify(game);
   doc.innerHTML=panel.render(ctx);panel.bind(ctx,doc);
   await GameBattleLand.load(['river','fleet']);await delay(100);
   const btn=doc.querySelector('[data-fleet-play]');
   if(!btn||btn.disabled)throw Error('no replay');
   btn.click();await delay(200);
   if(JSON.stringify(game)!==val)throw Error('water mutation');
   log.push(['navy',doc.querySelector('[data-fleet-label]').textContent]);
   doc.replaceChildren();
   return log;
  });
  assert.deepEqual(errors,[]);assert.deepEqual(writes,[]);
  console.log(JSON.stringify(result),'writes',writes.length);
 }finally{await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
