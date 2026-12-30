import {test,expect} from '../../../tools/browser-tests/node_modules/@playwright/test/index.mjs';

test('name stamps, textured plates and live language changes',async({page},info)=>{
 const mobile=info.project.name==='touch-chromium', errors=[];
 page.on('pageerror',e=>errors.push(e.message));
 page.on('response',r=>{if(r.status()>=400&&r.url().includes('/assets/'))errors.push(r.url())});
 await page.setViewportSize(mobile?{width:390,height:844}:{width:1672,height:941});
 await page.addInitScript(l=>localStorage.setItem('three-kingdoms-language',l),mobile?'ja':'zh-Hant');
 await page.goto('./#red-fleet');
 const el=selector=>page.locator(selector).first();
 await el('#game-loading-start').waitFor({timeout:165000});
 await expect(el('#game-loading-start')).toHaveCSS('background-image',/hammered.png/);
 await el('#game-loading-start').click();
 await el('input[name=faction][value=wei]').check();
 const seal=async area=>{
  const mark=el(area+' .portrait-seal');
  await expect(mark).toHaveText('曹操');
  await expect(mark).toHaveCSS('font-family',/Court Kai/);
  await expect(mark).toHaveAttribute('aria-hidden','true');
  await page.evaluate(()=>document.fonts.ready);
  const box=await mark.evaluate(a=>[a.offsetWidth,a.offsetHeight,a.scrollHeight,a.clientHeight]);
  expect(box[2]).toEqual(box[3]);
  if(!mobile)expect(box.slice(0,2)).toEqual([25,47]);
 };
 await seal('.setup-ruler-portrait');
 await expect(el('#difficulty')).toHaveCSS('background-image',/difficulty.svg/);
 await expect(el('#difficulty')).toHaveValue('normal');
 await expect(el('#begin')).toHaveCSS('background-image',/start-selected.svg/);
 const names=await page.evaluate(async()=>{
  const container=document.createElement('div');
  container.style.cssText='position:fixed;left:-1000px;top:0;width:240px';
  document.body.append(container);
  try{
   const names=['曹操','劉備','孫權','關羽','趙雲','諸葛亮','荀𫖮','阿努拉德普勒主'];
   const sample=()=>[...container.querySelectorAll('.portrait-seal')].map(n=>{
    const r=n.getBoundingClientRect(),p=n.parentNode.getBoundingClientRect();
    return [n.textContent,r.x>=p.x&&r.y>=p.y&&r.bottom<=p.bottom&&r.right<=p.right,n.scrollWidth<=n.clientWidth+1];
   });
   const id=document.querySelector('.setup-ruler-portrait [data-portrait-person]').dataset.portraitPerson;
   const locale=GameI18n.locale;
   container.innerHTML=names.map(n=>GamePortraits.html(id,n,{size:'detail'})).join('')+GamePortraits.html(id,'曹操',{size:'roster'});
   await document.fonts.ready;
   const first=sample();
   GameI18n.setLocale(locale==='ja'?'zh-Hant':'ja');
   GamePortraits.refresh(container);
   const second=sample();
   GameI18n.setLocale(locale);
   return [first,second];
  }finally{container.remove()}
 });
 for(const rows of names){expect(rows).toHaveLength(8);for(const [label,inside,fits] of rows)expect(inside&&fits,label).toBe(true)}
 console.log('names',names.map(rows=>rows.map(r=>r[0])));
 await page.screenshot({path:info.outputPath('setup.png')});
 await el('#begin').click();
 await page.waitForFunction(()=>!!document.querySelector('#end-turn')&&!document.body.classList.contains('busy'));
 for(let i=0;i<20&&await el('#event-dialog').isVisible();i++)await el('#event-dialog :is([data-event-skip],[data-event-next])').click();
 await seal('.court-city');
 await expect(el('[data-current-faction-label]')).toContainText('曹操');
 expect(await page.evaluate(()=>factionIdentityHtml('neutral').includes('portrait-seal'))).toBe(false);
 await el('#city-command-tab-army').click();
 await expect(el('#allocate')).toHaveCSS('border-image-source',/jade.svg/);
 if(!mobile)await expect(el('#allocate')).toHaveCSS('font-family',/Court Inscription/);
 await page.screenshot({path:info.outputPath('city.png')});
 expect(errors).toEqual([]);
});
