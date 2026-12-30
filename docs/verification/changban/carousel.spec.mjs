import {test,expect} from '../../../tools/browser-tests/node_modules/@playwright/test/index.mjs';

test('Changban between Longzhong and Chibi, with both weapons visible',async({page},info)=>{
 const errors=[];
 page.on('pageerror',e=>errors.push(e.message));
 page.on('console',m=>{if(m.type()==='error')errors.push(m.text());});
 // Only step the artwork clock. Keep the real game startup, requests and image decoder.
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
 for(let i=0;i<32;i++){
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
  frames.push(key);
  if(key!=='changban')continue;
  await expect(page.locator('.loading-cover-scenario')).toContainText('趙雲');
  await page.screenshot({path:info.outputPath('changban.png'),scale:'css'});
  // Map landmarks from the uncropped master through the rendered object-fit:cover box.
  const hidden=await picture.evaluate(node=>{
   const style=getComputedStyle(node);
   const [x,y]=style.objectPosition.split(' ').map(v=>parseFloat(v)/100);
   const top=parseFloat(style.paddingTop);
   const w=node.clientWidth,h=node.clientHeight-top-parseFloat(style.paddingBottom);
   const scale=Math.max(w/node.naturalWidth,h/node.naturalHeight);
   const points={spear:[1459,25],hand:[1432,397],pommel:[1209,551],guard:[1138,581],
                 scabbard:[938,665],zhao:[1258,222],child:[1164,335],gan:[697,258]};
   return Object.keys(points).filter(k=>{
    const [u,v]=points[k];
    const px=(w-scale*node.naturalWidth)*x+u*scale,py=top+(h-scale*node.naturalHeight)*y+v*scale;
    return px<=0||px>=w||py<=top||py>=top+h||document.elementFromPoint(px,py)?.closest('button,.loading-cover-heading');
   });
  });
  expect(hidden).toEqual([]);
 }
 expect(new Set(frames).size).toBe(32);
 expect(frames.slice(11,14)).toEqual(['longzhong','changban','208-10']);
 await page.locator('#game-loading-start').click();
 await expect(page.locator('#game-loading-cover')).toBeHidden();
 expect(errors).toEqual([]);
});
