'use strict';
const {run,assert}=require('../../docs/verification/map-400/browser.cjs');
const url='http://127.0.0.1:'+(process.env.PORT||8976)+'/Three-Kingdoms2-King-mainland/';
run(async browser=>{
 const page=await browser.newPage({viewport:{width:1440,height:920}});
 const errors=[];
 page.on('pageerror',e=>errors.push(e.message));
 page.on('response',r=>{if(r.status()>=400)errors.push(r.url())});
 for(const [place,mode] of [['donglai','sea'],['yiling','river'],['jiangxia',null]]){
  await page.goto(url+'?map5='+place+'#red-fleet');
  await page.locator('#game-loading-start').click({timeout:120000});
  await page.waitForSelector('#world-map[data-gis][data-range=local] [data-vessel]',{state:'attached',timeout:10000});
  const data=await page.evaluate(mode=>{
   const {x,y,zoom}=mapCamera;
   const points=[...document.querySelectorAll('[data-vessel-role="guard"]')].filter(el=>el.dataset.vessel===mode).map(el=>el.transform.baseVal[0].matrix);
   return [x,y,zoom,mode?Math.min(...points.map(p=>Math.hypot(x-p.e,y-p.f))):null,document.querySelector('#scenario').value];
  },mode);
  console.log(place,JSON.stringify(data));
  assert.equal(data[4],'mainland208-10');
  assert.equal(data[2],24);
  if(mode)assert(data[3]!=null&&data[3]<1);
 }
 assert.deepEqual(errors,[]);
 await page.close();
}).catch(e=>{console.error(e);process.exitCode=1});
