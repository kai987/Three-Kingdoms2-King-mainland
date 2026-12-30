import {test,expect} from '../../../tools/browser-tests/node_modules/@playwright/test/index.mjs';
import {readFileSync} from 'node:fs';

const input=JSON.parse(readFileSync('build/m224/candidate.json'));
test('Factions retain their flag and land colors across views and saves',async({page},info)=>{
 const errors=[],mode=process.env.MAP224_STATIC==='1'?'static':'local';
 page.on('pageerror',err=>errors.push(err.message));
 const shot=key=>page.screenshot({path:'build/m224/'+mode+'-'+info.project.name+'-'+key+'.jpg',type:'jpeg',quality:90,scale:'css'});
 const map=page.locator('#world-map');
 const check=async (date,begun)=>{
  const expected=input[date].colors;
  const {flags,areas,badges}=await page.evaluate(begun=>{
   const read=(s,f)=>Array.from(document.querySelectorAll(s),f);
   const flags=read('#world-map .city-hit[data-owner] .map-fort',n=>[n.closest('.city-hit').dataset.owner,n.getAttribute('color')]);
   const areas=read('#realm-areas [data-territory]',n=>[n.dataset.faction,n.getAttribute('fill')]);
   const badges=begun?read('[data-faction-resources] .ledger-swatch',n=>[n.closest('tr').dataset.factionResources,n.getAttribute('color')]):
    read('.faction-choice .faction-city-icon',n=>[n.closest('label').querySelector('input').value,n.getAttribute('color')]);
   return {flags,areas,badges};
  },begun);
  expect(flags.length).toBeGreaterThan(100);
  if(begun)expect(areas.length).toBe(flags.length);
  expect(badges.length).toBe(Object.keys(expected).length-1);
  for(const [id,color] of [...flags,...areas,...badges])expect(color,id+' in '+date).toBe(expected[id]);
  console.log(date,begun?'active':'preview',flags.length,'flags',areas.length,'areas',badges.length,'badges');
 };
 await page.goto('./');
 await expect(page.locator('#begin')).toBeEnabled({timeout:120000});
 await page.locator('#game-loading-start').click();
 for(const date of ['263-05','211-07-tongguan','208-10','190-01']){
  const catalog=JSON.parse(readFileSync('game/data/campaigns/'+date+'.json'));
  await page.locator('#scenario').selectOption(catalog.id);
  await expect(page.locator('.faction-choice .faction-city-icon')).toHaveCount(catalog.factions.length);
  await check(date,false);
 }
 await page.locator('#map-history').click();
 for(const theory of ['K','Q']){
  await page.locator('#history-theory').selectOption(theory);
  const tints=await page.locator('#history-svg .inferred').evaluateAll(all=>all.map(n=>n.getAttribute('fill')));
  expect(tints).toHaveLength(30);expect(new Set(tints).size).toBe(30);
 }
 await page.locator('#history-region').selectOption('embassy');
 await shot('history');
 await page.locator('#history-close').click();
 await page.locator('input[name=faction][value=wei]').check();
 await page.locator('#begin').click();
 const dismiss=async()=>{
  await expect(page.locator('#stage')).toHaveAttribute('data-realms','on',{timeout:45000});
  await expect(page.locator('body')).not.toHaveClass(/\bbusy\b/);
  const modal=page.locator('#event-dialog');
  for(let i=0;i<20&&await modal.isVisible();i++){
   const skip=modal.locator('[data-event-skip]');
   await (await skip.count()?skip:modal.locator('[data-event-next]')).click();
  }
  await expect(modal).toBeHidden();
 };
 await dismiss();
 await check('190-01',true);
 await map.scrollIntoViewIfNeeded();
 await shot('realm');
 await page.locator('#topic-index').click();
 const banners=await page.locator('#map-topic-list .realm-banner').evaluateAll(all=>all.map(n=>n.getAttribute('color')));
 expect(banners.sort()).toEqual(Object.values(input['190-01'].colors).sort());
 await page.keyboard.press('Escape');
 const tray=page.locator('#map-tray [data-map-panel=exit]');
 if(await tray.isVisible())await tray.click();
 await page.locator('#map-projection').click();
 await expect(map).toHaveAttribute('data-projection','laea',{timeout:40000});
 await check('190-01',true);
 await shot('laea');
 if(info.project.name.startsWith('desktop')){
  for(let i=0;i<7&&await page.locator('#map-zoom-in').isEnabled();i++)await page.locator('#map-zoom-in').click();
  await page.locator('#city-jump').selectOption('wei');
  await page.locator('#stage').screenshot({path:'build/m224/'+mode+'-'+info.project.name+'-detail.jpg',type:'jpeg',quality:92,scale:'css'});
  const dl=page.waitForEvent('download');
  await page.locator('#save').click();
  const save=await dl;
  await page.reload();await expect(page.locator('#begin')).toBeEnabled({timeout:120000});
  await page.locator('#game-loading-start').click();
  await page.locator('#load').click();
  await page.locator('#save-file').setInputFiles(await save.path());
  await dismiss();await check('190-01',true);
 }
 expect(errors).toEqual([]);
});
