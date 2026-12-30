import {readdirSync,readFileSync} from 'node:fs';
import {test,expect} from '../../../tools/browser-tests/node_modules/@playwright/test/index.mjs';

test('Map 2.19 shared district outlines and population',async({page},info)=>{
 const touch=info.project.name.startsWith('touch'),errors=[];
 page.on('pageerror',e=>errors.push(e.message));
 page.on('response',r=>{if(r.status()>=400&&/map-/.test(r.url()))errors.push(r.status()+' '+r.url());});
 const map=page.locator('#world-map'),chart=page.locator('#history-map');
 const shot=async id=>page.screenshot({path:'build/m219/'+(touch?'touch-':'')+id+'.jpg',type:'jpeg',quality:90,scale:'css'});
 const switchTo=async target=>{
  await page.locator('#map-projection').click();
  await expect(map).toHaveAttribute('data-projection',target,{timeout:15000});
 };
 await page.goto('./');
 await expect(page.locator('#begin')).toBeEnabled({timeout:120000});
 await page.locator('#game-loading-start').click();
 await page.locator('#scenario').selectOption('mainland208-10');
 await page.locator('input[name=faction][value=jin_xuan]').check();
 if(!touch){
  const folder='game/data/campaigns/';
  const cases=readdirSync(folder).filter(s=>/^\d.*\.json$/.test(s)).sort().map(name=>{
   const {cities,active_cities,world}=JSON.parse(readFileSync(folder+name));
   return {name,active:cities.filter(c=>active_cities.includes(c.id)).map(({id})=>({id})),world};
  });
  const stats=await page.evaluate(list=>{
   const realms=GameMapRealms.create(GameMapRelief);
   const ctx=document.createElement('canvas').getContext('2d'),misses=[];
   let checks=0;
   GameMapExtent.select(true);
   const wideWorld=GameMapExtent.world({});
   GameMapExtent.select(false);
   for(const {name,active,world} of list){
    for(const wide of [false,true]){
     const mesh=realms.districts({active,world:wide?wideWorld:world,position:GameMapRegistration.position});
     active.forEach(({id},i)=>{
      const xy=GameMapGeography.cities[id],p=wide?GameMapExtent.fromBase(xy):xy;
      if(!ctx.isPointInPath(new Path2D(mesh.paths[i]),...p))misses.push([name,id,wide]);
      checks++;
     });
    }
   }
   return {checks,misses:misses.slice(0,10),outside:misses.length};
  },cases);
  expect(stats).toEqual({checks:8106,misses:[],outside:0});
  console.log('2 x 4053 city positions in curved fills');
 }
 await page.locator('#map-history').click();
 await expect(chart).toBeVisible();
 await expect(chart.locator('.province-borders')).toBeVisible();
 for(const theory of ['K','Q']){
  if(theory==='Q')await page.locator('#history-theory').selectOption(theory);
  const polys=chart.locator('.history-polygons>path');
  await expect(polys).toHaveCount(209);
  expect(await polys.evaluateAll((nodes,t)=>{
   const sites=new Map(GameHistoricalPlaces.filter(s=>!['K','Q'].includes(s.region)||s.region===t).map(s=>[s.id,s]));
   return nodes.filter(p=>!p.isPointInFill(new DOMPoint(...GameMapExtent.project(...sites.get(p.dataset.place).ll)))).map(p=>p.dataset.place);
  },theory)).toEqual([]);
  await page.locator('#history-region').selectOption(theory==='K'?'core':'west');
  await page.evaluate(()=>Promise.all([...document.querySelectorAll('#history-svg image')].map(node=>{
   const img=new Image();img.src=node.href.baseVal;return img.decode();
  })));
  await shot(theory==='K'?'core':'west');
 }
 await page.locator('#history-site').selectOption('henan');
 await expect(page.locator('#history-info')).toContainText('司州');
 await shot('henan');
 await page.locator('#history-close').click();
 await page.locator('#map-districts').click();
 const outlines=()=>map.locator('[data-district]').evaluateAll(ps=>ps.map(p=>[p.dataset.district,p.dataset.area,p.getAttribute('d')]));
 const check=async()=>{
  await expect(map.locator('#district-layer .province-borders')).toBeVisible();
  expect(await map.locator('[data-district]').evaluateAll(ps=>ps.filter(p=>
   !p.isPointInFill(new DOMPoint(...GameMapRegistration.position({id:p.dataset.district})))
  ).map(p=>p.dataset.district))).toEqual([]);
  return await outlines();
 };
 const before=await check();
 expect(before).toHaveLength(140);
 await page.locator('#city-jump').selectOption('luling');
 await expect(page.locator('#district-name')).toContainText('揚州');
 await shot('districts');
 await switchTo('eqc');
 const wide=await check();
 expect(wide.map(r=>r.slice(0,2))).toEqual(before.map(r=>r.slice(0,2)));
 await switchTo('laea');
 await page.locator('#map-districts').click();
 await page.locator('#begin').click();
 await expect(page.locator('body')).not.toHaveClass(/\bbusy\b/);
 const modal=page.locator('#event-dialog');
 for(let n=0;n<15&&await modal.isVisible();n++){
  const skip=modal.locator('[data-event-skip]');
  await (await skip.count()?skip:modal.locator('[data-event-next]')).click();
 }
 await page.locator('#map-topics [data-topic=realm]').click();
 await expect(map.locator('#realm-areas .province-borders')).toBeVisible();
 const paths=await map.locator('[data-territory]').evaluateAll(ps=>ps.map(p=>[p.dataset.territory,p.getAttribute('d')]));
 expect(paths.every(([id,d],i)=>id===before[i][0]&&d===before[i][2])&&paths.length===140).toBe(true);
 await shot('realms');
 await page.locator('#region').click();
 await shot('borders');
 await page.locator('#all-map').click();
 await page.locator('#map-topics [data-topic=people]').click();
 const people=map.locator('[data-people-district]');
 await expect(people).toHaveCount(140);
 const colors=()=>people.evaluateAll(ps=>ps.map(p=>p.getAttribute('fill')));
 const residents=await colors();
 await expect(page.locator('.people-ramp rect')).toHaveCount(6);
 await expect(page.locator('.people-ramp')).toBeVisible();
 await page.locator('#topic-index').click();
 await page.locator('#people-owner').selectOption('jin_xuan');
 await expect(people).toHaveCount(1);
 await expect(people).toHaveAttribute('data-people-district','wuling');
 await page.locator('#people-owner').selectOption('');
 await expect(people).toHaveCount(140);
 await page.locator('[data-people-metric=density]').click();
 await page.keyboard.press('Escape');
 expect(await colors()).not.toEqual(residents);
 await expect(map.locator('#people-areas .province-borders')).toBeVisible();
 const aligned=async expected=>{
  const rows=await people.evaluateAll(ps=>ps.map(p=>[p.dataset.peopleDistrict,p.dataset.area,p.getAttribute('d')]));
  expect(rows.filter(([id,area,d],i)=>id!==expected[i][0]||area!==expected[i][1]||d!==expected[i][2]).map(r=>r[0])).toEqual([]);
  expect(rows.length).toBe(140);
 };
 await aligned(before);
 const densities=()=>map.locator('.people-column').evaluateAll(ns=>ns.map(n=>[n.dataset.site,n.dataset.density]));
 const values=await densities();
 expect(values).toHaveLength(140);
 await shot('density');
 await switchTo('eqc');
 await aligned(wide);
 expect(await densities()).toEqual(values);
 await page.locator('#map-topics [data-topic=realm]').click();
 await expect(page.locator('#people-areas')).toBeHidden();
 expect(errors).toEqual([]);
 console.log('Map 2.19 209 paths x 2, 140 active, 2 projections, population and realms aligned.');
});
