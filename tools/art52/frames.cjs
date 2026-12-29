'use strict';
// Check the new faces and crown silhouettes, independent of the original paths.
const {chromium}=require('../browser-tests/node_modules/playwright');
const assert=require('node:assert/strict'),fs=require('node:fs');
const {pathToFileURL}=require('node:url');
const {sceneAsset,sceneForEvent}=require('../../game/events.js');
const scope=require('../art40/scope.json');
const edition=process.argv.includes('--installed-53')?'53':'52';
const root='build/art31/local/covers40/oil'+edition+'/game/';
const report='docs/verification/art'+edition+'/';
const areas={
  'record-004':[1210,140,1410,350,'zhoumu'], 'record-007':[751,158,879,296],
  'record-020':[1274,34,1491,269], 'record-062':[788,156,959,328,'wei'],
  'record-068':[1089,42,1350,395], 'record-106':[1057,225,1179,333],
  'record-143':[1270,42,1420,221], 'record-154':[829,99,1040,317,'han'],
  'record-163':[938,73,1115,259,'wu'], 'record-188':[1213,126,1440,353,'jin'],
  'spring-town':[1391,107,1556,282], ganlu:[1260,112,1608,362,'ganlu']
};
async function run(){
 const browser=await chromium.launch();
 const records=['id,view,width,height,left,top,right,bottom'];
 try{
  const page=await browser.newPage({reducedMotion:'reduce'});
  await page.goto(pathToFileURL(root+'loading-cover.css').href);
  for(const [id,[x1,y1,x2,y2,event]] of Object.entries(areas)){
    const {target,large,title}=scope.find(i=>i.id===id);
    for(const [type,src] of [['standard',target],['large',large],...(event?[['event',target]]:[])]){
      const dialog=type==='event', file=pathToFileURL(root+src.slice(5)).href;
      const css=pathToFileURL(root+(dialog?'events':'loading-cover')+'.css').href;
      const kind='historical_arc_'+event, scene=dialog?sceneForEvent({kind}):null;
      if(dialog)assert.equal('game'+sceneAsset(scene),src);
      const body=dialog?
        `<dialog id="event-dialog" open><div data-event-root data-event-kind="${kind}">
         <header class="event-heading"><h2>${title}</h2></header>
         <div class="event-art event-art-scene"><div class="event-panorama"><img class="event-scene" data-event-scene="${scene}" src="${file}"></div>
         <div class="event-overlay"><div class="event-copy"><div class="event-description"><p class="event-facts">${title}</p></div></div></div>
         </div><footer class="event-footer"><button>看全圖</button></footer></div></dialog>`:
        `<div id="game-loading-cover" data-motion="still" data-cover="river"><img class="cover-painting history-slide" src="${file}"></div>`;
      await page.setContent(`<!doctype html><meta charset="UTF-8"><style>*{box-sizing:border-box}body{margin:0}</style><link rel="stylesheet" href="${css}">${body}`);
      const img=page.locator('img');
      await img.evaluate(i=>i.decode());
      const sizes=dialog?[[390,844],[844,390],[1024,768],[1440,900]]:[[390,844],[1280,720],[2560,1080],[3440,1440]];
      for(const [width,height] of sizes){
        await page.setViewportSize({width,height});
        const frame=await img.evaluate((i,isEvent)=>{
          const style=getComputedStyle(i),rect=i.getBoundingClientRect();
          const [x,y]=style.objectPosition.split(' ').map(s=>parseFloat(s)/100);
          const w=i.clientWidth-parseFloat(style.paddingLeft)-parseFloat(style.paddingRight);
          const h=i.clientHeight-parseFloat(style.paddingTop)-parseFloat(style.paddingBottom);
          if(w<=0||h<=0)throw Error('Empty frame');
          const caption=isEvent?document.querySelector('.event-overlay').getBoundingClientRect():null;
          if(style.objectFit==='contain'){
            if(caption && caption.top<rect.bottom-1 && caption.left<rect.right-1)throw Error('Covered image');
            return [0,0,1672,941];
          }
          const scale=Math.max(w/i.naturalWidth,h/i.naturalHeight);
          const cw=1672*w/(scale*i.naturalWidth),ch=941*h/(scale*i.naturalHeight);
          const left=(1672-cw)*x,top=(941-ch)*y;
          const available=caption?Math.min(h,caption.top-rect.top):h;
          return [left,top,left+cw,top+ch*available/h].map(Math.round);
        },dialog);
        const [l,t,r,b]=frame;
        assert(l<=x1 && t<=y1 && r>=x2 && b>=y2,[id,type,width,...frame].join(' '));
        records.push([id,type,width,height,...frame].join(','));
        if(dialog&&width===390&&['wei','ganlu'].includes(event))
          await page.locator('.event-panorama').screenshot({path:report+event+'.jpg',quality:94});
      }
    }
  }
  assert.equal(records.length,121);
  fs.writeFileSync(report+'frames.csv',records.join('\n')+'\n');
  console.log('96 carousel and 24 event views');
 }finally{await browser.close()}
}
run().catch(e=>{console.error(e);process.exitCode=1});
