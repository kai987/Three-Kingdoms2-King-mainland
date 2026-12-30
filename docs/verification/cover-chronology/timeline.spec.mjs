import {test,expect} from '../../../tools/browser-tests/node_modules/@playwright/test/index.mjs';
import {writeFile} from 'node:fs/promises';

const order=[
 'zhang-jiao','184-02','changshe','guangzong','188-06','190-01','191-10','194-06',
 'spring-town','196-06','198-03','baima','200-01','202-06','winter-beacon','207-09',
 'longzhong','river-dusk','changban','red-fleet','208-10','211-07-tongguan','212-12',
 'xiaoyao','215-08','217-07','219-07','white-robes','221-07','yiling','225-07',
 '227-02','eight-formations','wooden-ox','234-02','238-01','249-01','ganlu','263-05','279-11'
];
const landmarks={
 'zhang-jiao':[[1208,167],[828,220],[1428,114]],
 changshe:[[1283,247],[634,430],[1285,728],[850,466],[930,503]],
 guangzong:[[1351,372],[807,181],[1000,133],[588,98],[671,180]],
 'spring-town':[[941,407],[1457,217],[1420,134]],
 'winter-beacon':[[1394,130],[762,505],[898,243]],
 'river-dusk':[[1307,207],[804,320],[807,549],[1485,30],[1595,130]],
 '217-07':[[1042,460],[1099,477],[1163,511],[1420,461],[1498,489],[1315,222],[1221,800],[800,355],[828,391],[1008,545],[1061,599]],
 'red-fleet':[[1116,216],[759,411],[1517,93]]
};

for(const lang of ['zh-Hant','ja']){
 test('Chronological cycle and fixed controls '+lang,async({page},info)=>{
  const errors=[],rows=[];
  page.on('pageerror',e=>errors.push(e.message));
  page.on('console',m=>{if(m.type()==='error')errors.push(m.text());});
  // Step only carousel timers. Let the real static client load and decode each image.
  await page.addInitScript(language=>{
   localStorage.setItem('three-kingdoms-language',language);
   const schedule=window.setTimeout;
   window.setTimeout=function(fn,delay,...args){
    if(String(fn).includes('advanceScene')){
     window.nextPainting={fn,delay};
     return -1;
    }
    return schedule.call(window,fn,delay,...args);
   };
  },lang);
  await page.goto('./');
  await expect(page.locator('#game-loading-start')).toBeEnabled({timeout:180000});
  await expect(page.locator('#game-loading-cover')).toHaveAttribute('lang',lang);
  await page.evaluate(()=>document.fonts.ready);
  for(let i=0;i<=order.length;i++){
   const key=order[i%order.length];
   if(i){
    expect(await page.evaluate(()=>{
     const {fn,delay}=window.nextPainting;
     window.nextPainting=null;
     fn();
     return delay;
    })).toBe(i===1?4500:6000);
    await page.waitForFunction(()=>!!window.nextPainting);
    await page.evaluate(()=>document.querySelectorAll('.history-slide').forEach(node=>node.getAnimations().forEach(a=>a.finish())));
    await expect(page.locator('.history-slide')).toHaveCount(i===order.length?0:1);
   }
   const row=await page.evaluate(async points=>{
    const img=document.querySelector('.history-slide')||document.querySelector('.cover-painting');
    await img.decode();
    const css=getComputedStyle(img),[x,y]=css.objectPosition.split(' ').map(v=>parseFloat(v)/100);
    const left=parseFloat(css.paddingLeft),top=parseFloat(css.paddingTop);
    const w=img.clientWidth-left-parseFloat(css.paddingRight),h=img.clientHeight-top-parseFloat(css.paddingBottom);
    const scale=Math.max(w/img.naturalWidth,h/img.naturalHeight);
    const dw=scale*img.naturalWidth,dh=scale*img.naturalHeight;
    const hidden=points.filter(([u,v])=>{
     const px=(w-dw)*x+dw*u/1672,py=(h-dh)*y+dh*v/941;
     return px<=0||px>=w||py<=0||py>=h||document.elementFromPoint(left+px,top+py)?.closest('button,.loading-cover-heading');
    });
    const caption=document.querySelector('.loading-cover-scenario');
    const controls=['.loading-cover-heading','#game-loading-title','.loading-cover-subtitle','.loading-cover-scenario','#game-loading-start','#game-loading-sound'].map(selector=>{
     const {left,top,width,height}=document.querySelector(selector).getBoundingClientRect();
     return [left,top,width,height];
    });
    return {key:new URL(img.src).pathname.split('/').pop().split('.')[0],title:caption.textContent,controls,hidden,
     pixels:[img.naturalWidth,img.naturalHeight],
     overflow:caption.scrollWidth>caption.clientWidth+1||caption.scrollHeight>caption.clientHeight+1};
   },landmarks[key]||[]);
   rows.push(row);
   expect(row.key).toBe(key);
   if(key==='red-fleet'||key==='baima'){
    expect(row.pixels).toEqual(info.project.name==='desktop-chromium'?[1672,941]:[3840,2160]);
   }
   expect(row.title).toBeTruthy();
   expect.soft(row.hidden,key).toEqual([]);
   expect.soft(row.controls,key).toEqual(rows[0].controls);
   expect.soft(row.overflow,key+' '+row.title).toBe(false);
   if(i<order.length&&landmarks[key]&&lang==='zh-Hant')await page.screenshot({path:info.outputPath(key+'.png'),scale:'css'});
  }
  await writeFile(info.outputPath('frames.json'),JSON.stringify(rows,null,2));
  expect(rows.at(-1).title).toBe(rows[0].title);
  expect(new Set(rows.slice(0,-1).map(r=>r.title)).size).toBe(40);
  await page.locator('#game-loading-start').click();
  await expect(page.locator('#game-loading-cover')).toBeHidden();
  await expect(page.locator('.scenario-scene')).toHaveCount(3);
  // The Hanzhong scenario begins in 217. Its cover depicts Dingjun in 219.
  await page.locator('#scenario').selectOption('mainland217-07');
  await page.locator('#scenario-cover').click();
  await expect(page.locator('#dialog-title')).toHaveText(rows.find(row=>row.key==='217-07').title);
  const dingjun=page.locator('.scenario-art-full[src$="/4k/217-07.webp"]');
  expect(await dingjun.evaluate(async img=>{
   await img.decode();
   return [img.naturalWidth,img.naturalHeight];
  })).toEqual([3840,2160]);
  await page.locator('#dialog [data-cancel]').click();
  expect(errors).toEqual([]);
 });
}
