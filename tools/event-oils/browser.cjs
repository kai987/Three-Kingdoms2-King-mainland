'use strict';
// Standalone fixture for the production renderer. No campaign or save is modified.
const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict');
const {chromium}=require('../browser-tests/node_modules/playwright');
const base=new URL(process.argv[2]||'http://127.0.0.1:18872/');
const out=process.argv[3]||'build/event-oils/screens';
assert(['localhost','127.0.0.1'].includes(base.hostname));
fs.mkdirSync(out,{recursive:true});
const names=fs.readdirSync('game/assets/event-scenes').filter(f=>f.endsWith('.webp')).sort();
(async()=>{
 const browser=await chromium.launch();
 try{
  const page=await browser.newPage({viewport:{width:1440,height:900},reducedMotion:'reduce'});
  const errors=[];
  page.on('pageerror',err=>errors.push(err.message));
  page.on('response',res=>{if(res.status()>=400)errors.push(res.status()+' '+res.url())});
  await page.goto(base.href,{waitUntil:'domcontentloaded'});
  await page.waitForFunction(()=>!!window.GameEvents);
  const stats=await page.evaluate(async files=>{
   for(const file of files){
    const image=new Image();image.src=new URL('assets/event-scenes/'+file,location.href);
    await image.decode();
    if(image.naturalWidth!==2172||image.naturalHeight!==724)throw Error(file);
   }
   return files.length;
  },names);
  console.log('decoded',stats);
  const modal=page.locator('#event-dialog');
  for(const [key,width,height,locale] of [
   ['tsunami',1440,900,'zh-Hant'],['fire',390,844,'ja'],['flood',844,390,'zh-Hant'],
   ['earthquake',390,844,'zh-Hant'],['tsunami',320,568,'zh-Hant'],['fire',2560,1080,'zh-Hant'],
   ['historical-arc-zhoumu',1440,900,'zh-Hant'],
   ['historical-dong-zhuo-relocation',1280,800,'zh-Hant'],['historical-dong-zhuo-relocation',390,844,'ja'],
   ['works-xuxia',1440,900,'zh-Hant'],['works-xuxia',320,568,'zh-Hant'],['works-xuxia',390,844,'zh-Hant'],['works-xuxia',844,390,'ja']
  ]){
   await page.setViewportSize({width,height});
   await page.evaluate(({key,locale})=>{
    window.oilTest?.dispose();
    document.documentElement.dataset.interface=key==='fire'||key.startsWith('works-')?'oil':'classic';
    const causes=[key==='earthquake'?'shaking':key==='flood'?'breach':key];
    const row={id:1,kind:'quake_damage',year:190,month:1,day:1,turn:1,person_ids:[],city_ids:['home'],factions:[],audience:'world',
     details:{
      before:{damage:1,gold:810,governance:57,grain:26901,industry:84,land:104,population:9500,preparedness:40,reserves:700,wall:0},
      causes,degree:6,wave:key==='tsunami'?2:0,loss:{damage:4,dead:0,displaced:100,gold:11,governance:3,grain:1499,industry:2,land:3,reserves:10,wall:9},
      offset:{damage:1,grain:99,level:0,monthly:'',people:0},relief:{cutoff:false,damage:0,waiting:0},roster:[],
      staff:{health:0,injured:0,troops:0},timers:{port:2,water:3}
     }};
    if(key==='works-xuxia')Object.assign(row,{kind:'historical_works_xuxia',year:196,details:{}});
    if(key==='historical-arc-zhoumu')Object.assign(row,{
     kind:'historical_arc_zhoumu',year:188,month:3,factions:['han'],city_ids:['henan'],
     person_ids:['san14-candidate-0925','san14-candidate-0932'],
     details:{branch:'record',gold:0,grain:0,relation:0,morale:0,troops:0}
    });
    if(key==='historical-dong-zhuo-relocation')Object.assign(row,{
     kind:'historical_dong_zhuo_relocation',month:2,turn:4,factions:['dong_zhuo'],
     person_ids:['san14-candidate-0736'],city_ids:['henan','jingzhao'],
     details:{
      moved:{gold:21000,grain:420000,population:59500},lost:{gold:7500,grain:150000,population:21200},
      loot:{gold:50000,grain:100000,treasure:93},town_before:3,town_after:1,damage_before:7,damage_after:50
     }
    });
    const view={revision:4,catalog:{cities:[{id:'home',name:key==='works-xuxia'?'潁川':'廣陵'},{id:'henan',name:'河南'},
     {id:'jingzhao',name:'京兆'}],factions:[{id:'dong_zhuo',name:'董卓'}],
     library:[{person_id:'san14-candidate-0736',name:'董卓'},{person_id:"san14-candidate-0925",name:"劉焉"},{person_id:"san14-candidate-0932",name:"劉虞"}]},
     game:{seed:2026,player:'shu',year:row.year,month:row.month,day:1,turn:row.turn,officers:{},rng:{state:2026,draws:0},extension:{events:{next_id:2,items:[row]}}}};
    window.oilTest=GameEvents.create({i18n:{locale},getView:()=>view});
    window.oilTest.observe(view,{newGame:true});
   },{key,locale});
   const art=modal.locator('img.event-scene[data-event-scene="'+key+'"]');
   await art.waitFor({timeout:5000});
   const state=await art.evaluate(async n=>{
    await n.decode();
    const r=n.getBoundingClientRect(),panel=n.closest('[data-event-kind]');
    const t=panel.querySelector('.event-overlay').getBoundingClientRect();
    const footer=panel.querySelector('.event-footer').getBoundingClientRect();
    return {image:[n.naturalWidth,n.naturalHeight],fit:getComputedStyle(n).objectFit,
     frame:[r.width,r.height].map(Math.round),overlap:r.bottom>t.top+1&&r.right>t.left+1,
     offscreen:footer.bottom>innerHeight+1||r.left<0||r.right>innerWidth+1};
   });
   console.log(key,width,locale,JSON.stringify(state));
   await modal.screenshot({path:path.join(out,key+'-'+width+'.jpg'),quality:91});
   assert.deepEqual(state.image,[2172,724]);
   assert.equal(state.fit,'contain');
   assert(!state.offscreen&&!state.overlap&&state.frame.every(n=>n>0));
   await modal.locator('[data-scene-open]').click();
   await modal.locator('[data-scene-size]').click();
   assert.deepEqual(await art.evaluate(n=>[n.clientWidth,n.clientHeight]),[2172,724]);
   await modal.locator('[data-scene-return]').click();
   await modal.locator('[data-event-next]').click();
   assert(await page.evaluate(()=>window.oilTest.history()));
   await modal.locator('[data-event-history-entry="1"]').click();
   assert(new URL(await art.evaluate(n=>n.src)).pathname.endsWith('/assets/event-scenes/'+key+'.webp'));
   await modal.locator('[data-event-history-back]').click();
   await modal.locator('[data-event-history-close]').click();
  }
  assert.deepEqual(errors,[]);
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
