'use strict';
const {chromium}=require(process.cwd()+'/tools/browser-tests/node_modules/playwright');
const fs=require('node:fs'),assert=require('node:assert/strict');
const {execFileSync}=require('node:child_process');
const base='f7b6360a53c8ef4e64239b83f255ead635fb8f35';
const gameURL=process.env.GAME_URL||'http://127.0.0.1:8602/';
const scripts=['land','companies','encounter','castle','flotilla','scene'];
const inputs={};
for(const mode of ['base','work']){
 inputs[mode]=scripts.map(key=>{
  const path='game/battle-'+key+'.js';
  let code=mode==='base'?execFileSync('git',['show',base+':'+path],{encoding:'utf8'}):fs.readFileSync(path,'utf8');
  if(key==='scene'){
   for(const name of ['validMovement','snapshot','selectedField']){
    const signature=new RegExp('function '+name+'[(][^)]*[)][{]');
    assert.match(code,signature);
    code=code.replace(signature,head=>head+'window.calls.'+name+'++;');
   }
  }
  return code;
 });
}
async function inspect(browser,mode){
 const page=await browser.newPage({viewport:{width:1050,height:840},locale:'zh-TW'});
 try{
  const errors=[],requests=[];
  page.on('pageerror',e=>errors.push(String(e)));
  page.on('request',r=>{if(r.method()!=='GET')errors.push(r.method());requests.push(new URL(r.url()).pathname);});
  await page.route(gameURL+'bench',r=>r.fulfill({contentType:'text/html',body:'<!doctype html><meta charset="utf-8"><body></body>'}));
  await page.goto(gameURL+'bench');
  for(const content of inputs[mode])await page.addScriptTag({content});
  const result=await page.evaluate(async()=>{
   const L=GameBattleLand,S=GameBattleScene,raf=new Map();
   let id=0;
   const metrics=window.calls={validMovement:0,snapshot:0,selectedField:0};
   const ui=S.create({requestAnimationFrame:fn=>{raf.set(++id,fn);return id;},cancelAnimationFrame:key=>raf.delete(key),name:n=>'將'+n});
   const step=t=>{const fs=[...raf.values()];raf.clear();for(const fn of fs)fn(t);};
   const delay=ms=>new Promise(resolve=>setTimeout(resolve,ms));
   const sha=async g=>{
    const data=g.getImageData(0,0,g.canvas.width,g.canvas.height).data;
    const bytes=await crypto.subtle.digest('SHA-256',data);
    return Array.from(new Uint8Array(bytes),b=>b.toString(16).padStart(2,'0')).join('');
   };
   const map_id='gis-221',side='attackers',positions={},support={},officers={};
   const b={id:'bench',round:1,outcome:null,attacker:'shu',defender:'wei',attackers:[],defenders:[],
    extended:{support,tactical:{schema:'tk2-battle-tactical-v1',side,map_id,positions}}};
   for(let n=1;n<=20;n++){
    const own=n<=10;
    b[own?side:'defenders'].push({id:n,troops:500,martial:76});
    officers[n]={tier:3,experience:3500,profile:{martial_strength:76,terrain_affinity:1}};
    support[n]={health:85,energy:18,guard:0,stunned:0,morale:70};
    positions[n]={x:own?2+n:6+n,y:own?2:16};
   }
   const path=Array.from({length:13},(_,i)=>({x:i+6,y:9}));
   positions[1]=path.at(-1);positions[2]={x:16,y:8};positions[3]={x:17,y:8};
   positions[12]={x:19,y:9};positions[13]={x:20,y:10};
   const view={revision:2,game:{phase:'battle',player:'shu',seed:2026,officers,battle:b},
    catalog:{battle_tactical:{schema:'tk2-battle-tactical-view-v1',battle_id:b.id,round:b.round,map_id,side,actors:{},
     grid:{columns:31,rows:19,tile_size:16},camp:{x:15,y:9},facilities:[],
     survey:{tiles:'2'.repeat(589),roads:[],crossings:[],climate:'central'}}}};
   const state=S.snapshot(view);
   const move={kind:'move',battle_id:b.id,actor:1,target:null,own:side,counter:false,tactic:null,effect:null,success:true,skipped:false,
    move:{path,cost:12,map_id},reply:null,before:state,after:structuredClone(state)};
   view.presentation={schema:'tk2-battle-presentation-v1',revision:2,scenes:[move]};
   const frozen=JSON.stringify(view);
   await ui.load();
   document.body.innerHTML=ui.html();
   const host=document.querySelector('[data-battle-scene]');
   ui.mount(host,view,{actor:1,target:12});
   await L.load(['companies','ground','terrain','works','valley','fleet','river']);
   for(let i=0;i<5;i++){await delay(25);step(0);}
   const lens=host.querySelector('[data-field-lens]');
   lens.click();lens.click();
   if(host.dataset.zoom!=='3'||host.dataset.warfield!=='companies')throw Error('missing art');
   ui.observe('battle_move',{},view,view);
   const done=ui.play();
   for(let i=0;i<60&&!ui.playing;i++)await delay(10);
   if(!ui.playing)throw Error('no receipt');
   step(0);
   const canvas=host.querySelector('canvas'),g=canvas.getContext('2d'),raw=g.drawImage;
   let stamps=0;
   g.drawImage=function(...args){
    if(args[0].src?.endsWith('/companies.webp'))stamps++;
    return raw.apply(this,args);
   };
   const observer=new MutationObserver(()=>{});
   observer.observe(host,{subtree:true,childList:true,attributes:true,characterData:true});
   let dom=0,words=0,ms=0,readMs=0;
   const checks=[],coords=[];
   for(const k of Object.keys(metrics))metrics[k]=0;
   for(let i=1;i<=24;i++){
    const start=performance.now();step(i*65);ms+=performance.now()-start;
    const records=observer.takeRecords();dom+=records.length;words+=records.filter(r=>r.type!=='attributes').length;
    coords.push([host.dataset.battleMoveX,host.dataset.battleMoveY,host.dataset.battleMoveStep,host.querySelector('[data-battle-caption]').textContent].join('/'));
    if([1,13,24].includes(i)){
     const t=performance.now(),hash=await sha(g);readMs+=performance.now()-t;
     checks.push([hash,host.querySelector('[data-battle-description]').textContent.length,host.querySelector('[data-battle-scene-title]').textContent]);
    }
   }
   observer.disconnect();
   const counts={...metrics,stamps,dom,words};
   ui.skip();await done;
   if(frozen!==JSON.stringify(view)||ui.playing)throw Error('write');
   b.attackers[0].troops=127;support[1].health=67;
   ui.mount(host,view,{actor:1,target:2});
   const marker=JSON.parse(host.dataset.battleMarkers)[0];
   if(marker.troops!==127||!host.querySelector('[data-battle-description]').textContent.includes('67'))throw Error('stale view');
   ui.dispose();
   const sea=L.sheet(496,304,1),art=await L.load(['fleet','river']),navy=[];
   const record={owner:'wu',enemy:'wei',formation:'wedge',order:'fire',weather:{flow:1,wind:1,storm:0},stages:[3,1,-2]};
   for(const p of [.14,.49,.73]){
    record.weather.storm=p>.7?3:0;
    GameBattleFlotilla.paint(sea,art,record,p,{attackers:'周',defenders:'曹'});
    navy.push(await sha(sea));
   }
   return {counts,ms,readMs,checks,coords,navy};
  });
  assert.deepEqual(errors,[]);
  const png=requests.filter(x=>/^\/assets\/battle-(enhanced|original)\/.*\.png$/.test(x));
  return {...result,images:png.length,bytes:png.reduce((n,f)=>n+fs.statSync('game'+f).size,0)};
 }finally{await page.close();}
}
(async()=>{
 const browser=await chromium.launch({channel:'chromium',headless:true});
 try{
  const trial=process.argv[2];
  for(let round=0;round<(trial?1:5);round++){
   const pair={};
   for(const mode of trial?[trial]:round%2?['work','base']:['base','work']){
    const r=pair[mode]=await inspect(browser,mode);
    console.log(JSON.stringify({round,mode,...r}));
   }
   if(!trial){
    const {work,base}=pair;
    for(const k of ['checks','coords','navy'])assert.deepEqual(work[k],base[k],k);
    assert.equal(work.images,0);assert.equal(work.counts.validMovement,0);
    assert(work.counts.words<=.3*base.counts.words);
    assert(work.counts.stamps<=.75*base.counts.stamps);
   }
  }
 }finally{await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
