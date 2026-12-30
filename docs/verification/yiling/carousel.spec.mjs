import {test,expect} from '../../../tools/browser-tests/node_modules/@playwright/test/index.mjs';

test('Yiling follows the original camp scene and the full painting opens from the menu',async({page},info)=>{
 const errors=[];
 page.on('pageerror',e=>errors.push(e.message));
 page.on('console',m=>{if(m.type()==='error')errors.push(m.text());});
 // Step only the carousel. Real catalog, image decoding and menu interactions.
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
 const start=page.locator('#game-loading-start');
 await expect(start).toBeEnabled({timeout:180000});
 const frames=[];
 const title='222年・夷陵，陸遜火燒連營';
 const caption=page.locator('.loading-cover-scenario');
 for(let i=0;i<33;i++){
  await page.waitForFunction(()=>!!window.nextPainting);
  expect(await page.evaluate(()=>{
   const {fn,delay}=window.nextPainting;
   window.nextPainting=null;
   fn();
   return delay;
  })).toBe(i?6000:22500);
  await page.waitForFunction(()=>!!window.nextPainting);
  const slide=page.locator('.history-slide').last();
  const key=await slide.evaluate(async node=>{
   await node.decode();
   node.getAnimations().forEach(a=>a.finish());
   return new URL(node.src).pathname.split('/').pop();
  });
  await expect(page.locator('.history-slide')).toHaveCount(1);
  frames.push(key);
  if(key!=='yiling.webp'){
   await expect(caption).not.toHaveText(title);
   continue;
  }
  await expect(caption).toHaveText(title);
  await expect(slide).toHaveCSS('opacity','1');
  const obscured=await slide.evaluate(node=>{
   const style=getComputedStyle(node);
   const [x,y]=style.objectPosition.split(' ').map(v=>parseFloat(v)/100);
   const top=parseFloat(style.paddingTop);
   const w=node.clientWidth,h=node.clientHeight-top-parseFloat(style.paddingBottom);
   const scale=Math.max(w/node.naturalWidth,h/node.naturalHeight);
   const points={face:[1270,219],head:[1344,118],standard:[1654,190],signal:[949,232],
    hand:[984,341],gate:[802,604],tents:[651,549],reeds:[793,731],fire:[846,163]};
   return Object.entries(points).filter(([, [u,v]])=>{
    const px=(w-node.naturalWidth*scale)*x+u*scale;
    const py=top+(h-node.naturalHeight*scale)*y+v*scale;
    return px<=0||px>=w||py<=top||py>=top+h||document.elementFromPoint(px,py)?.closest('button,.loading-cover-heading');
   }).map(([name])=>name);
  });
  expect(obscured).toEqual([]);
  await page.screenshot({path:info.outputPath('yiling.png'),scale:'css'});
 }
 expect(new Set(frames).size).toBe(33);
 expect(frames.slice(21,24)).toEqual(['221-07.webp','yiling.webp','225-07.webp']);
 expect(frames.at(-1)).toBe('279-11.webp');
 await start.click();
 await page.locator('#scenario').selectOption('mainland221-07');
 await expect(page.locator('#scenario-cover img')).toHaveAttribute('src',/\/history\/221-07\.webp$/);
 const button=page.locator('#scenario-scene');
 await expect(button).toContainText(title);
 await button.click();
 const full=page.locator('.scenario-art-full');
 await expect(full).toHaveAttribute('src',/\/history\/4k\/yiling\.webp$/);
 expect(await full.evaluate(async img=>{await img.decode();return [img.naturalWidth,img.naturalHeight];})).toEqual([3840,2160]);
 await page.locator('#dialog [data-cancel]').click();
 await expect(full).toBeHidden();
 await expect(page.locator('#scenario')).toHaveValue('mainland221-07');
 expect(errors).toEqual([]);
});
