import {test,expect} from '../../../tools/browser-tests/node_modules/@playwright/test/index.mjs';

test('Chronological paintings on the static title screen',async({page},info)=>{
 const errors=[];
 page.on('pageerror',e=>errors.push(e.message));
 page.on('console',m=>{if(m.type()==='error')errors.push(m.text());});
 // Advance just the cover timer, leaving networking, decode and the game clock alone.
 await page.addInitScript(()=>{
  const schedule=window.setTimeout;
  window.setTimeout=function(fn,delay,...args){
   if((delay===22500||delay===6000)&&String(fn).includes('advanceScene')){
    window.nextPainting={fn,delay};
    return -1;
   }
   return schedule.call(window,fn,delay,...args);
  };
 });
 await page.goto('./');
 await expect(page.locator('#game-loading-start')).toBeEnabled({timeout:180000});
 const frames=[];
 for(let i=0;i<31;i++){
  await page.waitForFunction(()=>!!window.nextPainting);
  const delay=await page.evaluate(()=>{
   const {fn,delay}=window.nextPainting;
   window.nextPainting=null;
   fn();
   return delay;
  });
  expect(delay).toBe(i?6000:22500);
  await page.waitForFunction(()=>!!window.nextPainting);
  const picture=page.locator('.history-slide').last();
  expect(await picture.evaluate(async node=>{
   await node.decode();
   node.getAnimations().forEach(a=>a.finish());
   return [node.naturalWidth,node.naturalHeight];
  })).toEqual([1672,941]);
  await expect(page.locator('.history-slide')).toHaveCount(1);
  const key=new URL(await picture.getAttribute('src'),page.url()).pathname.split('/').pop().slice(0,-5);
  const label=await page.locator('.loading-cover-scenario').textContent();
  frames.push(key);
  if(key==='baima'){
   // Landmarks on the source image, mapped through the production object-fit crop.
   const visible=await picture.evaluate(node=>{
    const style=getComputedStyle(node);
    const [x,y]=style.objectPosition.split(' ').map(v=>parseFloat(v)/100);
    const top=parseFloat(style.paddingTop);
    const w=node.clientWidth,h=node.clientHeight-top-parseFloat(style.paddingBottom);
    const scale=Math.max(w/node.naturalWidth,h/node.naturalHeight);
    const dw=scale*node.naturalWidth,dh=scale*node.naturalHeight;
    return [[.935,.032],[.75,.44],[.405,.18],[.429,.458],[.314,.705],[.43,.705]].map(([u,v])=>{
     const px=(w-dw)*x+u*dw,py=top+(h-dh)*y+v*dh;
     return px>0&&px<w&&py>top&&py<top+h&&!document.elementFromPoint(px,py)?.closest('button,.loading-cover-heading');
    });
   });
   expect(visible,'spear tip, ring pommel, trophy, breastplate and both boots').toEqual(Array(6).fill(true));
  }
  if(['baima','eight-formations','wooden-ox'].includes(key)){
   console.log(info.project.name,key,label);
   await page.screenshot({path:info.outputPath(key+'.png'),scale:'css'});
  }
 }
 expect(frames).toEqual(['184-02','188-06','190-01','191-10','194-06','196-06','198-03','baima','200-01',
  '202-06','207-09','longzhong','208-10','211-07-tongguan','212-12','xiaoyao','215-08','217-07','219-07',
  'white-robes','221-07','225-07','227-02','eight-formations','wooden-ox','234-02','238-01','249-01','ganlu',
  '263-05','279-11']);
 await page.locator('#game-loading-start').click();
 await expect(page.locator('#game-loading-cover')).toBeHidden();
 expect(errors).toEqual([]);
});
