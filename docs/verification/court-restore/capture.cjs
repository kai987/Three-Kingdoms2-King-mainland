// Static build, empty browser profiles. Only the four changed visual inputs
// are exchanged for their old revisions; both sides run the same simulation.
const {chromium}=require('../../../tools/browser-tests/node_modules/playwright');
const assert=require('node:assert/strict');
const {execFileSync}=require('node:child_process');
const fs=require('node:fs');
const root='build/restore37',base='e9b9c2e1ace48c99ac73e1db2ea3a6a794f437a6';
const url=process.env.TEST_URL||'http://127.0.0.1:8947/Three-Kingdoms2-King-mainland/';
async function capture(browser,baseline){
 const dir=root+(baseline?'/base':'/candidate');
 fs.mkdirSync(dir,{recursive:true});
 const page=await browser.newPage({viewport:{width:1672,height:941},reducedMotion:'reduce'});
 const errors=[],boxes={};
 page.on('pageerror',e=>errors.push(e.message));
 page.on('response',r=>{if(r.status()>=400)errors.push(r.url())});
 if(baseline){
  for(const file of ['app.js','court.css','assets/ui20/title.webp','assets/controls/main-selected.svg']){
   const body=execFileSync('git',['show',base+':game/'+file]);
   await page.route(u=>u.pathname.endsWith('/'+file),route=>route.fulfill({body,contentType:{
    js:'text/javascript',css:'text/css',webp:'image/webp',svg:'image/svg+xml'
   }[file.split('.').pop()]}));
  }
 }
 const el=s=>page.locator(s).first();
 const shot=async(name,selectors)=>{
  await page.evaluate(()=>document.fonts.ready);
  await page.waitForTimeout(400);
  for(const s of selectors)boxes[s]=await el(s).boundingBox();
  assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1));
  await page.screenshot({path:dir+'/'+name+'.png'});
 };
 await page.addInitScript(()=>localStorage.setItem('three-kingdoms-language','zh-Hant'));
 await page.goto(url+'#red-fleet');
 await el('#game-loading-start').waitFor({timeout:165000});
 await shot('top',['#game-loading-start']);
 await el('#game-loading-start').click();
 await el('input[name=faction][value=wei]').check();
 await shot('choice',['#begin','#begin-observation','#court-choose']);
 await el('#begin').click();
 await page.waitForFunction(()=>document.querySelector('#end-turn')&&!document.body.classList.contains('busy'),null,{timeout:90000});
 await el("#event-dialog").waitFor({state:"visible"});
 const skip=el("#event-dialog [data-event-skip]");
 await (await skip.count()?skip:el("#event-dialog [data-event-next]")).click();
 await el("#event-dialog").waitFor({state:"hidden"});
 await el('#city-command-tab-army').click();
 await shot('battle',['.court-city .portrait-frame','#map-topics','#end-turn','#recruit']);
 console.log(dir,boxes,errors);
 fs.writeFileSync(dir+'/boxes.json',JSON.stringify({boxes,errors},null,2)+'\n');
 assert.deepEqual(errors,[]);
 if(!baseline){
  for(const [id,w,h] of [['#game-loading-start',402,73],['#begin',339,70]]){
   assert.ok(Math.abs(boxes[id].width-w)<=10&&Math.abs(boxes[id].height-h)<=10,id);
  }
  const r=boxes['.court-city .portrait-frame'];
  assert.ok(Math.abs(r.width/r.height-205/240)<.04);
  const rail=boxes['#map-topics'],turn=boxes['#end-turn'];
  assert.ok(turn.x>=rail.x+rail.width&&turn.x+turn.width<=1672);
  assert.ok(Math.abs(turn.y+turn.height-rail.y-rail.height)<2);
  for(const [width,height] of [[1672,941],[1920,1080],[1500,820],[1440,900],[1280,720]]){
   await page.setViewportSize({width,height});
   await el('#end-turn').click({trial:true,timeout:6000});
   await el('#topic-index').click({trial:true,timeout:6000});
  }
 }
 await page.close();
}
(async()=>{
 const b=await chromium.launch({channel:'chromium'});
 try{if(!process.argv.includes('--candidate-only'))await capture(b,true);await capture(b,false)}
 finally{await b.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
