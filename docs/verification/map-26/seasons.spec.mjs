import {test,expect} from '../../../tools/browser-tests/node_modules/@playwright/test/index.mjs';
import {readFileSync,writeFileSync} from 'node:fs';
import {createHash} from 'node:crypto';
const samples=readFileSync('build/map26-saves/samples.jsonl','utf8').trim().split('\n').map(line=>JSON.parse(line));
const save=page=>page.evaluate(async()=>{const r=await fetch('/api/save');if(!r.ok)throw Error('save');return r.json();});
async function ready(page){
 await expect(page.locator('body')).not.toHaveClass(/\bbusy\b/);
 const dialog=page.locator('#event-dialog');
 for(let n=0;n<15&&await dialog.isVisible();n++){
  const skip=dialog.locator('[data-event-skip]');
  await (await skip.count()?skip:dialog.locator('[data-event-next]')).click();
 }
 await expect(dialog).toBeHidden();
}
test('Map 2.6 seasonal campaign ground and flags survive four real saves',async({page},info)=>{
 const errors=[],responses=[],network=[],terrain=[];
 const local=new URL(info.project.use.baseURL).pathname==='/';
 const suffix=local?'':'[?]v=[a-f0-9]{64}';
 page.on('pageerror',e=>errors.push(e.message));
 page.on('response',r=>{
  if(new URL(r.url()).pathname.endsWith('/map-regions.webp'))terrain.push(r.status());
  if(/\/map-(spring|summer|autumn|winter|land)\./.test(r.url()))responses.push([new URL(r.url()).pathname.split('/').pop(),r.status()]);
 });
 page.on('request',r=>{if(r.url().startsWith('http')&&!r.url().startsWith('http://127.0.0.1:'))network.push(new URL(r.url()).hostname);});
 await page.goto('./');
 await expect(page.locator('#begin')).toBeEnabled({timeout:120000});
 await page.locator('#game-loading-start').click();
 await page.locator('#scenario').selectOption('mainland219-07');
 await page.locator('input[name=faction][value=shu]').check();
 await page.locator('#begin').click();await ready(page);
 const ground=page.locator('#map-landscape'),scene=page.locator('#world-map');
 const measurements=[];
 for(const [i,sample] of samples.entries()){
  const {turn,month,sha256,hits,snow}=sample;
  const season=['summer','autumn','winter','spring'][i];
  const buffer=readFileSync('build/map26-saves/'+turn+'.json');
  expect(createHash('sha256').update(buffer).digest('hex')).toBe(sha256);
  const before=responses.length;
  await page.locator('#load').click();
  await page.locator('#save-file').setInputFiles({name:'map.json',mimeType:'application/json',buffer});
  await expect(page.locator('#dialog')).toBeHidden();await ready(page);
  await expect(ground).toHaveAttribute('data-season',season);
  const original=await save(page);
  expect(original.state.month).toBe(month);
  expect(original.state.turn).toBe(turn);
  const effects=await ground.evaluate(g=>[...g.querySelectorAll('[data-footprint]')].map(p=>({
   id:p.dataset.footprint,depth:+p.dataset.depth,severity:+p.dataset.severity,
   marks:[...p.querySelectorAll('use')].map(n=>n.dataset.impact)
  })));
  const current=Object.fromEntries(effects.filter(e=>e.depth||e.severity).map(e=>[e.id,[e.depth,e.severity]]));
  expect(current).toEqual(snow);
  for(const [city,hit] of Object.entries(hits)){
   const site=effects.find(e=>e.id===city);
   for(const event of Object.keys(hit))expect(site?.marks,city).toContain(event);
  }
  const url=await ground.locator(':scope > image').getAttribute('href');
  expect(url).toMatch(new RegExp('/map-'+season+'[.]webp'+suffix+'$'));
  await expect(scene.locator(':scope > image').first()).toHaveAttribute('href',new RegExp('/map-regions[.]webp'+suffix+'$'));
  await ground.evaluate(async g=>Promise.all([...g.querySelectorAll('image')].map(async n=>{
   const bitmap=new Image();bitmap.src=n.getAttribute('href');await bitmap.decode();
   if(bitmap.naturalWidth!==1352||bitmap.naturalHeight!==1024)throw Error('dimensions');
  })));
  await page.locator('#all-map').click();
  await page.locator('#map-fullscreen').click();
  await expect(page.locator('.season-tablet')).toContainText('夏秋冬春'[i]);
  const inks=await scene.locator('[data-realm-title]').evaluateAll(items=>items.map(el=>getComputedStyle(el).fill));
  expect(new Set(inks).size).toBe(4);
  expect(inks).not.toContain('rgb(0, 0, 0)');
  const titles=await scene.locator('[data-realm-title]').evaluateAll(items=>items.map(el=>[el.dataset.realmTitle,el.textContent]));
  expect(titles.map(t=>t[0]).sort()).toEqual(['shi_xie','shu','wei','wu']);
  expect(new Set(titles.map(t=>t[1])).size).toBe(4);
  await expect(scene.locator('.city-hit .map-fort')).toHaveCount(Object.keys(original.state.cities).length);
  await expect(scene.locator('.city-tablet').first()).toBeVisible();
  const emblems=await scene.locator('.map-fort').evaluateAll(nodes=>Object.fromEntries(nodes.map(n=>{
   const wall=n.querySelector('.fort-walls'),hit=n.closest('[data-city]');
   return [hit.dataset.city,[n.dataset.tier,wall?.getAttribute('href'),wall?.getBBox().width,
    hit.querySelector('.city-hit-area').getBBox().width,hit.getAttribute('aria-description')]];
  })));
  for(const [id,tier] of [['wei','giant'],['shujun','giant'],['danyang','large'],['wuwei','normal']]){
   expect(emblems[id][0]).toBe(tier);
   expect(emblems[id][1]).toBe('#fort-'+tier);
   expect(emblems[id][3]).toBe(42);
   expect(emblems[id][4]).toBeTruthy();
  }
  expect(emblems.wei[2]).toBeGreaterThan(emblems.danyang[2]);
  expect(emblems.danyang[2]).toBeGreaterThan(emblems.wuwei[2]);
  const screen=name=>page.screenshot({path:info.outputPath(name+'.png'),animations:'disabled',scale:'css'});
  await screen(season);
  if(i===0){
   // A second, fixed camera crop exposes plaque detail. Only the SVG viewBox changes.
   await page.locator('#topic-index').click();
   const key=page.locator('.fort-key');
   await expect(key.locator('span')).toHaveCount(4);
   await expect(key.locator('use').first()).toBeVisible();
   await key.screenshot({path:info.outputPath('forts.png'),scale:'css'});
   await page.keyboard.press('Escape');
   const old=await scene.getAttribute('viewBox');
   await scene.evaluate(el=>el.setAttribute('viewBox','496 338 476 298'));
   await screen('jingzhou');
   await scene.evaluate((el,box)=>el.setAttribute('viewBox',box),old);
  }
  await page.locator('#map-topics [data-topic=disaster]').click();
  await expect(scene.locator('#realm-marks')).toBeHidden();
  await expect(ground).toHaveAttribute('data-season',season);
  if(i===2)await screen('disaster');
  await page.locator('#map-topics [data-topic=realm]').click();
  await page.locator('#map-tray [data-map-panel=exit]').click();
  await expect(scene.locator('#realm-marks')).toBeVisible();
  expect(await save(page)).toEqual(original);
  const received=responses.slice(before);
  expect(received.filter(([f])=>f.endsWith('.webp')&&f!=='map-'+season+'.webp')).toEqual([]);
  measurements.push({season,turn,titles,inks,received,effects,
   emblems:Object.fromEntries(['wei','danyang','wuwei'].map(id=>[id,emblems[id]]))});
 }
 expect(errors).toEqual([]);expect(network).toEqual([]);
 expect(terrain.length).toBeGreaterThan(0);
 for(const code of terrain)expect(code).toBe(200);
 for(const [,code] of responses)expect(code).toBe(200);
 writeFileSync(info.outputPath('observations.json'),JSON.stringify({terrain,responses,measurements,errors,network},null,2)+'\n');
});
