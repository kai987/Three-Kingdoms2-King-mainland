'use strict';
const {chromium}=require(process.cwd()+'/tools/browser-tests/node_modules/playwright');
const assert=require('node:assert/strict');
const url=process.env.GAME_URL||'http://127.0.0.1:8602/';
(async()=>{
 const browser=await chromium.launch({channel:'chromium',headless:true});
 try{
  const page=await browser.newPage({locale:'zh-TW'});
  const errors=[],legacy=[];
  page.on('pageerror',err=>errors.push(String(err)));
  page.on('request',r=>{
   if(r.method()!=='GET')errors.push(r.method());
   if(/battle-(original|enhanced)\/.*png$/.test(r.url()))legacy.push(r.url());
  });
  await page.route(url+'stage',r=>r.fulfill({contentType:'text/html',body:'<!doctype html><meta charset=utf-8><body></body>'}));
  await page.goto(url+'stage');
  for(const name of ['land','companies','encounter','castle','flotilla','scene']){
   await page.addScriptTag({url:url+'battle-'+name+'.js'});
  }
  await page.evaluate(async()=>{
   const S=window.GameBattleScene;
   const support={},officers={};
   const b={id:'pending',attacker:'wei',defender:'shu',attackers:[{id:1,troops:700}],defenders:[{id:2,troops:500}],
    round:1,outcome:null,extended:{support}};
   for(const id of [1,2]){
    support[id]={health:90,energy:18,guard:0,stunned:0,morale:70};
    officers[id]={profile:{martial_strength:80,virtue:55,intellect:70,terrain_affinity:0},experience:0,loyalty:96};
   }
   const view={game:{player:'wei',seed:2026,battle:b,officers,phase:'battle'},catalog:{names:{1:'曹操',2:'劉備'}}};
   const ui=S.create(),doc=document.body;
   await ui.load();
   doc.innerHTML=ui.html();const host=doc.firstElementChild;
   ui.mount(host,view,{actor:1,target:2});
   await GameBattleLand.load(['valley','companies']);
   const state=S.snapshot(view);
   window.testTactic=async revision=>{
    view.revision=revision;
    view.presentation={schema:'tk2-battle-presentation-v1',revision,scenes:[{
     kind:'tactic',actor:1,target:2,own:'attackers',battle_id:b.id,counter:false,success:true,skipped:false,
     move:null,reply:null,tactic:0,effect:'fire',before:state,after:state
    }]};
    const before=JSON.stringify(view);
    ui.observe('battle_tactic',{},view,view);
    if(!ui.state().queued)throw Error('not queued');
    const playing=ui.play();
    for(let retry=0;!ui.playing&&retry<100;retry++)await new Promise(r=>setTimeout(r,50));
    if(!ui.playing)throw Error('not playing');
    if(!performance.getEntriesByType('resource').some(e=>e.name.includes('/battle-enhanced/')&&e.name.endsWith('.png')))throw Error('missing art before playback');
    ui.skip();await playing;
    if(JSON.stringify(view)!==before)throw Error('state changed');
   };
  });
  assert.equal(legacy.length,0);
  await page.evaluate(()=>window.testTactic(2));
  const count=legacy.length;
  assert(count>0);
  await page.evaluate(()=>window.testTactic(3));
  assert.equal(legacy.length,count);
  assert.deepEqual(errors,[]);
  console.log('Legacy textures at startup 0, loaded before tactic',count,'second tactic new requests 0, writes 0');
 }finally{await browser.close();}
})().catch(err=>{console.error(err);process.exitCode=1;});
