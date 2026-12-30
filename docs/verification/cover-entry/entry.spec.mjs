import {test,expect} from '../../../tools/browser-tests/node_modules/@playwright/test/index.mjs';

// Only the carousel clock is stepped. Load the real static game and every intervening image.
for(const [key,scenario,faction,language] of [
 ['changshe','184-02','han','ja'],['river-dusk','208-10','wei','zh-Hant'],
 ['changban','208-10','shu','ja'],['red-fleet','208-10','wu','zh-Hant'],
 ['217-07','217-07','shu','zh-Hant'],['yiling','221-07','wu','ja']
]){
 test(key+' selects '+scenario+' '+faction,async({page},info)=>{
  const errors=[];
  page.on('pageerror',error=>errors.push(error.message));
  await page.addInitScript(lang=>{
   localStorage.setItem('three-kingdoms-language',lang);
   const schedule=window.setTimeout;
   window.setTimeout=function(fn,delay,...args){
    if(String(fn).includes('advanceScene')){window.stepPainting=fn;return -1;}
    return schedule.call(window,fn,delay,...args);
   };
  },language);
  await page.goto('./');
  const start=page.locator('#game-loading-start');
  await expect(start).toBeEnabled({timeout:180000});
  await page.evaluate(async target=>{
   const frame=()=>new Promise(resolve=>requestAnimationFrame(resolve));
   for(let i=0;i<40;i++){
    const step=window.stepPainting;
    window.stepPainting=null;
    step();
    while(!window.stepPainting)await frame();
    const slides=document.querySelectorAll('.history-slide');
    for(const slide of slides)for(const animation of slide.getAnimations())animation.finish();
    await frame();
    if([...slides].at(-1)?.src.endsWith('/'+target+'.webp'))return;
   }
   throw new Error('Missing cover '+target);
  },key);
  await expect(page.locator('.history-slide')).toHaveCount(1);
  if(info.project.name.startsWith('touch'))await start.tap();
  else await start.press('Enter');
  await expect(page.locator('#game-loading-cover')).toBeHidden();
  await expect(page.locator('#scenario')).toHaveValue('mainland'+scenario);
  const checked=page.locator('input[name=faction]:checked');
  await expect(checked).toHaveValue(faction);
  const active=await page.evaluate(()=>({
   id:setupPreview.faction,focus:setupPreview.focus,city:setupPreview.factions.find(f=>f.id===setupPreview.faction).city,
   started:!!view.game
  }));
  expect(active).toEqual({id:faction,focus:active.city,city:active.city,started:false});
  await expect(page.locator('[data-setup-faction-base]')).toHaveAttribute('data-setup-faction-base',active.city);
  if(key==='yiling'){
   await page.locator('input[name=faction][value=shu]').check();
   await expect(checked).toHaveValue('shu');
   await page.locator('#scenario').selectOption('mainland198-03');
   await expect(page.locator('#scenario')).toHaveValue('mainland198-03');
  }
  if(key==='217-07'||key==='red-fleet'){
   await page.locator('#begin').click();
   await expect.poll(()=>page.evaluate(()=>[view.catalog.scenario_id,view.game?.player]),{timeout:60000})
    .toEqual(['mainland'+scenario,faction]);
  }
  expect(errors).toEqual([]);
 });
}
