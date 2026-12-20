import {readdirSync,readFileSync} from 'node:fs';
import {test,expect} from '../../../tools/browser-tests/node_modules/@playwright/test/index.mjs';

test('Map 2.20 projections, navigation, canal accounts, and population',async({page},info)=>{
 const touch=info.project.name.startsWith('touch'),errors=[];
 const mode=process.env.MAP220_STATIC==='1'?'static':'local';
 page.on('pageerror',e=>errors.push(e.message));
 page.on('response',r=>{if(r.status()>=400&&/map-|canal-/.test(r.url()))errors.push(r.status()+' '+r.url());});
 const map=page.locator('#world-map');
 const shot=async id=>page.screenshot({path:'build/m220/'+mode+'-'+(touch?'touch-':'')+id+'.jpg',type:'jpeg',quality:90,scale:'css'});
 const toggle=async target=>{
  await page.locator('#map-projection').click();
  await expect(map).toHaveAttribute('data-projection',target,{timeout:15000});
 };
 await page.goto('./');
 await expect(page.locator('#begin')).toBeEnabled({timeout:120000});
 await page.locator('#game-loading-start').click();
 await page.locator('#scenario').selectOption('mainland208-10');
 await page.locator('input[name=faction][value=jin_xuan]').check();
 await expect(map).toHaveAttribute('data-projection','eqc');
 const flags=await page.locator('.banner-mark').allTextContents();
 expect(flags).toContain('金');
 if(!touch){
  const dir='game/data/campaigns/';
  const marks=readdirSync(dir).filter(f=>/^\d.*\.json$/.test(f)).flatMap(f=>{
   const {factions}=JSON.parse(readFileSync(dir+f));
   return factions.flatMap(s=>[s.captain[0],...(s.standard?[s.standard[0]]:[])]);
  });
  const mapping=await page.evaluate(input=>Object.fromEntries(input.map(ch=>{
   const box=document.createElement('template');
   box.innerHTML=GameMapLandscape.insignia(ch);
   return [ch,box.content.textContent];
  })),marks);
  expect(mapping).toMatchObject({'金':'金','刘':'劉','张':'張','马':'馬','孙':'孫','吴':'吳','烏':'烏'});
  expect(Object.values(mapping).every(ch=>ch.length===1)).toBe(true);
  console.log(marks.length+' opening flag samples');
 }
 expect(flags.some(f=>f.length!==1||/[张孙刘马吴楼乌]/.test(f))).toBe(false);
 await expect(map.locator('[data-river-reach="canal:xin"]')).toHaveCount(1);
 await expect(map.locator('[data-river-reach="canal:pogang"]')).toHaveCount(0);
 await expect(map.locator('[data-work-channel=historical_canal_pinglu]')).toHaveCount(1);
 await expect(map.locator('[data-work-channel=historical_canal_pogang]')).toHaveCount(0);
 await shot('preview');
 await page.locator('#map-canals').click();
 const book=page.locator('#canal-book');
 await expect(book.locator('nav button')).toHaveCount(14);
 await book.locator('[data-work=historical_canal_pogang]').click();
 await expect(book.locator('article')).toContainText('30,000');
 await book.locator('img').evaluate(n=>n.decode());
 await shot('ledger');
 await book.locator('header button').click();
 await page.locator('#map-history').click();
 await page.locator('#history-site').selectOption('henan');
 for(const projection of ['laea','eqc']){
  await page.locator('#history-projection').click();
  await expect(page.locator('#history-svg')).toHaveAttribute('data-projection',projection);
  await expect(page.locator('#history-site')).toHaveValue('henan');
  const misses=await page.locator('.history-polygons path').evaluateAll(paths=>paths.filter(path=>{
   const c=document.querySelector('.history-points [data-place="'+path.dataset.place+'"]').transform.baseVal[0].matrix;
   return !path.isPointInFill(new DOMPoint(c.e,c.f));
  }).map(p=>p.dataset.place));
  expect(misses).toEqual([]);
  await shot('history-'+projection);
 }
 await page.locator('#history-close').click();
 await page.locator('#scenario').selectOption('mainland238-01');
 await expect(map.locator('[data-work-channel=historical_canal_baima]')).toHaveCount(0);
 await page.locator('#scenario').selectOption('mainland249-01');
 await expect(map.locator('[data-work-channel=historical_canal_pogang]')).toHaveCount(1);
 await expect(map.locator('[data-river-reach="canal:pogang"]')).toHaveCount(1);
 await page.locator('#map-districts').click();
 for(const p of ['laea','eqc']){
  await toggle(p);
  const misses=await map.locator('[data-district]').evaluateAll(rows=>rows.filter(path=>
    !path.isPointInFill(new DOMPoint(...GameMapRegistration.position({id:path.dataset.district})))).map(p=>p.dataset.district));
  expect(misses).toEqual([]);
  await expect(map.locator('#district-layer .province-borders')).toBeVisible();
  await shot('districts-'+p);
 }
 await page.locator('#map-districts').click();
 await page.locator('#scenario').selectOption('mainland208-10');
 await page.locator('input[name=faction][value=jin_xuan]').check();
 await page.locator('#begin').click();
 await expect(page.locator('body')).not.toHaveClass(/\bbusy\b/);
 const modal=page.locator('#event-dialog');
 for(let n=0;n<15&&await modal.isVisible();n++){
  const skip=modal.locator('[data-event-skip]');
  await (await skip.count()?skip:modal.locator('[data-event-next]')).click();
 }
 await page.locator('#map-topics [data-topic=people]').click();
 await page.locator('#topic-index').click();
 await page.locator('[data-people-metric=density]').click();
 await page.keyboard.press('Escape');
 const densities=()=>map.locator('.people-column').evaluateAll(rows=>rows.map(n=>[n.dataset.site,n.dataset.density]));
 const base=await densities();
 expect(base).toHaveLength(140);
 await toggle('laea');
 expect(await densities()).toEqual(base);
 await shot('population');
 await toggle('eqc');
 await page.locator('#map-topics [data-topic=realm]').click();
 await expect(map.locator('#realm-areas .province-borders')).toBeVisible();
 expect(errors).toEqual([]);
});
